# EPIC 5: Local Review Interface

**Scope:** Browser-based case evaluation and local human review

**Snapshot date:** 2026-12-01

EPIC 5 adds a local review interface for the existing policy copilot. It uses
fictional policies and cases and is intended for demonstration, not production
banking decisions or compliance audit.

## Deliverables

### Case Evaluation

[The review UI](src/ui/app.py) provides a free-text query, structured business
facts and risk flags, plus five presets drawn from the
[evaluation dataset](evals/test_cases.json). The presets cover process
change, a deterministic complaint rule, KYC guidance and escalation cases.

The interface calls the existing copilot engine and displays the route, answer,
model or engine used, human-review flag, policy citations when available,
process notes and uncertainty. It also exposes the evaluated case and validated
decision. Unknown facts, including PEP status and prior complaints, are not
silently treated as safe. A citation is not proof that the answer is correct
or applicable.

### Human Review and Local History

After evaluation, a reviewer may record approval, escalation or a process
ticket, with a reviewer ID and optional comment. The saved record includes a
UTC timestamp, the case facts, decision, outcome and comment. It applies to
the **last evaluated case**, not unsent edits in the form. Recent entries are
shown in the interface.

Reviews are appended to `evals/ui_review_log.jsonl`, which is ignored by Git.
The file is plaintext and reviewer IDs are self-declared; this is not
authenticated sign-off or a tamper-resistant audit trail. Read and write
errors are reported in the UI. Redirecting after form submission prevents an
ordinary page refresh from resubmitting a saved review.

### Implementation Choice and Data Handling

To meet the agreed strict no-pandas requirement for the minimal UI runtime,
the prototype uses Python's standard-library HTTP server instead of Streamlit.
The server binds to `127.0.0.1`; it must not be exposed to a network. Form
requests use CSRF tokens and Host/Origin checks; the UI also uses restrictive
browser headers and HTML escaping. These safeguards do not make it an
authenticated or production-hardened service.

Deterministic and auto modes run offline. Gemini mode requires explicit
confirmation in the UI, the optional SDK and `GEMINI_API_KEY`. Eligible
requests send the query and retrieved policy sections to the external
provider. Use only fictional, non-sensitive data; do not enter customer data,
credentials or confidential policies.

## Running the UI

Install the minimal dependencies described in
[README](README.md#setup-and-installation), then run from the repository root:

```bash
python -m src.ui.app
```

Open `http://127.0.0.1:8501/`. Use `--port 8502` to select another port and
Ctrl+C to stop the server. Select a preset or enter a case, evaluate it, check
the result and policy conditions, and optionally save a review.

## Verification

On 2026-12-01:

- The full regression suite returned **91 passed**, with 11 Pydantic
  deprecation warnings. The focused [UI tests](tests/test_review_ui.py)
  returned **13 passed** and cover the presets, unknown PEP status, review
  snapshots, refresh behavior, request checks, Gemini consent and write
  failures.
- The offline evaluation returned **10/10 cases passed**, with no Gemini
  requests. This is a limited scenario check, not proof of grounding, safety
  or production readiness.
- The browser displayed and evaluated a card-complaint preset. A separate
  minimal environment without pandas or Streamlit also served the UI and
  evaluated a KYC guidance preset with citations in the browser.
- Python syntax compilation passed. Pylance syntax checks timed out; a
  completed Pylance type check is not claimed. No live Gemini call was tested.

## Limitations and Follow-up

- The plaintext review log can be read or changed by anyone with appropriate
  local access. Local users able to access the server can view recent reviews;
  reviewer identity is not verified. Production use would require appropriate
  authentication, authorization, privacy, retention and audit controls.
- The minimal UI runtime was verified without pandas, but removing direct
  Streamlit and pandas dependencies does not establish that the full legacy
  dependency manifest is pandas-free. That manifest also currently fails to
  resolve `python-markdown==3.5.0`; use the minimal setup in the README.
- Live Gemini behavior, broader user acceptance, static type checking and
  operational security remain unverified. The application does not execute
  transactions and is not approved for real banking decisions.
