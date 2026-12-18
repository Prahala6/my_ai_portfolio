"""Messy Data Cleaning Assistant (AI-60) - Streamlit UI.

Flow: upload -> validate -> profile -> explain -> AI suggests rules -> USER approves ->
pandas executes -> before/after + score -> download cleaned CSV + cleaning log.
"""
import json
import os
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

import cleaning
import llm

load_dotenv()
SAMPLE = Path(__file__).parent / "data" / "messy_contacts.csv"

st.set_page_config(page_title="Messy Data Cleaning Assistant", page_icon="🧹", layout="wide")


def get_api_key() -> str | None:
    try:
        if "GROQ_API_KEY" in st.secrets:
            return st.secrets["GROQ_API_KEY"]
    except  Exception:  # no secrets.toml present
        pass
    return os.getenv("GROQ_API_KEY")


def reset_state():
    for k in ("rules", "rejected_msgs", "explanation", "cleaned", "log", "notes"):
        st.session_state.pop(k, None)
    for k in [k for k in st.session_state if str(k).startswith("approve_")]:
        del st.session_state[k]


# ------------------------------------------------------------------ sidebar
with st.sidebar:
    st.header("Settings")
    api_key = get_api_key()
    st.write("Groq API key:", "✅ found" if api_key else "❌ not set")
    model = st.text_input("Groq model", value=llm.DEFAULT_MODEL)
    use_ai = st.toggle("Use AI suggestions (Groq)", value=bool(api_key),
                       help="Off = deterministic offline suggestions from the pandas profile.")
    st.caption("Only counts and a few sample values per column are sent to the AI - never the whole file.")
    st.caption("Do not upload real personal or confidential data.")

st.title("🧹 Messy Data Cleaning Assistant")
st.caption("AI suggests · you approve · pandas executes · everything is logged.")

# ------------------------------------------------------------------ upload
up = st.file_uploader("Upload a messy contacts CSV", type=["csv"])
use_sample = st.checkbox("…or use the bundled sample (data/messy_contacts.csv)", value=False)

source = None
if up is not None:
    source, name = up, up.name
elif use_sample and SAMPLE.exists():
    source, name = SAMPLE, SAMPLE.name

if source is None:
    st.info("Upload a CSV with columns: " + ", ".join(cleaning.REQUIRED_COLUMNS))
    st.stop()

try:
    raw = cleaning.load_csv(source)
except pd.errors.EmptyDataError:
    st.error("The file is empty. Please upload a CSV with a header row and data.")
    st.stop()
except (pd.errors.ParserError, UnicodeDecodeError) as e:
    st.error(f"Could not read this file as a CSV ({type(e).__name__}). Check the delimiter/encoding.")
    st.stop()

err = cleaning.validate_df(raw)
if err:
    st.error(err)
    st.stop()

sig = (name, len(raw), tuple(raw.columns))
if st.session_state.get("sig") != sig:
    reset_state()
    st.session_state["sig"] = sig

st.subheader("1 · Preview")
st.dataframe(raw.head(50), width="stretch")
st.caption(f"{len(raw)} rows × {raw.shape[1]} columns")

# ------------------------------------------------------------------ quality report
st.subheader("2 · Data quality report (computed by pandas)")
prof = cleaning.profile(raw)
c1, c2, c3, c4 = st.columns(4)
c1.metric("Rows", prof["rows"])
c2.metric("Quality score", f'{prof["quality_score"]}/100')
c3.metric("Duplicate records", prof["duplicate_records_insensitive"],
          help="Case/format-insensitive: same name + phone digits + email.")
c4.metric("Invalid emails", prof["issues"].get("email_invalid", 0))

cols_df = pd.DataFrame(prof["column_profile"]).T[["missing", "missing_pct", "unique", "entirely_empty"]]
st.dataframe(cols_df, width="stretch")
st.dataframe(pd.Series(prof["issues"], name="count").to_frame(), width="stretch")
for c, v in prof["column_profile"].items():
    if v["entirely_empty"]:
        st.warning(f"Column '{c}' is entirely empty.")

if st.button("Explain this report in plain language"):
    if not use_ai:
        st.info("Turn on AI suggestions in the sidebar to get an AI explanation.")
    else:
        try:
            with st.spinner("Asking Groq…"):
                st.session_state["explanation"] = llm.explain_report(llm.get_client(api_key), raw, model)
        except llm.LLMError as e:
            st.error(str(e))
if "explanation" in st.session_state:
    st.info(st.session_state["explanation"])
    st.caption("AI wording only - all numbers above come from pandas.")

# ------------------------------------------------------------------ suggestions
st.subheader("3 · Suggested cleaning rules")
if st.button("Suggest cleaning rules", type="primary"):
    reset_keep = {k: st.session_state[k] for k in ("sig", "explanation") if k in st.session_state}
    reset_state()
    st.session_state.update(reset_keep)
    rules, rejected, notes = [], [], []
    fuzzy = cleaning.fuzzy_city_map(raw["city"])
    if use_ai:
        try:
            client = llm.get_client(api_key)
            with st.spinner("Asking Groq for rules…"):
                rules, rejected = llm.suggest_rules(client, raw, model)
            for r in rules:
                if r["fix"] == "map_city_variants":
                    try:
                        ai_map, dropped = llm.suggest_city_mapping(client, raw, model)
                        r["mapping"] = cleaning.merge_city_maps(ai_map, fuzzy)
                        notes += [f"Dropped invalid AI city mapping: {d}" for d in dropped]
                    except llm.LLMError as e:
                        r["mapping"] = fuzzy
                        notes.append(f"City mapping AI call failed ({e}); using offline fuzzy mapping instead.")
        except llm.LLMError as e:
            st.error(f"{e} Showing offline fallback suggestions instead.")
            rules = []
    if not rules:
        rules = cleaning.fallback_rules(raw)
        if use_ai:
            notes.append("No usable AI rules - these are deterministic fallback suggestions.")
    # final safety net: re-validate everything and attach REAL examples computed by pandas
    final = []
    for r in rules:
        ok, why = cleaning.validate_rule(r, raw)
        if not ok:
            rejected.append(f"{r.get('fix')} on {r.get('column')}: {why}")
            continue
        r["example_before"], r["example_after"] = cleaning.rule_example(raw, r)
        final.append(r)
    st.session_state.update(rules=final, rejected_msgs=rejected, notes=notes)

for n in st.session_state.get("notes", []):
    st.warning(n)
if st.session_state.get("rejected_msgs"):
    with st.expander(f"⚠️ {len(st.session_state['rejected_msgs'])} AI suggestion(s) blocked by validation"):
        for m in st.session_state["rejected_msgs"]:
            st.write("•", m)

rules = st.session_state.get("rules")
if rules is not None and not rules:
    st.success("No cleaning rules needed - the data already looks clean for these checks.")

if rules:
    st.write("Tick the rules you **approve**. Nothing runs until you press *Apply approved rules*.")
    for i, r in enumerate(rules):
        label = f'{r["column"]} · {cleaning.FIXES[r["fix"]]}  ({r["source"]})'
        with st.expander(f"{label} - {r['issue']}", expanded=False):
            st.checkbox("Approve this rule", key=f"approve_{i}")
            a, b = st.columns(2)
            a.caption("AI-claimed example" if r["source"] == "ai" else "Example")
            ai_ex = r.get("ai_example", ("", ""))
            a.code(f"{ai_ex[0]!r} → {ai_ex[1]!r}" if r["source"] == "ai" else "-")
            b.caption("Actual before → after (computed by pandas)")
            b.code(f"{r['example_before']!r} → {r['example_after']!r}")
            if r["fix"] == "map_city_variants":
                st.caption("Mapping that will be used:")
                st.dataframe(pd.Series(r["mapping"], name="standard").rename_axis("variant").to_frame())
            pv = cleaning.preview_rule(raw, r)
            if len(pv):
                st.caption("Preview of changes (first rows):")
                st.dataframe(pv, width="stretch")
            else:
                st.caption("No rows would change.")

    if st.button("Apply approved rules"):
        approved_idx = [i for i in range(len(rules)) if st.session_state.get(f"approve_{i}")]
        if not approved_idx:
            st.warning("No rules approved. Tick at least one rule first.")
        else:
            approved = [rules[i] for i in approved_idx]
            for r in approved:  # defence in depth: validate again right before executing
                ok, why = cleaning.validate_rule(r, raw)
                if not ok:
                    st.error(f"Rule blocked at execution time: {why}")
                    st.stop()
            cleaned, log = cleaning.apply_rules(raw, approved)
            rej_log = [{
                "timestamp": pd.Timestamp.now("UTC").isoformat(timespec="seconds"),
                "status": "rejected_by_user", "approved_by_user": False,
                "column": r["column"], "issue": r["issue"], "fix": r["fix"],
                "rows_before": len(raw), "rows_after": len(raw), "cells_changed": 0, "source": r["source"],
            } for i, r in enumerate(rules) if i not in approved_idx]
            st.session_state["cleaned"] = cleaned
            st.session_state["log"] = log + rej_log

# ------------------------------------------------------------------ results
if "cleaned" in st.session_state:
    cleaned, log = st.session_state["cleaned"], st.session_state["log"]
    st.subheader("4 · Result")
    m1, m2, m3 = st.columns(3)
    m1.metric("Rows", f"{len(raw)} → {len(cleaned)}", delta=len(cleaned) - len(raw))
    m2.metric("Quality score", f'{prof["quality_score"]} → {cleaning.quality_score(cleaned)}')
    m3.metric("Cells changed", sum(e["cells_changed"] for e in log))
    st.caption("Before / after (first 20 rows)")
    x, y = st.columns(2)
    x.caption("Before")
    x.dataframe(raw.head(20), width="stretch")
    y.caption("After")
    y.dataframe(cleaned.head(20), width="stretch")
    st.caption("Cleaning log (applied and rejected rules)")
    log_df = pd.DataFrame(log)
    st.dataframe(log_df, width="stretch")
    d1, d2 = st.columns(2)
    d1.download_button("⬇️ Download cleaned CSV", cleaned.to_csv(index=False).encode("utf-8"),
                       "cleaned_contacts.csv", "text/csv")
    d2.download_button("⬇️ Download cleaning log", log_df.to_csv(index=False).encode("utf-8"),
                       "cleaning_log.csv", "text/csv")
