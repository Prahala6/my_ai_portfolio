"""Groq API layer. The LLM only ever sees profile counts + small column samples."""
from __future__ import annotations

import json
import os
from pathlib import Path

from dotenv import load_dotenv

import cleaning

load_dotenv()  

PROMPT_DIR = Path(__file__).parent / "prompts"
DEFAULT_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
# Prompt versions are switchable so the "ONE prompt change" experiment can be reproduced.
CITY_PROMPT_VERSION = os.getenv("CITY_PROMPT_VERSION", "v2")


class LLMError(Exception):
    """Raised with a message that is safe to show directly in the UI."""


def load_prompt(name: str) -> str:
    return (PROMPT_DIR / f"{name}.txt").read_text(encoding="utf-8")


def render(template: str, **kw) -> str:
    # str.replace (not .format) because the templates contain literal JSON braces.
    for k, v in kw.items():
        template = template.replace("{" + k + "}", v)
    return template


def get_client(api_key: str | None):
    if not api_key:
        raise LLMError("GROQ_API_KEY is not set. Add it to .env or Streamlit secrets, "
                       "or use the offline fallback suggestions.")
    try:
        from groq import Groq
    except ImportError as e:  # pragma: no cover
        raise LLMError("The 'groq' package is not installed (pip install -r requirements.txt).") from e
    return Groq(api_key=api_key)


def call_json(client, prompt: str, model: str = DEFAULT_MODEL) -> dict:
    """One Groq chat call that must return a JSON object. Raises LLMError with a clear message."""
    try:
        resp = client.chat.completions.create(
            model=model,
            messages=[{"role": "system", "content": "You reply with a single valid JSON object only."},
                      {"role": "user", "content": prompt}],
            temperature=0,
            response_format={"type": "json_object"},
        )
    except Exception as e:  # network, auth, rate limit, bad model name ...
        name = type(e).__name__
        raise LLMError(f"Groq API error ({name}): {str(e)[:200]}") from e
    text = (resp.choices[0].message.content or "").strip()
    if not text:
        raise LLMError("The AI returned an empty response.")
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise LLMError("The AI returned invalid JSON, so nothing was suggested.") from e
    if not isinstance(data, dict):
        raise LLMError("The AI returned JSON in an unexpected shape.")
    return data


def suggest_rules(client, df, model: str = DEFAULT_MODEL) -> tuple[list[dict], list[str]]:
    """Return (valid_rules, rejected_messages). Rejections are shown to the user, not hidden."""
    prof = cleaning.profile(df)
    slim = {k: prof[k] for k in ("rows", "exact_duplicate_rows", "duplicate_records_insensitive", "issues")}
    slim["columns_missing_and_empty"] = {c: {"missing": v["missing"], "entirely_empty": v["entirely_empty"]}
                                         for c, v in prof["column_profile"].items()}
    prompt = render(
        load_prompt("suggest_rules_v1"),
        allowed_fixes=json.dumps(cleaning.FIXES, indent=1),
        profile_json=json.dumps(slim),
        samples_json=json.dumps(cleaning.column_samples(df)),
    )
    data = call_json(client, prompt, model)
    raw = data.get("rules")
    if not isinstance(raw, list) or not raw:
        raise LLMError("The AI returned no rules (empty or malformed 'rules' list).")
    valid, rejected, seen = [], [], set()
    for r in raw:
        ok, why = cleaning.validate_rule(r, df, need_mapping=False)
        if not ok:
            rejected.append(f"{(r or {}).get('fix', '?') if isinstance(r, dict) else '?'} on "
                            f"{(r or {}).get('column', '?') if isinstance(r, dict) else '?'}: {why}")
            continue
        key = (r["column"], r["fix"])
        if key in seen:
            continue
        seen.add(key)
        r["ai_example"] = (r.get("example_before", ""), r.get("example_after", ""))
        r["source"] = "ai"
        valid.append(r)
    return valid, rejected


def suggest_city_mapping(client, df, model: str = DEFAULT_MODEL,
                         version: str | None = None) -> tuple[dict, list[str]]:
    version = version or CITY_PROMPT_VERSION
    cities = cleaning.unique_cities(df)  # distinct values only, never rows
    prompt = render(load_prompt(f"city_map_{version}"), cities_json=json.dumps(cities))
    data = call_json(client, prompt, model)
    mapping = data.get("mapping")
    if not isinstance(mapping, dict):
        raise LLMError("The AI returned no city mapping.")
    return cleaning.clean_city_mapping(mapping, df)


def explain_report(client, df, model: str = DEFAULT_MODEL) -> str:
    prof = cleaning.profile(df)
    slim = {k: prof[k] for k in ("rows", "duplicate_records_insensitive", "issues", "quality_score")}
    slim["missing_by_column"] = {c: v["missing"] for c, v in prof["column_profile"].items()}
    data = call_json(client, render(load_prompt("explain_report_v1"), profile_json=json.dumps(slim)), model)
    text = data.get("explanation")
    if not isinstance(text, str) or not text.strip():
        raise LLMError("The AI returned no explanation.")
    return text.strip()
