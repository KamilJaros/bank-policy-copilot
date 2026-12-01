# EPIC 4: Evaluation and Model Comparison

**Scope:** US-4.1 (evaluation scenarios and quality checks) and US-4.2
(evaluation runner and model comparison)

**Snapshot date:** 2026-12-01

EPIC 4 adds a small golden dataset and a runner for evaluating the existing
triage, retrieval, and decision pipeline. The default evaluation is offline;
live Gemini comparison is available only through an explicit command.

## Deliverables

### US-4.1: Golden Evaluation Dataset

The English [evaluation dataset](evals/test_cases.json) contains ten
scenarios adapted to the fictional English policy corpus and the existing
structured-fact requirements:

| Category | Cases | Expected route |
| --- | ---: | --- |
| Process versus AI | 2 | `PROCESS_CHANGE` |
| Deterministic rules | 2 | `DETERMINISTIC_RULE` |
| Policy guidance | 3 | `POLICY_GUIDANCE` |
| High-risk cases | 2 | `HITL_ESCALATION` |
| Uncertain coverage | 1 | `HITL_ESCALATION` |

The cases supply explicit facts where required, including PEP status and
previous complaints for the card-complaint rule. They require citations only
where the current pipeline is expected to return them; a policy reference in
an answer is not treated as a citation.

The checks cover the expected route, required document IDs, process notes,
HITL and uncertainty flags, and selected required or forbidden answer terms.
The uncertain-coverage case checks escalation, not proof that no policy exists.

### US-4.2: Evaluation Runner

[The runner](evals/run_evals.py) evaluates each case and produces a JSON
report containing individual checks and aggregate pass rate, routing accuracy,
average end-to-end latency, attempted LLM requests, and estimated cost.
It rejects empty datasets, duplicate case IDs, and invalid case fields.
Failed checks result in a nonzero exit status.

The default run evaluates the deterministic baseline. With
`--compare-models`, it additionally evaluates `gemini-2.5-flash-lite` and
`gemini-2.5-flash`. Only eligible policy-guidance cases invoke Gemini;
the other routes remain deterministic. The engine records request and response
character counts for estimating cost without changing the decision contract.

## Verification

Run the offline evaluation from the repository root:

```bash
python -m evals.run_evals
```

Result on 2026-12-01: **10/10 cases passed**, with **100% routing accuracy**,
zero Gemini requests, and zero estimated Gemini API cost for the offline run.
This result applies only to the ten selected scenarios, not to the full range
of banking cases. The generated `evals/last_report.json` is ignored by Git and
is overwritten by the next default run.

The full regression suite returned **78 passed**, with 11 Pydantic
deprecation warnings. [Evaluation tests](tests/test_evals.py) exercise failure
reporting, dataset validation, request counts, cost handling, and mocked model
comparisons. Python syntax compilation passed. Pylance type checking timed out
and was not completed.

## Cost and Model Comparison

For comparison, the runner estimates tokens as `ceil(characters / 4)` for
prompt and response text. It uses the illustrative input/output prices supplied
with the EPIC 4 example, in USD per million tokens:

| Model | Input | Output |
| --- | ---: | ---: |
| `gemini-2.5-flash-lite` | 0.10 | 0.40 |
| `gemini-2.5-flash` | 0.30 | 2.50 |

These are **unverified illustrative rates**, not current provider prices or
actual billing. The approximation excludes schema overhead, model thinking
tokens, caching, and billing rules. If a request fails without a response,
its cost and the total cost for that run are reported as unknown.

An explicit comparison can be started with:

```bash
python -m evals.run_evals --compare-models
```

This requires the optional Gemini SDK and `GEMINI_API_KEY`, and sends eligible
queries and retrieved policy sections to the provider. Use only authorized,
non-sensitive data. Model comparisons were tested using mocks; **no live
comparison was run**, so no real model-quality, latency, or cost comparison is
claimed.

## Limitations and Follow-up

- Ten scenarios and simple term checks cannot prove zero hallucinations,
  semantic grounding, citation relevance, policy coverage, or production
  readiness.
- The dataset and corpus are in English. Lexical retrieval does not translate
  the original Polish example queries.
- Latency is measured end to end on the local run and is not a benchmark of
  live model performance.
- The full dependency manifest currently fails to resolve
  `python-markdown==3.5.0`; use the minimal setup in
  [README](README.md#setup-and-installation).
- Broader independently reviewed scenarios, live model evaluation with
  appropriate safeguards, and static type checking remain follow-up work.
