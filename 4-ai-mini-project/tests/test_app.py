"""UI-level tests using Streamlit's headless AppTest (no browser, no network)."""
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import llm  # noqa: E402


def _button(at, label):
    return next(b for b in at.button if label in b.label)


def _start(monkeypatch, with_key=False):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    if with_key:
        monkeypatch.setenv("GROQ_API_KEY", "fake-key-for-test")
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
    at.checkbox[0].check().run()  # use bundled sample CSV
    return at


# T18 - nothing is applied until the user approves; "apply" with nothing ticked only warns
def test_T18_no_change_without_approval(monkeypatch):
    at = _start(monkeypatch)
    _button(at, "Suggest cleaning rules").click().run()
    assert at.session_state["rules"], "fallback suggestions expected without an API key"
    _button(at, "Apply approved rules").click().run()
    assert "cleaned" not in at.session_state
    assert any("No rules approved" in w.value for w in at.warning)


# T19 - approving rules executes them with pandas, logs applied + rejected, shows rows before/after
def test_T19_approve_and_apply(monkeypatch):
    at = _start(monkeypatch)
    _button(at, "Suggest cleaning rules").click().run()
    rules = at.session_state["rules"]
    approve = {i for i, r in enumerate(rules) if r["fix"] in ("title_case", "drop_duplicates")}
    for i in approve:
        at.checkbox(key=f"approve_{i}").check()
    at.run()
    _button(at, "Apply approved rules").click().run()
    cleaned, log = at.session_state["cleaned"], at.session_state["log"]
    assert len(cleaned) == 115  # 5 duplicate records removed
    statuses = [e["status"] for e in log]
    assert statuses.count("applied") == len(approve)
    assert statuses.count("rejected_by_user") == len(rules) - len(approve)
    assert not at.exception


# T20 - AI path with a fake Groq client: valid rule shown, hallucinated rule blocked and reported
def test_T20_ai_path_with_fake_client(monkeypatch):
    payloads = iter([
        {"rules": [
            {"column": "city", "issue": "variants", "fix": "map_city_variants",
             "example_before": "Madras", "example_after": "Chennai"},
            {"column": "email", "issue": "x", "fix": "rewrite_with_ai"},
        ]},
        {"mapping": {"Madras": "Chennai", "Bombay": "Mumbai"}},
    ])

    def create(**kw):
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(next(payloads))))])

    fake = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    monkeypatch.setattr(llm, "get_client", lambda key: fake)
    at = _start(monkeypatch, with_key=True)
    _button(at, "Suggest cleaning rules").click().run()
    rules = at.session_state["rules"]
    assert [r["fix"] for r in rules] == ["map_city_variants"]
    assert rules[0]["mapping"]["madras"] == "Chennai"
    assert len(at.session_state["rejected_msgs"]) == 1
    at.checkbox(key="approve_0").check().run()
    _button(at, "Apply approved rules").click().run()
    assert "Madras" not in set(at.session_state["cleaned"]["city"])


# T21 - Groq failure in the UI: clear error + automatic offline fallback, no crash
def test_T21_api_error_falls_back(monkeypatch):
    def boom(**kw):
        raise RuntimeError("503 service unavailable")
    fake = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=boom)))
    monkeypatch.setattr(llm, "get_client", lambda key: fake)
    at = _start(monkeypatch, with_key=True)
    _button(at, "Suggest cleaning rules").click().run()
    assert any("Groq API error" in e.value for e in at.error)
    assert at.session_state["rules"] and all(r["source"] == "fallback" for r in at.session_state["rules"])
    assert not at.exception
