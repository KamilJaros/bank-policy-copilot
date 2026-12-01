# Bank Policy & Procedure Copilot + Process-vs-AI Triage

A solution for assisting banking analysts, compliance teams, and process owners in working with unstructured documentation (regulations, operational procedures, KYC/AML policies, limit tables) while explicitly assessing whether a business problem should be addressed through **LLM/knowledge retrieval** or through **process change/deterministic rule**.

## Overview

Current prototype:
- **Lexical retrieval**: YAML policy metadata, full-section chunking, and in-memory BM25 ranking
- **Triage**: structured business rules, limited text heuristics, and human-review fallback
- **Structured output**: a unified Pydantic contract and verified source excerpts
- **Synthesis**: offline extractive guidance or explicitly requested Gemini synthesis

Automatic verification of policy coverage, a review UI, and model comparison
are not implemented. See the [solution design](docs/solution-design.md) for
the intended architecture.

## Key Principles

1. **Process-vs-AI Distinction**: Explicitly identify when an issue stems from a flawed process or missing hard rule, rather than immediately applying an LLM.
2. **Source Citations**: Retrieved citations contain document, version, section and a verbatim excerpt. Rule decisions may instead contain policy references without citations.
3. **Uncertainty**: Cases without sufficient facts or relevant evidence are routed for review; a lexical match does not establish policy coverage.
4. **Structured Output**: The hybrid orchestrator produces `PolicyCopilotDecision` objects.

## Repository Structure

```
bank-policy-copilot/
├── docs/
│   ├── policies/                 # Three fictional policy documents
│   └── solution-design.md        # Architecture, flow diagram, ADRs, risk matrix
├── src/
│   ├── ingestion/                # YAML parsing, section chunking and BM25 retrieval
│   ├── triage/                   # Text-based triage and risk signals
│   ├── copilot/                  # Business rules, orchestration, Pydantic models
│   └── ui/                       # Placeholder; no UI implemented
├── evals/
│   └── test_epic1.py             # Earlier evaluation script
├── tests/                        # Parser, retrieval, and routing regression tests
└── README.md                     # This file
```

## Routing Paths

The triage module evaluates each query and selects one of four paths:

| Path | Use Case | Output |
|------|----------|--------|
| **DETERMINISTIC_RULE** | Query can be answered by a fixed rule, threshold, or lookup table | Rule definition + process improvement rationale |
| **PROCESS_CHANGE** | Issue stems from flawed process or missing form field | Process change recommendation for stakeholders |
| **POLICY_GUIDANCE** | Candidate policy sections match an informational query | Retrieved excerpts + source metadata for review |
| **HITL_ESCALATION** | Risk signal, incomplete facts, or insufficient evidence | Reason for human review |

## Pydantic Contract: PolicyCopilotDecision

The orchestrator and end-to-end entry point share the EPIC 3 output contract:

```python
class PolicyCopilotDecision(BaseModel):
    route: Literal["DETERMINISTIC_RULE", "PROCESS_CHANGE", "POLICY_GUIDANCE", "HITL_ESCALATION"]
    answer: str
    citations: list[PolicyCitation]  # doc_id, version, section, quote
    missing_policy_coverage: str | None
    process_improvement_note: str | None
    requires_hitl: bool
    model_used: str
```

This is a breaking migration: prior decision fields including `policy_gaps`,
`process_improvement`, `escalation_required`, `confidence`, and
`matched_policy_hint` are no longer returned. Policy references, when known,
are included in the answer. Citation `effective_date` is not part of the new
contract; it remains available in retrieval results and the offline answer.

## Setup and Installation

### Prerequisites

- Python 3.10+ and pip; the current tests were run on Python 3.15
- The full dependency manifest is not currently installable: `python-markdown==3.5.0`
  has no matching distribution. The minimal setup below avoids that manifest.

### Quick Start

```bash
# Clone the repository, then enter it
git clone https://github.com/KamilJaros/bank-policy-copilot.git
cd bank-policy-copilot

# Create a virtual environment
python -m venv .venv
```

Activate it in Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Or on macOS/Linux:

```bash
source .venv/bin/activate
```

Then install the minimal dependencies and run the prototype:

```bash
# Install only the dependencies needed by the current prototype and tests
python -m pip install "pydantic>=2,<3" ruamel.yaml==0.19.1 pytest

# Optional, only for explicit Gemini mode
python -m pip install "google-genai>=1,<4"

# Try retrieval with source citations
python -c "from src.ingestion import PolicyRetriever; print(PolicyRetriever.from_directory().search('KYC renewal abroad'))"

# Run tests
python -m pytest -q
```

The current retrieval index is lexical and in-memory; it does not translate
between languages. An empty result indicates no lexical
match above the threshold, not proof that the policy lacks coverage.
The experimental router is aligned with the fictional sample corpus, not real
banking regulations. It does not execute transactions and is not production
ready. Rules require explicit structured facts; missing facts and risk signals
are routed to human review. PEP status must explicitly be false before a
complaint or limit change is routed for automatic processing. Previously
configured threshold overrides are rejected because they are not supported by
the current corpus.

## Documentation

- **[Solution Design](docs/solution-design.md)** — Architecture, data flow, ADRs, risk matrix, and detailed implementation guidance
- **[EPIC 2 Report](EPIC_2_REPORT.md)** — Retrieval scope, verification, and limitations
- **Sample Policies** — [docs/policies/](docs/policies/) contains example banking documents
- **Retrieval** — `PolicyRetriever.from_directory()` loads the fictional English
  sample corpus. `search()` returns complete sections with document metadata and
  citation labels; queries should be in the same language as the documents.

### Routing a case

```python
from src.copilot.business_params import BusinessParameters
from src.copilot import run_policy_copilot
from src.ingestion import PolicyRetriever

query = "Card complaint for an individual transaction"
retriever = PolicyRetriever.from_directory()
decision = run_policy_copilot(
    query, retriever, mode="deterministic",
    business_params=BusinessParameters(
        request_type="card_complaint",
        amount_pln=150,
        prior_claims_180d=0,
        pep_status=False,
    ),
)
print(decision.model_dump_json(indent=2))
```

The router does not extract business parameters from free text. For limit
changes, provide `customer_segment`, `kyc_status="KYC_VERIFIED"`,
`requested_limit_pln`, `current_daily_limit_pln`, and
`account_over_six_months`. Outgoing transactions with expired KYC require
`request_type="outgoing_transaction"` and `amount_pln`. PEP and phishing
signals take priority; sanctions and jurisdiction risks require review without
claiming a rule absent from the sample corpus. The lexical risk detector cannot
recognize every wording, so callers must supply known risk flags explicitly.
Only structured `retrieved_results` provide citation metadata; legacy plain
snippets and policy labels are not treated as citations.

`mode="auto"` and `mode="deterministic"` are offline, even if a Gemini key is
present. `mode="llm"` explicitly permits sending the query and retrieved policy
sections to Gemini and requires `GEMINI_API_KEY`. Never send customer data,
confidential policies, credentials, or other sensitive information to a
third-party provider without appropriate authorization and safeguards.
Risk, process and rule routes never call Gemini. Missing configuration,
provider failures, invalid output, or fabricated citations lead to an explicit
HITL response. No live Gemini API call was tested.

The gate checks that every generated citation matches a retrieved document,
version, heading and verbatim text. It cannot verify that generated claims follow
from those citations or that a lexical match covers the question. Guidance is
advisory and requires source and applicability review; `missing_policy_coverage`
denotes uncertainty, not proven absence of a policy.

## Architectural Decision Records (ADRs)

### ADR-01: Explicit "Process Change / Rule Instead of AI" Path
When an issue stems from a missing form field, inconsistent status, or fixed threshold, an LLM use masks a process defect. The triage module explicitly classifies and recommends process/rule solutions.

### ADR-02: Source Citations and Explicit Policy Gap Flagging
The prototype records uncertainty and routes insufficient evidence for human
review; it cannot establish a definitive policy gap automatically.

### ADR-03: Pydantic Contract and Task-Aligned Model Selection
Orchestrator outputs pass through Pydantic schema validation. Model comparison
and task-specific model selection remain planned.

## Development

### Adding a New Policy Document

1. Place the document in `docs/policies/`
2. Include YAML frontmatter with `doc_id`, `title`, `version`, `effective_date`,
   and `owner`, and use numbered `# §` section headings.
3. Reload `PolicyRetriever.from_directory()` to rebuild the in-memory index.
4. Add relevant regression cases in `tests/`.

### Running Tests

```bash
python -m pytest -q
```

These are regression tests, not a measured model-quality or production-readiness evaluation.

## Risk & Control Matrix

| Risk | Impact | Control |
|------|--------|---------|
| Unsupported or outdated policy reference | High | Verify policy references and retrieved metadata; definitive gap detection is not implemented |
| Applying an unsuitable rule | High | Structured rule conditions and human-review fallback; validate cases manually |
| Inconsistent output | Medium | Pydantic validation and HITL fallback for invalid Gemini responses |
| PII exposure or missed risk signals | High | Use anonymized input; text risk detection is limited and is not a security or compliance control |

## Contributing

This project follows the architecture and ADRs defined in [docs/solution-design.md](docs/solution-design.md). When adding features:

1. Ensure outputs conform to the `PolicyCopilotDecision` schema
2. Include citations for any procedure-backed claims
3. Add evaluation test cases
4. Update documentation

## License

[Specify license as appropriate]

## Contact

[Specify contact or maintainer info]
