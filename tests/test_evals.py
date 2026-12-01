import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from evals.run_evals import _estimate_cost, evaluate_suite, load_cases, main
from src.copilot import PolicyCitation, PolicyCopilotDecision
from src.copilot.engine import GeminiRequestUsage
from src.ingestion import PolicyRetriever


ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def cases():
    return load_cases(ROOT / "evals" / "test_cases.json")


@pytest.fixture
def retriever():
    return PolicyRetriever.from_directory(ROOT / "docs" / "policies")


def test_offline_suite_covers_all_routes_and_reports_no_llm_cost(cases, retriever):
    result = evaluate_suite(cases, retriever, mode="deterministic", model_name="deterministic-baseline")
    assert result["total_cases"] == result["passed_cases"] == 10
    assert result["routing_accuracy_pct"] == 100
    assert {case["actual_route"] for case in result["cases"]} == {
        "PROCESS_CHANGE", "DETERMINISTIC_RULE", "POLICY_GUIDANCE", "HITL_ESCALATION",
    }
    assert result["llm_requests"] == 0
    assert result["total_est_cost_usd"] == 0


def test_failed_checks_are_reflected_in_the_summary_and_report(cases, retriever, tmp_path):
    cases[0].expected_route = "HITL_ESCALATION"
    result = evaluate_suite(cases, retriever, mode="deterministic", model_name="deterministic-baseline")
    assert result["passed_cases"] == 9
    assert result["routing_accuracy_pct"] == 90
    assert not result["cases"][0]["checks"]["route_match"]

    input_path = tmp_path / "cases.json"
    output_path = tmp_path / "report.json"
    input_path.write_text(json.dumps([case.model_dump() for case in cases]), encoding="utf-8")
    exit_code = main(["--cases", str(input_path), "--policies", str(ROOT / "docs" / "policies"),
                      "--output", str(output_path)])
    assert exit_code == 1
    assert json.loads(output_path.read_text(encoding="utf-8"))["runs"][0]["passed_cases"] == 9


@pytest.mark.parametrize("data", [
    [],
    [{"case_id": "same", "category": "x", "query": "q", "expected_route": "HITL_ESCALATION"}] * 2,
    [{"case_id": "x", "category": "x", "query": "q", "expected_route": "HITL_ESCALATION",
      "kwargs": {"business_params": {"unknown_fact": True}}}],
    [{"case_id": "x", "category": "x", "query": "q", "expected_route": "HITL_ESCALATION",
      "kwargs": {"prior_claims_180d": False}}],
])
def test_invalid_datasets_are_rejected(data, tmp_path):
    path = tmp_path / "cases.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises((ValueError, ValidationError)):
        load_cases(path)


def test_compare_requires_explicit_key_and_protects_dataset(cases, tmp_path, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(SystemExit) as missing_key:
        main(["--compare-models"])
    assert missing_key.value.code == 2
    path = tmp_path / "cases.json"
    path.write_text(json.dumps([case.model_dump() for case in cases]), encoding="utf-8")
    with pytest.raises(SystemExit) as invalid_output:
        main(["--cases", str(path), "--output", str(path)])
    assert invalid_output.value.code == 2
    assert len(json.loads(path.read_text(encoding="utf-8"))) == len(cases)


def test_mocked_model_comparison_counts_only_actual_requests(cases, retriever, tmp_path, monkeypatch):
    genai = pytest.importorskip("google.genai")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    calls = []

    def generate_content(model, contents, config):
        calls.append(model)
        query = contents.split("ANALYST QUERY:\n", 1)[1].split("\n\nRETRIEVED POLICY EXCERPTS:", 1)[0]
        source = retriever.search(query)[0]
        decision = PolicyCopilotDecision(
            route="POLICY_GUIDANCE",
            answer=source["content"],
            citations=[PolicyCitation(
                doc_id=source["doc_id"], version=source["version"],
                section=source["section"], quote=source["content"],
            )],
        )
        return SimpleNamespace(text=decision.model_dump_json())

    monkeypatch.setattr(genai, "Client", lambda **kwargs: SimpleNamespace(
        models=SimpleNamespace(generate_content=generate_content)
    ))
    output = tmp_path / "report.json"
    assert main(["--compare-models", "--cases", str(ROOT / "evals" / "test_cases.json"),
                 "--policies", str(ROOT / "docs" / "policies"), "--output", str(output)]) == 0
    report = json.loads(output.read_text(encoding="utf-8"))
    assert len(report["runs"]) == 3
    assert report["runs"][0]["llm_requests"] == 0
    for run in report["runs"][1:]:
        assert run["passed_cases"] == 10
        assert run["llm_requests"] == 3
        assert run["total_est_cost_usd"] > 0
        assert sum(case["llm_requests"] for case in run["cases"]) == 3
    assert len(calls) == 6


def test_failed_request_has_unknown_cost(cases, retriever, monkeypatch):
    genai = pytest.importorskip("google.genai")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    def fail(**kwargs):
        raise RuntimeError("provider failed")
    monkeypatch.setattr(genai, "Client", lambda **kwargs: SimpleNamespace(
        models=SimpleNamespace(generate_content=fail)
    ))
    result = evaluate_suite(cases, retriever, mode="llm", model_name="gemini-2.5-flash")
    assert result["llm_requests"] == 3
    assert result["total_est_cost_usd"] is None
    assert result["passed_cases"] == 7
    failed = [case for case in result["cases"] if case["llm_requests"]]
    assert all(case["est_cost_usd"] is None and case["output_characters"] is None for case in failed)


def test_invalid_response_still_counts_request_and_unknown_pricing_is_not_free(cases, retriever, monkeypatch):
    genai = pytest.importorskip("google.genai")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(genai, "Client", lambda **kwargs: SimpleNamespace(
        models=SimpleNamespace(generate_content=lambda **kwargs: SimpleNamespace(text="invalid"))
    ))
    result = evaluate_suite(cases, retriever, mode="llm", model_name="gemini-2.5-flash")
    assert result["llm_requests"] == 3
    assert result["total_est_cost_usd"] > 0
    assert result["passed_cases"] == 7
    assert _estimate_cost("unpriced-model", [GeminiRequestUsage(100, 50)]) is None
