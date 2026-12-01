from pathlib import Path

import pytest

from src.copilot.business_params import BusinessParameters, RoutingContext
from src.copilot.deterministic_router import DeterministicRoutingEngine
from src.copilot.orchestrator import HybridRoutingOrchestrator
from src.ingestion import PolicyRetriever
from src.triage import TriageRouter


POLICIES = Path(__file__).resolve().parents[1] / "docs" / "policies"


def engine_route(**kwargs):
    return DeterministicRoutingEngine().route(
        RoutingContext(business_params=BusinessParameters(**kwargs))
    )


@pytest.mark.parametrize("amount,expected", [(5000, None), (5000.01, "BLOCK")])
def test_kyc_block_requires_outgoing_transaction_above_threshold(amount, expected):
    decision = engine_route(kyc_status="expired", request_type="outgoing_transaction", amount_pln=amount)
    assert (decision.action if decision else None) == expected
    if decision:
        assert decision.affected_policy_sections == ["POL-KYC-001 § 3.1"]
    assert engine_route(kyc_status="expired", amount_pln=6000) is None


@pytest.mark.parametrize(
    "amount,claims,expected",
    [(150, 0, "CONDITIONAL_APPROVAL"), (150.01, 0, None), (100, 1, None), (100, None, None)],
)
def test_fast_track_requires_all_conditions(amount, claims, expected):
    decision = engine_route(
        request_type="card_complaint", amount_pln=amount, prior_claims_180d=claims, pep_status=False
    )
    assert (decision.action if decision else None) == expected
    assert engine_route(amount_pln=amount, prior_claims_180d=claims) is None


def test_limit_change_uses_specific_context_and_policy_boundaries():
    params = dict(
        request_type="limit_change", customer_segment="retail",
        kyc_status="KYC_VERIFIED", account_over_six_months=True,
        requested_limit_pln=20000, current_daily_limit_pln=10000, pep_status=False,
    )
    decision = engine_route(**params)
    assert decision.action == "APPROVE"
    assert decision.affected_policy_sections == ["POL-LIM-002 § 1.1", "POL-LIM-002 § 1.2"]
    assert engine_route(**{**params, "requested_limit_pln": 20000.01}).action == "ESCALATE"
    assert engine_route(**{**params, "current_daily_limit_pln": 9999}).action == "ESCALATE"
    assert engine_route(**{**params, "current_daily_limit_pln": None}) is None
    assert engine_route(**{**params, "account_over_six_months": False}) is None


@pytest.mark.parametrize(
    "query", ["Customer is a politically exposed person (PEP)", "Customer reported phishing after a transfer"]
)
def test_risk_query_takes_priority_over_retrieval_and_rules(query):
    retriever = PolicyRetriever.from_directory(POLICIES)
    decision = HybridRoutingOrchestrator().route_with_business_context(
        query,
        business_params=BusinessParameters(request_type="card_complaint", amount_pln=100, prior_claims_180d=0),
        retrieved_results=retriever.search(query),
    )
    assert decision.route == "HITL_ESCALATION"
    assert decision.requires_hitl


def test_authorization_phone_is_process_change():
    result = HybridRoutingOrchestrator().route_with_business_context(
        "Limit application rejected due to missing authorization phone number",
        business_params=BusinessParameters(request_type="limit_change", missing_authorization_phone=True),
    )
    assert result.route == "PROCESS_CHANGE"
    assert "POL-LIM-002 § 3.1" in result.answer
    assert result.process_improvement_note is not None


def test_missing_phone_query_cannot_be_overridden_by_automatic_limit_rule():
    result = HybridRoutingOrchestrator().route_with_business_context(
        "Limit application rejected due to missing authorization phone",
        business_params=BusinessParameters(
            request_type="limit_change", customer_segment="RETAIL", kyc_status="KYC_VERIFIED",
            requested_limit_pln=20000, current_daily_limit_pln=10000,
            account_over_six_months=True, pep_status=False,
        ),
    )
    assert result.route == "PROCESS_CHANGE"


def test_citations_come_from_retrieved_metadata_not_legacy_strings():
    retriever = PolicyRetriever.from_directory(POLICIES)
    result = retriever.search("chargeback complaint deadline", top_k=1)
    decision = HybridRoutingOrchestrator().route_with_business_context(
        "chargeback complaint deadline", retrieved_results=result
    )
    assert decision.route == "POLICY_GUIDANCE"
    citation = decision.citations[0]
    assert (citation.doc_id, citation.version) == ("POL-CMP-003", "3.1")
    assert citation.quote == result[0]["content"]
    legacy = HybridRoutingOrchestrator().route_with_business_context(
        "chargeback complaint deadline",
        retrieved_snippets=["chargeback complaint deadline"],
        applicable_policies=["POL-CMP-003 § 1"],
    )
    assert legacy.route == "HITL_ESCALATION"
    assert not legacy.citations


def test_text_router_does_not_invent_deterministic_rules():
    router = TriageRouter()
    assert router.route("What is the maximum cryptocurrency loan limit?")[0] == "HITL_ESCALATION"
    assert router.route("Maximum limit with missing authorization phone number")[0] == "PROCESS_CHANGE"
    assert router.route("A PEP asks about a missing authorization phone number")[0] == "HITL_ESCALATION"
    assert router.route("The authorization phone is not missing in the limit application")[0] == "HITL_ESCALATION"


def test_unsupported_sanctions_do_not_invent_policy_or_auto_block():
    decision = engine_route(sanctions_match=True)
    assert decision.action == "ESCALATE"
    assert decision.affected_policy_sections == []


@pytest.mark.parametrize("segment", ["political_exposed", "sanctioned"])
def test_risk_segment_cannot_be_overridden_by_false_pep_flag(segment):
    result = engine_route(
        customer_segment=segment, request_type="card_complaint",
        amount_pln=100, prior_claims_180d=0, pep_status=False,
    )
    assert result.action == "ESCALATE"


def test_unknown_pep_and_incomplete_context_require_review():
    params = BusinessParameters(request_type="card_complaint", amount_pln=100, prior_claims_180d=0)
    assert DeterministicRoutingEngine().route(RoutingContext(business_params=params)) is None
    retriever = PolicyRetriever.from_directory(POLICIES)
    result = HybridRoutingOrchestrator().route_with_business_context(
        "card complaint", business_params=params, retrieved_results=retriever.search("card complaint")
    )
    assert result.route == "HITL_ESCALATION"


def test_phishing_policy_hint_requires_transfer_complaint_and_sca():
    unknown = engine_route(phishing_suspected=True)
    assert unknown.action == "ESCALATE"
    assert unknown.affected_policy_sections == []
    confirmed = engine_route(
        request_type="transfer_complaint", phishing_suspected=True,
        strong_customer_authentication=True,
    )
    assert confirmed.action == "ESCALATE"
    assert confirmed.affected_policy_sections == ["POL-CMP-003 § 2.2"]


def test_pep_and_expired_kyc_keep_both_requirements():
    params = BusinessParameters(
        kyc_status="KYC_EXPIRED", request_type="outgoing_transaction",
        amount_pln=5001, pep_status=True,
    )
    result = HybridRoutingOrchestrator().route_with_business_context("PEP transfer", business_params=params)
    assert result.route == "HITL_ESCALATION"
    assert "Suspend the outgoing transaction" in result.answer
    assert "POL-KYC-001 § 3.1" in result.answer
    assert "POL-KYC-001 § 3.2" in result.answer


def test_kyc_block_is_not_hidden_by_process_defect():
    result = engine_route(
        kyc_status="expired", request_type="outgoing_transaction", amount_pln=5001,
        kyc_pesel_discrepancy_due_to_missing_field=True,
    )
    assert result.action == "BLOCK"


def test_rule_citation_uses_only_matching_retrieved_policy_section():
    retriever = PolicyRetriever.from_directory(POLICIES)
    result = HybridRoutingOrchestrator().route_with_business_context(
        "Card complaint for a single transaction",
        business_params=BusinessParameters(
            request_type="card_complaint", amount_pln=150, prior_claims_180d=0, pep_status=False,
        ),
        retrieved_results=retriever.search("POL-CMP-003 §2", top_k=3),
    )
    assert result.route == "DETERMINISTIC_RULE"
    assert [(c.doc_id, c.section, c.version) for c in result.citations] == [
        ("POL-CMP-003", "§ 2. Automatic Refunds of Small Amounts (Fast-Track)", "3.1")
    ]
