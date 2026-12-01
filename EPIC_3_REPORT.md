# EPIC 3: Triage, Decision Contract, and Human Review

**Scope:** US-3.1 (structured decisions and orchestration) and US-3.2
(uncertain coverage and human-review gate)

**Snapshot date:** 2026-12-01

EPIC 3 connects the existing triage and rule engine with EPIC 2 retrieval.
It provides an offline extractive path and an optional Gemini integration.
The prototype uses fictional policies and is not production ready.

## Deliverables

### US-3.1: Shared Decision Contract and Orchestration

[The decision schema](src/copilot/schemas.py) defines four routes and a shared
`PolicyCopilotDecision` containing `route`, `answer`, `citations`,
`missing_policy_coverage`, `process_improvement_note`, `requires_hitl`, and
`model_used`. Each `PolicyCitation` includes `doc_id`, `version`, `section`,
and a verbatim `quote`.

The schema rejects unknown fields, short answers, guidance without citations,
and process changes without a recommendation. An escalation must have a
citation or a coverage note and always sets `requires_hitl` to true.

[The engine](src/copilot/engine.py) combines the existing
[orchestrator](src/copilot/orchestrator.py) and retriever:

| Route | Behavior |
| --- | --- |
| `PROCESS_CHANGE` | Returns a recommendation for a recognized process issue. |
| `DETERMINISTIC_RULE` | Applies a supported rule when its required structured facts are present. |
| `POLICY_GUIDANCE` | Returns an offline policy excerpt or explicitly requested Gemini synthesis. |
| `HITL_ESCALATION` | Requests human review for risk, incomplete facts, or insufficient evidence. |

Retrieval runs for the query; non-guidance routes do not call Gemini.
Offline guidance includes the complete top-ranked section and asks the reader
to verify its applicability and conditions.

### US-3.2: Uncertainty and HITL Gate

- Risk signals take priority over automated decisions. Required suspension
  instructions are retained when a case also requires escalation.
- Automatic card-complaint handling requires explicit prior-complaint and PEP
  facts; missing facts are not assumed to be safe.
- Cases without sufficient evidence receive an escalation and an uncertainty
  note. An empty lexical result is **not** treated as proof that no policy
  exists.
- Gemini output must conform to the decision schema. Each returned citation is
  checked against the retrieved document ID, version, section, and text.
  Fabricated citations, invalid output, missing configuration, and provider
  failures lead to an explicit HITL response.

## Execution Modes and Data Handling

Both `auto` and `deterministic` run offline, even if a Gemini key is set.
Only `mode="llm"` opts in to Gemini for eligible policy-guidance queries.
It requires the optional `google-genai` dependency and `GEMINI_API_KEY`;
the default model name is `gemini-2.5-flash`.

An LLM request sends the query and retrieved policy sections to the provider.
Do not send customer data, confidential policies, credentials, or other
sensitive information without appropriate authorization and safeguards.
The provider integration was tested with mocks, not with a live API call.

## Contract Migration

The EPIC 3 contract replaces the previous decision format for both the
orchestrator and the end-to-end entry point. This is a breaking change for
consumers of fields such as `policy_gaps`, `process_improvement`,
`escalation_required`, `confidence`, and `matched_policy_hint`. Known rule
references are included in the answer. Citation `effective_date` is still
available in retrieval results and the offline answer, but not in the new
`PolicyCitation` contract.

## Verification

After installing the minimal dependencies described in
[README](README.md#setup-and-installation), run:

```bash
python -m pytest -q
```

Result on 2026-12-01: **68 passed**, with 11 Pydantic deprecation warnings.
The Gemini adapter test uses a mock and is skipped if the optional SDK is not
installed. Focused [engine tests](tests/test_copilot_engine.py) cover all four
routes, schema validation, incomplete and risky cases, explicit Gemini opt-in,
citation checks, missing configuration, invalid responses, and provider errors.
These regression results are not a model-quality or production-readiness
evaluation.

## Limitations and Follow-up

- A matching citation proves only that the quoted text and metadata appear in
  the retrieved results; it does not prove that the answer follows from the
  citation or that the policy covers the question.
- `missing_policy_coverage` flags uncertainty for review, not a confirmed gap.
  Lexical matches and risk-pattern detection are incomplete heuristics.
- The Gemini integration has not been verified against a live provider; model
  quality, security controls, and operational performance remain unevaluated.
- The full dependency manifest currently fails to resolve
  `python-markdown==3.5.0`; use the minimal installation documented in
  [README](README.md#setup-and-installation).
- Human review, a review UI, and broader evaluations remain necessary before
  any real banking use.
