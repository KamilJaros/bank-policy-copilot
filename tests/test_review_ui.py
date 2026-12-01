import http.client
import json
import re
import subprocess
import sys
from threading import Thread
from urllib.parse import urlencode

import pytest

from src.ui.app import ReviewServer


@pytest.fixture
def server(tmp_path):
    instance = ReviewServer(0, audit_path=tmp_path / "reviews.jsonl")
    thread = Thread(target=instance.serve_forever, daemon=True)
    thread.start()
    yield instance
    instance.shutdown()
    instance.server_close()
    thread.join(timeout=5)


def request(server, path, *, values=None, cookie=None, origin=True, host=None, follow=True):
    connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
    headers = {}
    if cookie:
        headers["Cookie"] = cookie
    if host:
        headers["Host"] = host
    if values is not None:
        headers["Content-Type"] = "application/x-www-form-urlencoded"
        if origin:
            headers["Origin"] = server.origin
        connection.request("POST", path, body=urlencode(values), headers=headers)
    else:
        connection.request("GET", path, headers=headers)
    response = connection.getresponse()
    body = response.read().decode("utf-8")
    result = response.status, dict(response.getheaders()), body
    connection.close()
    if result[0] == 303 and follow:
        return request(server, result[1]["Location"], cookie=cookie)
    return result


def open_preset(server, preset):
    status, headers, body = request(server, f"/?preset={preset}")
    assert status == 200
    cookie = headers["Set-Cookie"].split(";", 1)[0]
    token = re.search(r'name="csrf" value="([^"]+)"', body).group(1)
    return cookie, token


@pytest.mark.parametrize("preset,route", [
    ("EVAL-001", "PROCESS_CHANGE"),
    ("EVAL-003", "DETERMINISTIC_RULE"),
    ("EVAL-005", "POLICY_GUIDANCE"),
    ("EVAL-008", "HITL_ESCALATION"),
    ("EVAL-010", "HITL_ESCALATION"),
])
def test_preset_scenarios_render_expected_routes(server, preset, route):
    cookie, token = open_preset(server, preset)
    values = {**server.preset(preset), "csrf": token}
    status, _, body = request(server, "/evaluate", values=values, cookie=cookie)
    assert status == 200
    assert f"Decision: {route}" in body
    if preset == "EVAL-005":
        assert "POL-KYC-001" in body
        assert "no AML alerts" in body


def test_unknown_pep_is_not_assumed_safe(server):
    cookie, token = open_preset(server, "EVAL-003")
    values = {**server.preset("EVAL-003"), "csrf": token}
    values.pop("pep_status")
    _, _, body = request(server, "/evaluate", values=values, cookie=cookie)
    assert "Decision: HITL_ESCALATION" in body


def test_review_saves_the_evaluated_snapshot_not_submitted_edits(server):
    cookie, token = open_preset(server, "EVAL-003")
    original = server.preset("EVAL-003")
    request(server, "/evaluate", values={**original, "csrf": token}, cookie=cookie)
    status, _, body = request(server, "/review", cookie=cookie, values={
        "csrf": token, "reviewer_id": "demo-reviewer", "review_action": "escalate",
        "reviewer_note": "<script>unsafe</script>", "query": "unsent edits",
    })
    assert status == 200 and "Review saved locally." in body
    assert "<script>unsafe</script>" not in body
    assert "&lt;script&gt;unsafe&lt;/script&gt;" in body
    entry = json.loads(server.audit_path.read_text(encoding="utf-8"))
    assert entry["query"] == original["query"]
    assert entry["business_params"]["pep_status"] is False
    assert entry["decision"]["route"] == "DETERMINISTIC_RULE"
    assert token not in json.dumps(entry)


def test_review_redirects_so_refresh_does_not_duplicate_entry(server):
    cookie, token = open_preset(server, "EVAL-003")
    request(server, "/evaluate", values={**server.preset("EVAL-003"), "csrf": token}, cookie=cookie)
    status, headers, _ = request(server, "/review", cookie=cookie, follow=False, values={
        "csrf": token, "reviewer_id": "reviewer", "review_action": "approve",
    })
    assert status == 303 and headers["Location"] == "/"
    request(server, "/", cookie=cookie)
    request(server, "/", cookie=cookie)
    assert len(server.audit_path.read_text(encoding="utf-8").splitlines()) == 1


def test_failed_evaluation_clears_previous_result(server):
    cookie, token = open_preset(server, "EVAL-003")
    request(server, "/evaluate", values={**server.preset("EVAL-003"), "csrf": token}, cookie=cookie)
    _, _, body = request(server, "/evaluate", values={"query": "", "csrf": token}, cookie=cookie)
    assert "Enter a query" in body
    assert "Record a review" not in body
    _, _, body = request(server, "/review", cookie=cookie, values={
        "csrf": token, "reviewer_id": "reviewer", "review_action": "approve",
    })
    assert "Evaluate a case" in body
    assert not server.audit_path.exists()


def test_external_mode_requires_explicit_confirmation(server, monkeypatch):
    cookie, token = open_preset(server, "EVAL-005")
    def unexpected_call(*args, **kwargs):
        pytest.fail("unconfirmed Gemini mode must not execute")
    monkeypatch.setattr("src.ui.app.run_policy_copilot", unexpected_call)
    _, _, body = request(server, "/evaluate", cookie=cookie, values={
        **server.preset("EVAL-005"), "csrf": token, "mode": "llm",
    })
    assert "Confirm external data transmission" in body


def test_cross_origin_host_and_invalid_token_are_rejected(server):
    cookie, token = open_preset(server, "EVAL-005")
    values = {**server.preset("EVAL-005"), "csrf": token}
    assert request(server, "/evaluate", values=values, cookie=cookie, origin=False)[0] == 403
    assert request(server, "/evaluate", values={**values, "csrf": "wrong"}, cookie=cookie)[0] == 403
    assert request(server, "/", host="example.test")[0] == 400
    assert request(server, "/evaluate", values=values, cookie=None)[0] == 403


def test_review_write_errors_are_reported(server, tmp_path):
    server.audit_path = tmp_path
    cookie, token = open_preset(server, "EVAL-003")
    request(server, "/evaluate", values={**server.preset("EVAL-003"), "csrf": token}, cookie=cookie)
    _, _, body = request(server, "/review", cookie=cookie, values={
        "csrf": token, "reviewer_id": "reviewer", "review_action": "approve",
    })
    assert "Could not save the local review log" in body
    assert "Review saved locally." not in body


def test_local_ui_does_not_import_pandas_or_streamlit():
    code = """
import importlib.abc
import sys
class Block(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in {'pandas', 'streamlit'}:
            raise RuntimeError('Forbidden dependency: ' + fullname)
sys.meta_path.insert(0, Block())
from src.ui.app import ReviewServer, Session, _render
from src.copilot.engine import run_policy_copilot
server = ReviewServer(0)
try:
    assert 'Bank policy copilot review' in _render(server, Session())
    decision = run_policy_copilot('chargeback complaint deadline', server.retriever)
    assert decision.route == 'POLICY_GUIDANCE'
    assert 'pandas' not in sys.modules and 'streamlit' not in sys.modules
finally:
    server.server_close()
"""
    subprocess.run([sys.executable, "-c", code], check=True, capture_output=True, text=True)
