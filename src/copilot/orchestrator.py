"""Combine structured policy rules and citation-aware triage."""

import re
from typing import List, Optional

from src.ingestion.retriever import RetrievalResult
from src.triage.router import TriageRouter, has_process_issue, has_risk_signal

try:
    from .business_params import BusinessParameters, DeterministicDecision, KYCStatus, PolicyThresholds, RoutingContext, TransactionType
    from .deterministic_router import DeterministicRoutingEngine
    from .schemas import PolicyCitation, PolicyCopilotDecision, RouteType
except ImportError:
    from business_params import BusinessParameters, DeterministicDecision, KYCStatus, PolicyThresholds, RoutingContext, TransactionType
    from deterministic_router import DeterministicRoutingEngine
    from src.copilot.schemas import PolicyCitation, PolicyCopilotDecision, RouteType


class HybridRoutingOrchestrator:
    """Route conservatively; retrieved text is not proof of policy coverage."""

    def __init__(self, thresholds: Optional[PolicyThresholds] = None, verbose: bool = False):
        self.deterministic_engine = DeterministicRoutingEngine(thresholds)
        self.thresholds = self.deterministic_engine.thresholds
        self.verbose = verbose
        self.triage = TriageRouter(verbose=verbose)

    def route_with_business_context(
        self,
        query: str,
        business_params: Optional[BusinessParameters] = None,
        applicable_policies: Optional[List[str]] = None,
        retrieved_snippets: Optional[List[str]] = None,
        retrieved_results: Optional[List[RetrievalResult]] = None,
    ) -> PolicyCopilotDecision:
        """Route using explicit facts and, optionally, structured retrieval results.

        Legacy snippets and policy labels lack reliable metadata and cannot be
        used as citations. Supply ``retrieved_results`` from PolicyRetriever.
        """
        params = business_params if business_params is not None else BusinessParameters()
        context = RoutingContext(business_params=params, policy_thresholds=self.thresholds)

        decision = self.deterministic_engine.route(context)
        if has_risk_signal(query):
            answer = "Potential PEP, fraud, phishing or sanctions risk requires human review."
            hint = None
            if decision and decision.applicable_rule == "KYC_EXPIRED_OUTGOING":
                answer += " " + decision.reason
                hint = ", ".join(decision.affected_policy_sections)
            elif decision and decision.action == "ESCALATE":
                answer += " " + decision.reason
                hint = ", ".join(decision.affected_policy_sections) or None
            return self._decision(
                route="HITL_ESCALATION",
                answer=answer,
                policy_hint=hint,
            )
        if (
            has_process_issue(query)
            and not (
                decision and decision.action in ("BLOCK", "ESCALATE")
                and decision.applicable_rule != "LIMIT_INCOME_REVIEW"
            )
        ):
            return self._from_rule(
                DeterministicDecision(
                    action="PROCESS_CHANGE",
                    reason="Review the limit application and update the customer's authorization channel.",
                    applicable_rule="MISSING_AUTHORIZATION_PHONE",
                    affected_policy_sections=["POL-LIM-002 § 3.1"],
                ),
            )
        if decision:
            return self._from_rule(decision, retrieved_results)

        if (
            params.request_type is not None
            or params.kyc_status in (KYCStatus.EXPIRED, KYCStatus.POLICY_EXPIRED, KYCStatus.PENDING, KYCStatus.FAILED)
            or (params.document_expiry_days is not None and params.document_expiry_days <= 0)
            or params.transaction_type == TransactionType.TRANSFER_INTERNATIONAL
        ):
            reason = "The supplied case does not meet a complete documented rule; human review is required."
            return self._decision(route="HITL_ESCALATION", answer=reason)

        if retrieved_results:
            citations = self._citations(retrieved_results)
            route, _, _ = self.triage.route(
                query, [result["content"] for result in retrieved_results]
            )
            if route == "POLICY_GUIDANCE":
                return self._decision(
                    route="POLICY_GUIDANCE",
                    answer="Relevant policy sections were retrieved; verify their applicability and conditions.",
                    citations=citations,
                )
        reason = "Insufficient structured facts or verified relevant policy coverage; human review required."
        if retrieved_snippets or applicable_policies:
            reason += " Legacy snippets and labels do not provide reliable citation metadata."
        return self._decision(route="HITL_ESCALATION", answer=reason)

    def _from_rule(
        self,
        decision: DeterministicDecision,
        retrieved_results: Optional[List[RetrievalResult]] = None,
    ) -> PolicyCopilotDecision:
        route_map: dict[str, RouteType] = {
            "APPROVE": "DETERMINISTIC_RULE",
            "CONDITIONAL_APPROVAL": "DETERMINISTIC_RULE",
            "BLOCK": "DETERMINISTIC_RULE",
            "PROCESS_CHANGE": "PROCESS_CHANGE",
            "ESCALATE": "HITL_ESCALATION",
            "REVIEW_REQUIRED": "HITL_ESCALATION",
            "REQUIRE_DOCUMENT_UPDATE": "HITL_ESCALATION",
        }
        route = route_map[decision.action]
        improvement = None
        if route in ("PROCESS_CHANGE", "DETERMINISTIC_RULE"):
            improvement = decision.reason
        matching_results = []
        for result in retrieved_results or []:
            for hint in decision.affected_policy_sections:
                match = re.fullmatch(r"(.+) § (\d+)(?:\.(\d+))?", hint)
                section = re.match(r"§\s*(\d+)", result["section"])
                if (
                    match and section and result["doc_id"] == match.group(1)
                    and section.group(1) == match.group(2)
                    and (match.group(3) is None or re.search(
                        rf"(?m)^{re.escape(match.group(2))}\.{re.escape(match.group(3))}\.",
                        result["content"],
                    ))
                ):
                    matching_results.append(result)
                    break
        return self._decision(
            route=route,
            answer=decision.reason,
            improvement=improvement,
            citations=self._citations(matching_results),
            policy_hint=", ".join(decision.affected_policy_sections) or None,
        )

    @staticmethod
    def _citations(results: List[RetrievalResult]) -> List[PolicyCitation]:
        citations = []
        for result in results[:3]:
            section = re.match(r"§\s*(\d+(?:\.\d+)*)", result["section"])
            if not section:
                raise ValueError(f"Invalid retrieved policy section: {result['section']!r}")
            citations.append(PolicyCitation(
                doc_id=result["doc_id"],
                section=result["section"],
                version=result["version"],
                quote=result["content"],
            ))
        return citations

    @staticmethod
    def _decision(
        route: RouteType,
        answer: str,
        citations: Optional[List[PolicyCitation]] = None,
        improvement: Optional[str] = None,
        policy_hint: Optional[str] = None,
    ) -> PolicyCopilotDecision:
        if policy_hint:
            answer += f" Policy reference: {policy_hint}."
        return PolicyCopilotDecision(
            route=route,
            answer=answer,
            citations=citations or [],
            process_improvement_note=improvement,
            missing_policy_coverage=(
                "Policy coverage or case conditions require human verification."
                if route == "HITL_ESCALATION" and not citations else None
            ),
            requires_hitl=route == "HITL_ESCALATION",
            model_used="deterministic-router",
        )
