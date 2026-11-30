# Bank Policy & Procedure Copilot + Process-vs-AI Triage

A solution for assisting banking analysts, compliance teams, and process owners in working with unstructured documentation (regulations, operational procedures, KYC/AML policies, limit tables) while explicitly assessing whether a business problem should be addressed through **LLM/knowledge retrieval** or through **process change/deterministic rule**.

## Overview

This system combines:
- **Document Retrieval (RAG)** with explicit source attribution (document, version, section/paragraph)
- **Triage Evaluation Module** that routes queries to the most appropriate path
- **Pydantic Contract Validation** to ensure consistent, structured output
- **LLMOps & Evaluation Layer** to verify answer quality and optimize across models

## Key Principles

1. **Process-vs-AI Distinction**: Explicitly identify when an issue stems from a flawed process or missing hard rule, rather than immediately applying an LLM.
2. **Source Citations**: Every procedure-backed claim links to specific document excerpts with version/section metadata.
3. **Policy Gap Flagging**: Missing coverage is explicitly flagged and routed for review/escalation (HITL) rather than filled in with unverified assumptions.
4. **Structured Output**: All outputs conform to `PolicyCopilotDecision` Pydantic schema.

## Repository Structure

```
bank-policy-copilot/
├── docs/
│   ├── policies/                 # Banking procedure documents with metadata
│   └── solution-design.md        # Architecture, flow diagram, ADRs, risk matrix
├── src/
│   ├── ingestion/                # Section/paragraph chunking and indexing
│   ├── triage/                   # Path classification: Process / Rule / RAG / HITL
│   ├── copilot/                  # Pydantic schema, citation-grounded generation
│   └── ui/                       # Lightweight review interface (Streamlit)
├── evals/
│   ├── test_cases.json           # Test scenarios
│   └── run_evals.py              # Test runner and model comparison
└── README.md                     # This file
```

## Routing Paths

The triage module evaluates each query and selects one of four paths:

| Path | Use Case | Output |
|------|----------|--------|
| **DETERMINISTIC_RULE** | Query can be answered by a fixed rule, threshold, or lookup table | Rule definition + process improvement rationale |
| **PROCESS_CHANGE** | Issue stems from flawed process or missing form field | Process change recommendation for stakeholders |
| **POLICY_GUIDANCE** | Answer found in policy/procedure documents with clear citation | Retrieved excerpts + source metadata |
| **HITL_ESCALATION** | Ambiguous query or policy gap requires human review | Flagged items + missing coverage summary |

## Pydantic Contract: PolicyCopilotDecision

All assistant outputs conform to:

```python
class PolicyCopilotDecision(BaseModel):
    route: Literal["DETERMINISTIC_RULE", "PROCESS_CHANGE", "POLICY_GUIDANCE", "HITL_ESCALATION"]
    answer: str
    citations: List[Citation]  # source excerpts with doc_id, section, version
    missing_policy_coverage: List[str]  # explicit gaps
    process_improvement_note: Optional[str]  # recommendation for stakeholders
```

## Setup and Installation

### Prerequisites

- Python 3.10+
- pip or poetry for dependency management

### Quick Start

```bash
# Clone the repository
cd bank-policy-copilot

# Create a virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Run the UI (Streamlit)
streamlit run src/ui/app.py

# Run evaluations
python evals/run_evals.py
```

## Documentation

- **[Solution Design](docs/solution-design.md)** — Architecture, data flow, ADRs, risk matrix, and detailed implementation guidance
- **Sample Policies** — [docs/policies/](docs/policies/) contains example banking documents

## Architectural Decision Records (ADRs)

### ADR-01: Explicit "Process Change / Rule Instead of AI" Path
When an issue stems from a missing form field, inconsistent status, or fixed threshold, an LLM use masks a process defect. The triage module explicitly classifies and recommends process/rule solutions.

### ADR-02: Source Citations and Explicit Policy Gap Flagging
Every procedure-backed claim links to specific document excerpts with version/section metadata. Missing coverage is flagged in `missing_policy_coverage`, never filled with unverified assumptions.

### ADR-03: Pydantic Contract and Task-Aligned Model Selection
All outputs pass through Pydantic schema validation. The evaluation layer compares different model configurations on a shared test suite, enabling cost/quality optimization.

## Development

### Adding a New Policy Document

1. Place the document in `docs/policies/`
2. Include metadata (version, effective_date, sections)
3. Update the ingestion module to index it
4. Add test cases to `evals/test_cases.json`

### Running Evaluations

```bash
python evals/run_evals.py --model gpt-4o --compare-model gpt-4o-mini
```

Expected output includes:
- Per-case routing accuracy
- Citation presence/accuracy
- Hallucination detection
- Policy gap flagging verification

## Risk & Control Matrix

| Risk | Impact | Control |
|------|--------|---------|
| Hallucinated policy clause or outdated version | High | Cite specific excerpts with version/section metadata; explicitly flag gaps |
| Applying LLM where hard rule or process fix suffices | Medium | DETERMINISTIC_RULE and PROCESS_CHANGE paths with stakeholder recommendations |
| Inconsistent model output format | Medium | Pydantic schema validation with safe fallback handling |
| PII exposure or ambiguous decision in high-risk cases | High | Restrict to anonymized queries; enforce HITL_ESCALATION on ambiguity |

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
