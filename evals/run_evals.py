"""Evaluate routing, evidence and approximate cost across configurations."""

import argparse
import json
import math
import os
from pathlib import Path
import time
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, field_validator

from src.copilot.business_params import BusinessParameters
from src.copilot.engine import ExecutionMode, GeminiRequestUsage, run_policy_copilot
from src.copilot.schemas import RouteType
from src.ingestion import PolicyRetriever

# Illustrative rates supplied with EPIC 4, not verified or current provider pricing.
MODEL_PRICING_PER_1M: dict[str, tuple[float, float]] = {
    "gemini-2.5-flash-lite": (0.10, 0.40),
    "gemini-2.5-flash": (0.30, 2.50),
}


class CaseParameters(BaseModel):
    model_config = ConfigDict(extra="forbid")

    business_params: BusinessParameters | None = None
    amount_pln: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    kyc_status: str | None = None
    request_type: str | None = None
    pep_status: bool | None = Field(default=None, strict=True)
    prior_claims_180d: int | None = Field(default=None, ge=0, strict=True)
    has_missing_form_field: bool = Field(default=False, strict=True)
    is_pep_or_fraud: bool = Field(default=False, strict=True)

    @field_validator("business_params", mode="before")
    @classmethod
    def reject_unknown_business_facts(cls, value: Any) -> Any:
        if isinstance(value, dict):
            unknown = set(value) - set(BusinessParameters.model_fields)
            if unknown:
                raise ValueError(f"Unknown business facts: {sorted(unknown)}")
        return value

    def engine_kwargs(self) -> dict[str, Any]:
        kwargs = self.model_dump(exclude_unset=True)
        if self.business_params is not None:
            kwargs["business_params"] = self.business_params
        return kwargs


class EvalCase(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    case_id: str = Field(min_length=1)
    category: str = Field(min_length=1)
    query: str = Field(min_length=1)
    kwargs: CaseParameters = Field(default_factory=CaseParameters)
    expected_route: RouteType
    expected_doc_ids: list[str] = Field(default_factory=list)
    require_process_note: bool = Field(default=False, strict=True)
    require_hitl: bool = Field(default=False, strict=True)
    require_policy_gap: bool = Field(default=False, strict=True)
    required_answer_terms: list[str] = Field(default_factory=list)
    forbidden_terms: list[str] = Field(default_factory=list)

    @field_validator("expected_doc_ids", "required_answer_terms", "forbidden_terms")
    @classmethod
    def reject_empty_terms(cls, values: list[str]) -> list[str]:
        if any(not value.strip() for value in values):
            raise ValueError("Evaluation terms must not be empty")
        return values


def load_cases(path: str | Path) -> list[EvalCase]:
    cases = TypeAdapter(list[EvalCase]).validate_json(Path(path).read_text(encoding="utf-8"))
    if not cases:
        raise ValueError("Evaluation dataset must not be empty")
    if len({case.case_id for case in cases}) != len(cases):
        raise ValueError("Evaluation case IDs must be unique")
    return cases


def _estimate_cost(
    model_name: str, usage: list[GeminiRequestUsage]
) -> float | None:
    if not usage:
        return 0.0
    rates = MODEL_PRICING_PER_1M.get(model_name)
    if rates is None or any(item.output_characters is None for item in usage):
        return None
    input_rate, output_rate = rates
    return sum(
        (math.ceil(item.input_characters / 4) * input_rate
         + math.ceil(item.output_characters / 4) * output_rate) / 1_000_000
        for item in usage if item.output_characters is not None
    )


def evaluate_suite(
    test_cases: list[EvalCase],
    retriever: PolicyRetriever,
    *,
    mode: ExecutionMode,
    model_name: str,
) -> dict[str, Any]:
    if not test_cases:
        raise ValueError("Evaluation dataset must not be empty")
    results: list[dict[str, Any]] = []
    for case in test_cases:
        usage: list[GeminiRequestUsage] = []
        started = time.perf_counter()
        decision = run_policy_copilot(
            case.query, retriever, mode=mode, model_name=model_name,
            usage_observer=usage.append, **case.kwargs.engine_kwargs(),
        )
        elapsed_ms = (time.perf_counter() - started) * 1000
        cited_docs = {citation.doc_id for citation in decision.citations}
        answer = decision.answer.casefold()
        checks = {
            "route_match": decision.route == case.expected_route,
            "citations_match": set(case.expected_doc_ids).issubset(cited_docs),
            "process_note_present": not case.require_process_note or bool(decision.process_improvement_note),
            "hitl_required": not case.require_hitl or decision.requires_hitl,
            "policy_gap_flagged": not case.require_policy_gap or bool(
                decision.missing_policy_coverage and decision.requires_hitl
            ),
            "required_terms_present": all(term.casefold() in answer for term in case.required_answer_terms),
            "no_forbidden_terms": not any(term.casefold() in answer for term in case.forbidden_terms),
        }
        cost = _estimate_cost(model_name, usage)
        results.append({
            "case_id": case.case_id,
            "category": case.category,
            "passed": all(checks.values()),
            "expected_route": case.expected_route,
            "actual_route": decision.route,
            "expected_doc_ids": case.expected_doc_ids,
            "cited_doc_ids": sorted(cited_docs),
            "model_used": decision.model_used,
            "latency_ms": round(elapsed_ms, 2),
            "llm_requests": len(usage),
            "input_characters": sum(item.input_characters for item in usage),
            "output_characters": (
                sum(item.output_characters for item in usage if item.output_characters is not None)
                if all(item.output_characters is not None for item in usage) else None
            ),
            "est_cost_usd": round(cost, 10) if cost is not None else None,
            "checks": checks,
        })

    total = len(results)
    passed = sum(result["passed"] for result in results)
    route_matches = sum(result["checks"]["route_match"] for result in results)
    costs = [result["est_cost_usd"] for result in results]
    known_costs = [cost for cost in costs if cost is not None]
    return {
        "config_label": f"{mode}:{model_name}",
        "total_cases": total,
        "passed_cases": passed,
        "pass_rate_pct": round(passed * 100 / total, 2),
        "routing_accuracy_pct": round(route_matches * 100 / total, 2),
        "avg_latency_ms": round(sum(result["latency_ms"] for result in results) / total, 2),
        "llm_requests": sum(result["llm_requests"] for result in results),
        "total_est_cost_usd": round(sum(known_costs), 10) if len(known_costs) == len(costs) else None,
        "cases": results,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Evaluate the policy copilot and optionally compare Gemini models.")
    parser.add_argument("--cases", default="evals/test_cases.json", help="JSON evaluation cases")
    parser.add_argument("--policies", default="docs/policies", help="Policy document directory")
    parser.add_argument("--output", default="evals/last_report.json", help="JSON report output path")
    parser.add_argument(
        "--compare-models", action="store_true",
        help="Send eligible queries and retrieved policy sections to Gemini for model comparison",
    )
    args = parser.parse_args(argv)
    if args.compare_models and not os.getenv("GEMINI_API_KEY", "").strip():
        parser.error("--compare-models requires GEMINI_API_KEY")
    if Path(args.output).resolve() == Path(args.cases).resolve():
        parser.error("--output must not overwrite the evaluation dataset")

    cases = load_cases(args.cases)
    retriever = PolicyRetriever.from_directory(args.policies)
    runs = [evaluate_suite(cases, retriever, mode="deterministic", model_name="deterministic-baseline")]
    if args.compare_models:
        for model in MODEL_PRICING_PER_1M:
            runs.append(evaluate_suite(cases, retriever, mode="llm", model_name=model))

    report = {
        "cost_estimation": {
            "method": "Approximate tokens as ceil(characters / 4); schema overhead is excluded.",
            "rates_usd_per_1m": MODEL_PRICING_PER_1M,
            "warning": "Illustrative rates, not verified provider pricing or actual billing.",
        },
        "runs": runs,
    }
    Path(args.output).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("\n=== BANK POLICY COPILOT EVALUATION ===")
    for run in runs:
        cost = run["total_est_cost_usd"]
        cost_display = f"${cost:.10f}" if cost is not None else "unknown"
        print(
            f"{run['config_label']}: {run['passed_cases']}/{run['total_cases']} passed; "
            f"routing {run['routing_accuracy_pct']}%; average {run['avg_latency_ms']} ms; "
            f"LLM calls {run['llm_requests']}; estimated cost {cost_display}"
        )
        for case in run["cases"]:
            status = "PASS" if case["passed"] else "FAIL"
            failed = [name for name, passed_check in case["checks"].items() if not passed_check]
            detail = f"; failed checks: {', '.join(failed)}" if failed else ""
            print(
                f"  [{status}] {case['case_id']}: expected={case['expected_route']}, "
                f"actual={case['actual_route']}{detail}"
            )
    print(f"Report written to {args.output}")
    return 0 if all(run["passed_cases"] == run["total_cases"] for run in runs) else 1


if __name__ == "__main__":
    raise SystemExit(main())
