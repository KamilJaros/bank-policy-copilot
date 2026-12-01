"""Local, pandas-free browser interface for reviewing prototype decisions."""

import argparse
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from http import cookies
from http.server import BaseHTTPRequestHandler, HTTPServer
from html import escape
import json
from pathlib import Path
import secrets
from typing import Any
from urllib.parse import parse_qs, urlsplit

from pydantic import ValidationError

from evals.run_evals import load_cases
from src.copilot.business_params import BusinessParameters
from src.copilot.engine import run_policy_copilot
from src.copilot.schemas import PolicyCopilotDecision
from src.ingestion import PolicyRetriever

ROOT = Path(__file__).resolve().parents[2]
AUDIT_PATH = ROOT / "evals" / "ui_review_log.jsonl"
PRESET_LABELS = {
    "EVAL-001": "Missing authorization phone",
    "EVAL-003": "Card complaint fast-track",
    "EVAL-005": "KYC renewal abroad",
    "EVAL-008": "Phishing risk",
    "EVAL-010": "Cryptocurrency mortgage",
}
REVIEW_ACTIONS = {
    "approve": "Approve copilot output",
    "escalate": "Escalate to policy owner or compliance",
    "process_ticket": "Flag a process ticket for engineering",
}
MAX_BODY_BYTES = 65536


@dataclass
class EvaluatedCase:
    query: str
    business_params: BusinessParameters
    has_missing_form_field: bool
    is_pep_or_fraud: bool
    mode: str
    decision: PolicyCopilotDecision


@dataclass
class Session:
    csrf_token: str = field(default_factory=lambda: secrets.token_urlsafe(32))
    inputs: dict[str, str] = field(default_factory=dict)
    evaluated: EvaluatedCase | None = None
    message: str = ""
    error: str = ""


class ReviewServer(HTTPServer):
    """Single-process local demonstration, not an authenticated audit system."""

    def __init__(
        self, port: int = 8501, *, audit_path: Path = AUDIT_PATH,
        policies_dir: Path = ROOT / "docs" / "policies",
        cases_path: Path = ROOT / "evals" / "test_cases.json",
    ) -> None:
        self.retriever = PolicyRetriever.from_directory(policies_dir)
        self.audit_path = audit_path
        self.sessions: dict[str, Session] = {}
        self.presets = {case.case_id: case for case in load_cases(cases_path) if case.case_id in PRESET_LABELS}
        missing = set(PRESET_LABELS) - self.presets.keys()
        if missing:
            raise ValueError(f"Missing UI preset cases: {', '.join(sorted(missing))}")
        super().__init__(("127.0.0.1", port), ReviewHandler)

    @property
    def origin(self) -> str:
        return f"http://127.0.0.1:{self.server_port}"

    def preset(self, case_id: str) -> dict[str, str]:
        if case_id == "custom":
            return {}
        case = self.presets[case_id]
        kwargs = case.kwargs.model_dump(exclude_unset=True)
        business = kwargs.pop("business_params", None) or {}
        values = {**business, **kwargs, "query": case.query}
        return {
            key: ("true" if value is True else "false" if value is False else str(value))
            for key, value in values.items() if value is not None
        }

    def append_review(self, entry: dict[str, Any]) -> None:
        self.audit_path.parent.mkdir(parents=True, exist_ok=True)
        with self.audit_path.open("a", encoding="utf-8") as file:
            file.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def recent_reviews(self, limit: int = 8) -> list[dict[str, Any]]:
        if not self.audit_path.exists():
            return []
        with self.audit_path.open(encoding="utf-8") as file:
            lines = deque((line for line in file if line.strip()), maxlen=limit)
        entries = [json.loads(line) for line in reversed(lines)]
        if not all(isinstance(entry, dict) for entry in entries):
            raise ValueError("Invalid review log entry")
        return entries


def _selected(value: str, current: str) -> str:
    return " selected" if value == current else ""


def _select(name: str, label: str, values: list[tuple[str, str]], inputs: dict[str, str]) -> str:
    options = "".join(
        f'<option value="{escape(value, quote=True)}"{_selected(value, inputs.get(name, ""))}>'
        f"{escape(text)}</option>"
        for value, text in values
    )
    return f'<label for="{name}">{label}</label><select id="{name}" name="{name}">{options}</select>'


def _input(name: str, label: str, inputs: dict[str, str], *, number: bool = False) -> str:
    kind = 'type="number" min="0" step="any"' if number else 'type="text"'
    return (
        f'<label for="{name}">{label}</label><input id="{name}" name="{name}" {kind} '
        f'value="{escape(inputs.get(name, ""), quote=True)}">'
    )


def _check(name: str, label: str, inputs: dict[str, str]) -> str:
    checked = " checked" if inputs.get(name) == "true" else ""
    return f'<label class="check"><input type="checkbox" name="{name}" value="true"{checked}> {label}</label>'


def _optional_bool(form: dict[str, str], key: str) -> bool | None:
    value = form.get(key, "")
    if value == "":
        return None
    if value not in ("true", "false"):
        raise ValueError(f"{key} must be unknown, yes, or no")
    return value == "true"


def _checkbox(form: dict[str, str], key: str) -> bool:
    value = form.get(key, "")
    if value not in ("", "true"):
        raise ValueError(f"Invalid value for {key}")
    return value == "true"


def _business_params(form: dict[str, str]) -> BusinessParameters:
    values: dict[str, Any] = {}
    for key in ("request_type", "kyc_status", "customer_segment"):
        if form.get(key):
            values[key] = form[key]
    for key in ("amount_pln", "requested_limit_pln", "current_daily_limit_pln"):
        if form.get(key):
            try:
                values[key] = float(form[key])
            except ValueError as exc:
                raise ValueError(f"{key} must be a number") from exc
    if form.get("prior_claims_180d"):
        try:
            values["prior_claims_180d"] = int(form["prior_claims_180d"])
        except ValueError as exc:
            raise ValueError("prior_claims_180d must be a whole number") from exc
    for key in ("pep_status", "account_over_six_months", "strong_customer_authentication"):
        value = _optional_bool(form, key)
        if value is not None:
            values[key] = value
    for key in ("missing_authorization_phone", "kyc_pesel_discrepancy_due_to_missing_field",
                "phishing_suspected", "sanctions_match", "high_risk_jurisdiction"):
        if _checkbox(form, key):
            values[key] = True
    return BusinessParameters.model_validate(values)


def _decision_html(session: Session) -> str:
    case = session.evaluated
    if case is None:
        return ""
    decision = case.decision
    citations = "".join(
        f"<details open><summary>{escape(c.doc_id)} (v{escape(c.version)}) - "
        f"{escape(c.section)}</summary><pre>{escape(c.quote)}</pre></details>"
        for c in decision.citations
    ) or "<p>No citation is attached to this decision.</p>"
    notes = ""
    if decision.process_improvement_note:
        notes += f"<h3>Process improvement</h3><p>{escape(decision.process_improvement_note)}</p>"
    if decision.missing_policy_coverage:
        notes += f"<h3>Coverage or case uncertainty</h3><p>{escape(decision.missing_policy_coverage)}</p>"
    actions = '<option value="">Select an outcome</option>' + "".join(
        f'<option value="{key}">{escape(label)}</option>' for key, label in REVIEW_ACTIONS.items()
    )
    snapshot = {
        "query": case.query,
        "business_params": case.business_params.model_dump(mode="json", exclude_none=True),
        "has_missing_form_field": case.has_missing_form_field,
        "is_pep_or_fraud": case.is_pep_or_fraud,
        "mode": case.mode,
    }
    return f"""
    <section class="panel"><h2>Decision: {escape(decision.route)}</h2>
    <p>Engine: {escape(decision.model_used)} | Requires human review: {decision.requires_hitl}</p>
    <p>Verify the answer and applicable policy conditions. Citations alone do not prove the answer.</p>
    <pre>{escape(decision.answer)}</pre>{notes}<h3>Policy citations</h3>{citations}
    <details><summary>Evaluated case and validated decision</summary>
    <pre>{escape(json.dumps({"case": snapshot, "decision": decision.model_dump()}, ensure_ascii=False, indent=2))}</pre></details>
    </section>
    <section class="panel"><h2>Record a review</h2>
    <p>This review applies to the evaluated case above, not unsent form edits.
    The reviewer ID is self-declared; this is not authenticated sign-off.</p>
    <form method="post" action="/review">
    <input type="hidden" name="csrf" value="{escape(session.csrf_token, quote=True)}">
    <label for="reviewer_id">Reviewer ID</label><input id="reviewer_id" name="reviewer_id" required maxlength="200">
    <label for="review_action">Review outcome</label><select id="review_action" name="review_action" required>{actions}</select>
    <label for="reviewer_note">Reviewer comment</label><textarea id="reviewer_note" name="reviewer_note" maxlength="4000"></textarea>
    <button type="submit">Save review locally</button></form></section>"""


def _render(server: ReviewServer, session: Session, message: str = "", error: str = "") -> str:
    inputs = session.inputs
    preset_links = ' | '.join(
        [f'<a href="/?preset=custom">Custom case</a>']
        + [f'<a href="/?preset={case_id}">{escape(label)}</a>' for case_id, label in PRESET_LABELS.items()]
    )
    unknown_yes_no = [("", "Unknown"), ("true", "Yes"), ("false", "No")]
    try:
        reviews = server.recent_reviews()
        history = "".join(
            f"<details><summary>{escape(str(entry.get('timestamp_utc', '')))} - "
            f"{escape(str(entry.get('review_action', '')))}</summary>"
            f"<pre>{escape(json.dumps(entry, ensure_ascii=False, indent=2))}</pre></details>"
            for entry in reviews
        ) or "<p>No reviews recorded yet.</p>"
    except (OSError, ValueError, json.JSONDecodeError):
        history = '<p class="error">Unable to read the local review log. Check the file and permissions.</p>'
    alert = f'<p class="notice">{escape(message)}</p>' if message else ""
    if error:
        alert += f'<p class="error" role="alert">{escape(error)}</p>'
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Bank policy copilot review</title>
<style>
body{{font:16px/1.5 system-ui,sans-serif;max-width:1100px;margin:auto;padding:1.5rem;color:#1c2938;background:#f4f7fa}}
h1,h2,h3{{line-height:1.2}} .panel{{background:white;border:1px solid #d5dfe8;border-radius:8px;padding:1rem;margin:1rem 0}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:.8rem}}
label{{display:block;font-weight:600;margin-top:.7rem}} input,select,textarea{{box-sizing:border-box;width:100%;padding:.5rem;font:inherit}}
textarea{{min-height:6rem}} .check{{font-weight:400}} .check input{{width:auto}} pre{{white-space:pre-wrap;overflow-wrap:anywhere}}
button{{background:#174a78;color:white;border:0;border-radius:5px;padding:.7rem 1rem;margin-top:1rem;cursor:pointer}}
.notice{{padding:.7rem;background:#e6f4ea}} .error{{padding:.7rem;background:#fde8e8}} a{{color:#174a78}}
</style></head><body>
<h1>Bank policy copilot review</h1>
<p>Fictional policies only. Prototype for local demonstration, not banking decisions or production audit.</p>
<p class="error">Do not enter customer information, credentials, confidential policies, or other sensitive data.
Reviews are stored in plaintext on this computer and reviewer IDs are not authenticated.</p>
<section class="panel"><h2>Case</h2><p>Presets: {preset_links}</p>{alert}
<form method="post" action="/evaluate">
<input type="hidden" name="csrf" value="{escape(session.csrf_token, quote=True)}">
<label for="query">Operational query</label><textarea id="query" name="query" required maxlength="12000">{escape(inputs.get("query", ""))}</textarea>
<div class="grid">
<div>{_select("request_type", "Request type", [("", "Unknown"), ("card_complaint", "Card complaint"), ("transfer_complaint", "Transfer complaint"), ("outgoing_transaction", "Outgoing transaction"), ("limit_change", "Limit change")], inputs)}</div>
<div>{_input("amount_pln", "Transaction amount (PLN, optional)", inputs, number=True)}</div>
<div>{_select("kyc_status", "KYC status", [("", "Unknown"), ("KYC_VERIFIED", "Verified"), ("KYC_EXPIRED", "Expired"), ("pending", "Pending"), ("failed", "Failed")], inputs)}</div>
<div>{_select("pep_status", "PEP status", unknown_yes_no, inputs)}</div>
<div>{_input("prior_claims_180d", "Prior complaints in 180 days (optional)", inputs, number=True)}</div>
<div>{_select("customer_segment", "Customer segment", [("", "Unknown"), ("retail", "Retail"), ("affluent", "Affluent"), ("sme", "SME"), ("political_exposed", "Political exposed"), ("sanctioned", "Sanctioned")], inputs)}</div>
<div>{_input("current_daily_limit_pln", "Current daily limit (PLN, optional)", inputs, number=True)}</div>
<div>{_input("requested_limit_pln", "Requested daily limit (PLN, optional)", inputs, number=True)}</div>
<div>{_select("account_over_six_months", "Account over six months old", unknown_yes_no, inputs)}</div>
<div>{_select("strong_customer_authentication", "Strong customer authentication", unknown_yes_no, inputs)}</div>
</div>
{_check("missing_authorization_phone", "Missing authorization phone in limit request", inputs)}
{_check("kyc_pesel_discrepancy_due_to_missing_field", "KYC / PESEL discrepancy caused by a missing form field", inputs)}
{_check("has_missing_form_field", "Other missing form field (requires review)", inputs)}
{_check("is_pep_or_fraud", "Potential PEP or fraud risk", inputs)}
{_check("phishing_suspected", "Suspected phishing", inputs)}
{_check("sanctions_match", "Potential sanctions match", inputs)}
{_check("high_risk_jurisdiction", "Potential high-risk jurisdiction", inputs)}
{_select("mode", "Synthesis mode", [("", "Offline (deterministic)"), ("auto", "Offline (auto)"), ("llm", "Gemini (external)")], inputs)}
{_select("model_name", "Gemini model", [("", "gemini-2.5-flash"), ("gemini-2.5-flash-lite", "gemini-2.5-flash-lite")], inputs)}
<label class="check"><input type="checkbox" name="allow_external" value="true">
I understand that Gemini mode sends the query and retrieved policy sections to an external provider.</label>
<button type="submit">Evaluate case</button></form></section>
{_decision_html(session)}
<section class="panel"><h2>Recent local reviews</h2>{history}</section>
</body></html>"""


class ReviewHandler(BaseHTTPRequestHandler):
    server: ReviewServer

    def _redirect(self, session: Session, *, message: str = "", error: str = "") -> None:
        session.message = message
        session.error = error
        self.send_response(303)
        self.send_header("Location", "/")
        self.send_header("Content-Length", "0")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

    def _send(self, status: int, body: str, *, session_id: str | None = None) -> None:
        encoded = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'")
        if session_id is not None:
            self.send_header("Set-Cookie", f"review_session={session_id}; HttpOnly; SameSite=Strict; Path=/")
        self.end_headers()
        self.wfile.write(encoded)

    def _valid_host(self) -> bool:
        return self.headers.get("Host", "") == f"127.0.0.1:{self.server.server_port}"

    def _session_id(self) -> str | None:
        jar = cookies.SimpleCookie()
        try:
            jar.load(self.headers.get("Cookie", ""))
        except cookies.CookieError:
            return None
        morsel = jar.get("review_session")
        return morsel.value if morsel is not None else None

    def do_GET(self) -> None:
        if not self._valid_host():
            self._send(400, "Invalid host")
            return
        target = urlsplit(self.path)
        if target.path != "/":
            self._send(404, "Not found")
            return
        parameters = parse_qs(target.query)
        preset = parameters.get("preset", [None])[0]
        if preset is not None and preset != "custom" and preset not in self.server.presets:
            self._send(400, "Unknown preset")
            return
        session_id = self._session_id()
        if session_id not in self.server.sessions:
            session_id = secrets.token_urlsafe(32)
            self.server.sessions[session_id] = Session()
        session = self.server.sessions[session_id]
        if preset is not None:
            session.inputs = self.server.preset(preset)
            session.evaluated = None
            session.message = ""
            session.error = ""
        body = _render(self.server, session, message=session.message, error=session.error)
        session.message = ""
        session.error = ""
        self._send(200, body, session_id=session_id)

    def do_POST(self) -> None:
        if not self._valid_host() or self.headers.get("Origin") != self.server.origin:
            self._send(403, "Invalid origin")
            return
        session_id = self._session_id()
        if session_id not in self.server.sessions:
            self._send(403, "Session expired")
            return
        session = self.server.sessions[session_id]
        if self.headers.get_content_type() != "application/x-www-form-urlencoded":
            self._send(415, "Unsupported form content")
            return
        try:
            length = int(self.headers.get("Content-Length", ""))
            if length < 1 or length > MAX_BODY_BYTES:
                raise ValueError("Invalid form length")
            values = parse_qs(self.rfile.read(length).decode("utf-8"), keep_blank_values=True,
                              strict_parsing=True, max_num_fields=100)
            if any(len(value) != 1 for value in values.values()):
                raise ValueError("Duplicate form field")
            form = {key: value[0] for key, value in values.items()}
        except (ValueError, UnicodeDecodeError):
            self._send(400, "Invalid form submission")
            return
        if not secrets.compare_digest(form.get("csrf", ""), session.csrf_token):
            self._send(403, "Invalid form token")
            return
        if self.path == "/evaluate":
            self._evaluate(session, form)
        elif self.path == "/review":
            self._review(session, form)
        else:
            self._send(404, "Not found")

    def _evaluate(self, session: Session, form: dict[str, str]) -> None:
        session.evaluated = None
        session.inputs = {key: value for key, value in form.items() if key not in ("csrf", "allow_external")}
        try:
            query = form.get("query", "").strip()
            if not query or len(query) > 12000:
                raise ValueError("Enter a query of at most 12,000 characters.")
            mode = form.get("mode", "") or "deterministic"
            if mode not in ("deterministic", "auto", "llm"):
                raise ValueError("Invalid synthesis mode.")
            if mode == "llm" and not _checkbox(form, "allow_external"):
                raise ValueError("Confirm external data transmission before using Gemini.")
            model_name = form.get("model_name", "") or "gemini-2.5-flash"
            if model_name not in ("gemini-2.5-flash", "gemini-2.5-flash-lite"):
                raise ValueError("Invalid model.")
            params = _business_params(form)
            missing = _checkbox(form, "has_missing_form_field")
            risk = _checkbox(form, "is_pep_or_fraud")
            decision = run_policy_copilot(
                query, self.server.retriever, business_params=params,
                has_missing_form_field=missing, is_pep_or_fraud=risk,
                mode=mode, model_name=model_name,
            )
            session.evaluated = EvaluatedCase(query, params, missing, risk, mode, decision)
        except (ValueError, ValidationError) as exc:
            self._redirect(session, error=str(exc))
            return
        self._redirect(session, message="Case evaluated.")

    def _review(self, session: Session, form: dict[str, str]) -> None:
        case = session.evaluated
        reviewer = form.get("reviewer_id", "").strip()
        action = form.get("review_action", "")
        note = form.get("reviewer_note", "").strip()
        if case is None or not reviewer or len(reviewer) > 200 or action not in REVIEW_ACTIONS or len(note) > 4000:
            self._redirect(session, error="Evaluate a case and provide a reviewer ID and review outcome.")
            return
        entry = {
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "reviewer_id": reviewer,
            "review_action": REVIEW_ACTIONS[action],
            "reviewer_note": note,
            "query": case.query,
            "business_params": case.business_params.model_dump(mode="json", exclude_none=True),
            "has_missing_form_field": case.has_missing_form_field,
            "is_pep_or_fraud": case.is_pep_or_fraud,
            "mode": case.mode,
            "decision": case.decision.model_dump(mode="json"),
        }
        try:
            self.server.append_review(entry)
        except OSError:
            self._redirect(session, error="Could not save the local review log. Check file permissions.")
            return
        self._redirect(session, message="Review saved locally.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the local policy copilot review UI.")
    parser.add_argument("--port", type=int, default=8501, help="Local port (default: 8501)")
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error("port must be between 0 and 65535")
    server = ReviewServer(args.port)
    print(f"Review UI available at {server.origin}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
