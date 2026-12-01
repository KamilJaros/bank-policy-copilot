from pathlib import Path
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from src.copilot import PolicyCitation, PolicyCopilotDecision, run_policy_copilot
from src.copilot import engine
from src.copilot.business_params import BusinessParameters
from src.ingestion import PolicyRetriever


@pytest.fixture
def retriever():
    return PolicyRetriever.from_directory(Path(__file__).resolve().parents[1] / "docs" / "policies")


@pytest.mark.parametrize(
    "values",
    [
        {"route": "POLICY_GUIDANCE", "answer": "A valid length answer"},
        {"route": "HITL_ESCALATION", "answer": "A valid length answer"},
        {"route": "PROCESS_CHANGE", "answer": "A valid length answer"},
        {"route": "DETERMINISTIC_RULE", "answer": "short"},
        {"route": "DETERMINISTIC_RULE", "answer": "A valid length answer", "extra": 1},
        {"route": "POLICY_GUIDANCE", "answer": "A valid length answer", "requires_hitl": True},
    ],
)
def test_invalid_decision_contracts_are_rejected(values):
    with pytest.raises(ValidationError):
        PolicyCopilotDecision(**values)


def test_escalation_contract_enforces_hitl():
    decision = PolicyCopilotDecision(
        route="HITL_ESCALATION",
        answer="Human review is needed.",
        missing_policy_coverage="Coverage is uncertain.",
    )
    assert decision.requires_hitl


def test_all_routes_and_full_section_fallback(retriever):
    process = run_policy_copilot(
        "Limit application rejected due to missing authorization phone number", retriever
    )
    assert process.route == "PROCESS_CHANGE"
    assert process.process_improvement_note

    rule = run_policy_copilot(
        "Card complaint for an individual transaction", retriever,
        request_type="card_complaint", amount_pln=150, prior_claims_180d=0, pep_status=False,
    )
    assert rule.route == "DETERMINISTIC_RULE"
    assert "POL-CMP-003 § 2.1" in rule.answer

    query = "chargeback complaint deadline"
    guidance = run_policy_copilot(query, retriever, mode="deterministic")
    top = retriever.search(query)[0]
    assert guidance.route == "POLICY_GUIDANCE"
    assert top["content"] in guidance.answer
    assert guidance.citations[0].quote == top["content"]

    gap = run_policy_copilot("mortgages backed by cryptocurrency", retriever)
    assert gap.route == "HITL_ESCALATION"
    assert gap.requires_hitl and gap.missing_policy_coverage
    assert "no policy covers" not in gap.answer.lower()


def test_incomplete_risk_and_process_cases_do_not_automate(retriever):
    incomplete = run_policy_copilot(
        "Card complaint", retriever, request_type="card_complaint",
        amount_pln=95, prior_claims_180d=0,
    )
    assert incomplete.route == "HITL_ESCALATION"
    missing_claims = run_policy_copilot(
        "Card complaint", retriever, request_type="card_complaint",
        amount_pln=95, pep_status=False,
    )
    assert missing_claims.route == "HITL_ESCALATION"
    blocked = run_policy_copilot(
        "Outgoing transaction", retriever, has_missing_form_field=True,
        kyc_status="KYC_EXPIRED", request_type="outgoing_transaction", amount_pln=5001,
    )
    assert blocked.route == "HITL_ESCALATION"
    assert "Suspend the outgoing transaction" in blocked.answer
    risk = run_policy_copilot(
        "Card complaint", retriever, is_pep_or_fraud=True,
        request_type="card_complaint", amount_pln=95, prior_claims_180d=0, pep_status=False,
    )
    assert risk.route == "HITL_ESCALATION"


def test_auto_never_calls_gemini_even_with_key(retriever, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    def unexpected_call(*args, **kwargs):
        pytest.fail("auto must not contact Gemini")
    monkeypatch.setattr(engine, "_synthesize_with_gemini", unexpected_call)
    assert run_policy_copilot("chargeback complaint deadline", retriever).route == "POLICY_GUIDANCE"


def test_non_guidance_routes_never_call_gemini(retriever, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    def unexpected_call(*args, **kwargs):
        pytest.fail("non-guidance routes must not contact Gemini")
    monkeypatch.setattr(engine, "_synthesize_with_gemini", unexpected_call)
    queries = [
        ("Limit application rejected due to missing authorization phone number", {}),
        ("Card complaint", {
            "request_type": "card_complaint", "amount_pln": 95,
            "prior_claims_180d": 0, "pep_status": False,
        }),
        ("PEP chargeback complaint deadline", {}),
        ("mortgages backed by cryptocurrency", {}),
    ]
    for query, facts in queries:
        assert run_policy_copilot(query, retriever, mode="llm", **facts).route != "POLICY_GUIDANCE"


def test_llm_output_is_validated_against_retrieved_sources(retriever, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    source = retriever.search("chargeback complaint deadline")[0]
    citation = PolicyCitation(
        doc_id=source["doc_id"], version=source["version"],
        section=source["section"], quote=source["content"],
    )
    def generate(*args):
        return PolicyCopilotDecision(
            route="POLICY_GUIDANCE", answer="The source describes complaint deadlines.",
            citations=[citation], model_used="untrusted-model-name",
        )
    monkeypatch.setattr(engine, "_synthesize_with_gemini", generate)
    decision = run_policy_copilot("chargeback complaint deadline", retriever, mode="llm")
    assert decision.route == "POLICY_GUIDANCE"
    assert decision.model_used == "gemini-2.5-flash"
    assert "Verify this interpretation" in decision.answer

    citation.quote = source["content"].splitlines()[0]
    decision = run_policy_copilot("chargeback complaint deadline", retriever, mode="llm")
    assert decision.route == "POLICY_GUIDANCE"
    citation.quote = "A fabricated policy quotation."
    decision = run_policy_copilot("chargeback complaint deadline", retriever, mode="llm")
    assert decision.route == "HITL_ESCALATION"
    assert "ValueError" in decision.answer
    citation.quote = source["section"]
    decision = run_policy_copilot("chargeback complaint deadline", retriever, mode="llm")
    assert decision.route == "HITL_ESCALATION"
    citation.quote = source["content"]
    citation.version = "invented-version"
    decision = run_policy_copilot("chargeback complaint deadline", retriever, mode="llm")
    assert decision.route == "HITL_ESCALATION"


def test_llm_can_flag_uncertain_coverage_for_review(retriever, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(
        engine, "_synthesize_with_gemini",
        lambda *args: PolicyCopilotDecision(
            route="HITL_ESCALATION", answer="The available context needs review.",
            missing_policy_coverage="The applicable exception is unclear.",
        ),
    )
    decision = run_policy_copilot("chargeback complaint deadline", retriever, mode="llm")
    assert decision.route == "HITL_ESCALATION"
    assert decision.requires_hitl
    assert decision.missing_policy_coverage == "The applicable exception is unclear."


@pytest.mark.parametrize("failure", [
    engine.GeminiSynthesisError("APIError"),
    ValueError("invalid response"),
])
def test_llm_failure_is_visible_and_escalates(retriever, monkeypatch, caplog, failure):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    def fail(*args):
        raise failure
    monkeypatch.setattr(engine, "_synthesize_with_gemini", fail)
    decision = run_policy_copilot("chargeback complaint deadline", retriever, mode="llm")
    assert decision.route == "HITL_ESCALATION" and decision.requires_hitl
    assert type(failure).__name__ in decision.answer
    assert "Gemini synthesis failed" in caplog.text


def test_gemini_adapter_uses_json_schema_and_converts_provider_errors(retriever, monkeypatch):
    genai = pytest.importorskip("google.genai")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    source = retriever.search("chargeback complaint deadline")[0]
    expected = PolicyCopilotDecision(
        route="POLICY_GUIDANCE",
        answer="The source describes complaint deadlines.",
        citations=[PolicyCitation(
            doc_id=source["doc_id"], version=source["version"],
            section=source["section"], quote=source["content"],
        )],
    )
    def generate_content(**kwargs):
        assert kwargs["config"].response_schema is PolicyCopilotDecision
        assert kwargs["config"].response_mime_type == "application/json"
        return SimpleNamespace(text=expected.model_dump_json())
    monkeypatch.setattr(genai, "Client", lambda **kwargs: SimpleNamespace(
        models=SimpleNamespace(generate_content=generate_content)
    ))
    decision = run_policy_copilot("chargeback complaint deadline", retriever, mode="llm")
    assert decision.route == "POLICY_GUIDANCE"

    monkeypatch.setattr(genai, "Client", lambda **kwargs: SimpleNamespace(
        models=SimpleNamespace(generate_content=lambda **kwargs: SimpleNamespace(text="not json"))
    ))
    invalid = run_policy_copilot("chargeback complaint deadline", retriever, mode="llm")
    assert invalid.route == "HITL_ESCALATION"
    assert "ValidationError" in invalid.answer

    def fail(**kwargs):
        raise RuntimeError("provider failed")
    monkeypatch.setattr(genai, "Client", lambda **kwargs: SimpleNamespace(
        models=SimpleNamespace(generate_content=fail)
    ))
    decision = run_policy_copilot("chargeback complaint deadline", retriever, mode="llm")
    assert decision.route == "HITL_ESCALATION"
    assert "GeminiSynthesisError" in decision.answer


def test_missing_key_and_invalid_inputs_are_explicit(retriever, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    decision = run_policy_copilot("chargeback complaint deadline", retriever, mode="llm")
    assert decision.route == "HITL_ESCALATION"
    assert "GEMINI_API_KEY" in decision.answer
    with pytest.raises(ValueError):
        run_policy_copilot(" ", retriever)
    with pytest.raises(ValueError):
        run_policy_copilot("query", retriever, mode="invalid")
    with pytest.raises(ValueError):
        run_policy_copilot("query", retriever, business_params=BusinessParameters(), amount_pln=5)
