"""Offline demonstration of the four copilot routes."""

from src.copilot import run_policy_copilot
from src.ingestion import PolicyRetriever


def run_all_demos():
    retriever = PolicyRetriever.from_directory()
    cases = [
        ("Limit application rejected due to missing authorization phone number", {}),
        ("Card complaint for an individual transaction", {
            "request_type": "card_complaint", "amount_pln": 95,
            "prior_claims_180d": 0, "pep_status": False,
        }),
        ("chargeback complaint deadline", {}),
        ("mortgages backed by cryptocurrency", {}),
    ]
    decisions = []
    for query, facts in cases:
        decision = run_policy_copilot(query, retriever, mode="deterministic", **facts)
        print(f"\n{query}\n{decision.model_dump_json(indent=2)}")
        decisions.append(decision)
    return decisions


if __name__ == "__main__":
    run_all_demos()
