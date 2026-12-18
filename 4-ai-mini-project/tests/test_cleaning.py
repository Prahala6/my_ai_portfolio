"""Test inputs T01-T12. Run: pytest -v   (results are copied into test-log.md by run_tests.py)."""
import io
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cleaning as c  # noqa: E402
import llm  # noqa: E402

SAMPLE = Path(__file__).resolve().parents[1] / "data" / "messy_contacts.csv"


def mk(rows, cols=c.REQUIRED_COLUMNS):
    return pd.DataFrame(rows, columns=cols).astype(str)


def row(i="R1", name="Asha Rao", phone="+91 98765 43210", email="asha@example.org",
        city="Chennai", date="2024-01-05"):
    return [i, name, phone, email, city, date]


# T01 - sample file loads, passes validation, has >= 100 rows
def test_T01_sample_loads_and_validates():
    df = c.load_csv(SAMPLE)
    assert len(df) >= 100
    assert c.validate_df(df) is None


# T02 - wrong file (missing columns) gives a clear error
def test_T02_wrong_columns_error():
    df = pd.DataFrame({"a": ["1"], "b": ["2"]})
    msg = c.validate_df(df)
    assert msg and "missing required column" in msg


# T03 - empty file gives a clear error
def test_T03_empty_file_error():
    with pytest.raises(pd.errors.EmptyDataError):
        c.load_csv(io.StringIO(""))
    assert "empty" in c.validate_df(pd.DataFrame(columns=c.REQUIRED_COLUMNS)).lower()


# T04 - EDGE: column that is entirely empty is profiled, scored, and only droppable when truly empty
def test_T04_entirely_empty_column():
    df = mk([row("R1", phone=""), row("R2", name="Ben Iyer", phone=" "), row("R3", name="Cara Das", phone="N/A")])
    p = c.profile(df)
    assert p["column_profile"]["phone"]["entirely_empty"] is True
    assert p["column_profile"]["phone"]["missing"] == 3
    ok, _ = c.validate_rule({"column": "phone", "issue": "empty", "fix": "drop_empty_column"}, df)
    assert ok
    out, log = c.apply_rule(df, {"column": "phone", "issue": "empty", "fix": "drop_empty_column"})
    assert "phone" not in out.columns and log["rows_before"] == log["rows_after"] == 3
    # a non-empty column must NOT be droppable
    ok, why = c.validate_rule({"column": "email", "issue": "x", "fix": "drop_empty_column"}, df)
    assert not ok and "not entirely empty" in why


# T05 - EDGE: two records differing only in letter case are detected as duplicates and one is dropped
def test_T05_case_only_duplicates():
    df = mk([row("R1", name="Asha Rao", email="asha@example.org"),
             row("R2", name="ASHA RAO", email="ASHA@EXAMPLE.ORG")])
    assert df.duplicated().sum() == 0  # exact-duplicate check alone would miss it
    assert c.profile(df)["duplicate_records_insensitive"] == 1
    out, log = c.apply_rule(df, {"column": "ALL", "issue": "dup", "fix": "drop_duplicates"})
    assert len(out) == 1 and log["rows_before"] == 2 and log["rows_after"] == 1
    assert out.iloc[0]["record_id"] == "R1"  # first kept


# T06 - different people who merely share a name are NOT merged
def test_T06_same_name_different_person_kept():
    df = mk([row("R1", phone="+91 98765 43210", email="a@x.com"),
             row("R2", phone="+91 91234 56789", email="b@x.com")])
    assert c.profile(df)["duplicate_records_insensitive"] == 0


# T07 - phone formats normalise; unfixable numbers are left unchanged
@pytest.mark.parametrize("raw,expected", [
    ("9876543210", "+91 98765 43210"), ("+91-98765-43210", "+91 98765 43210"),
    ("09876543210", "+91 98765 43210"), ("919876543210", "+91 98765 43210"),
    ("(98765) 43210", "+91 98765 43210"), ("12345", "12345"), ("5876543210", "5876543210"),
])
def test_T07_phone_normalisation(raw, expected):
    assert c.normalize_phone(raw) == expected


# T08 - dates normalise to ISO; garbage dates are left untouched and flagged unparseable
def test_T08_dates():
    assert c.normalize_date("05/01/2024") == "2024-01-05"      # day-first
    assert c.normalize_date("5 Jan 2024") == "2024-01-05"
    assert c.normalize_date("Jan 5, 2024") == "2024-01-05"
    assert c.normalize_date("not a date") == "not a date"
    df = mk([row(date="31/02/2024"), row("R2", name="B B", date="2024-01-05")])
    assert c.profile(df)["issues"]["date_unparseable"] == 1


# T09 - invalid emails are detected by regex and blanked only by an explicit rule
def test_T09_emails():
    df = mk([row(email="no-at-sign.com"), row("R2", name="B B", email="x@gmail"),
             row("R3", name="C C", email="OK@Example.ORG")])
    iss = c.profile(df)["issues"]
    assert iss["email_invalid"] == 2 and iss["email_untidy"] == 1
    out, _ = c.apply_rule(df, {"column": "email", "issue": "bad", "fix": "blank_invalid_email"})
    assert list(out["email"]) == ["", "", "OK@Example.ORG"]


# T10 - city mapping: AI mapping + fuzzy baseline merge, chains resolved, case variants fixed
def test_T10_city_mapping():
    df = mk([row(city="Chennai"), row("R2", name="B B", city="CHENNAI"), row("R3", name="C C", city="Madras"),
             row("R4", name="D D", city="Chenai"), row("R5", name="E E", city="Bangalore"),
             row("R6", name="F F", city="Banglore"), row("R7", name="G G", city="Bengaluru")])
    fuzzy = c.fuzzy_city_map(df["city"])
    merged = c.merge_city_maps({"Madras": "Chennai", "Bangalore": "Bengaluru"}, fuzzy)
    rule = {"column": "city", "issue": "variants", "fix": "map_city_variants", "mapping": merged}
    out, log = c.apply_rule(df, rule)
    assert set(out["city"]) == {"Chennai", "Bengaluru"}, set(out["city"])
    assert log["cells_changed"] > 0 and log["rows_before"] == log["rows_after"]


# T11 - hallucinated / invalid AI rules are blocked by the validator
@pytest.mark.parametrize("bad", [
    {"column": "phone", "issue": "x", "fix": "delete_everything"},                  # unknown fix
    {"column": "nope", "issue": "x", "fix": "title_case"},                          # unknown column
    {"column": "phone", "issue": "x", "fix": "title_case"},                         # wrong column for fix
    {"column": "city", "issue": "x", "fix": ""},                                    # empty field
    "not a dict",
])
def test_T11_validator_blocks_bad_rules(bad):
    df = mk([row()])
    ok, _ = c.validate_rule(bad, df)
    assert not ok


# T12 - end to end on the sample: counts computed by pandas, 120 -> fewer rows, score improves, log complete
def test_T12_end_to_end_sample_with_log():
    df = c.load_csv(SAMPLE)
    before = c.profile(df)
    rules = c.fallback_rules(df)
    out, log = c.apply_rules(df, rules)
    assert len(out) == len(df) - before["duplicate_records_insensitive"]
    assert c.quality_score(out) > before["quality_score"]
    assert len(log) == len(rules) and all(e["approved_by_user"] for e in log)
    assert all({"rows_before", "rows_after", "cells_changed", "fix", "column"} <= set(e) for e in log)
    after = c.profile(out)["issues"]
    for k in ("name_untidy", "phone_nonstandard", "email_untidy", "email_invalid",
              "date_nonstandard", "city_variant", "duplicate_row"):
        assert after[k] == 0, k


# T13 - nothing is applied unless rules are explicitly passed (original frame is never mutated)
def test_T13_original_not_mutated():
    df = c.load_csv(SAMPLE)
    snap = df.copy()
    c.apply_rules(df, c.fallback_rules(df))
    c.preview_rule(df, c.fallback_rules(df)[0])
    pd.testing.assert_frame_equal(df, snap)


# ----- LLM layer with a fake Groq client (no network): invalid AI output handling -----
def fake_client(content=None, exc=None):
    def create(**kw):
        if exc:
            raise exc
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))])
    return SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))


# T14 - API error, empty reply and invalid JSON each give a clear LLMError (no crash)
@pytest.mark.parametrize("client,needle", [
    (fake_client(exc=RuntimeError("rate limited")), "Groq API error"),
    (fake_client(content=""), "empty response"),
    (fake_client(content="this is not json"), "invalid JSON"),
    (fake_client(content="[1,2]"), "unexpected shape"),
])
def test_T14_llm_failures_are_handled(client, needle):
    df = c.load_csv(SAMPLE)
    with pytest.raises(llm.LLMError) as e:
        llm.suggest_rules(client, df)
    assert needle in str(e.value)


# T15 - mixed AI output: valid rule kept, hallucinated rule rejected with reason, nothing crashes
def test_T15_ai_mixed_output_is_filtered():
    df = c.load_csv(SAMPLE)
    payload = {"rules": [
        {"column": "phone", "issue": "mixed formats", "fix": "normalize_phone",
         "example_before": "9876543210", "example_after": "+91 98765 43210"},
        {"column": "phone", "issue": "bad", "fix": "rewrite_all_rows_with_ai"},
        {"column": "ghost", "issue": "bad", "fix": "title_case"},
    ]}
    rules, rejected = llm.suggest_rules(fake_client(content=json.dumps(payload)), df)
    assert [r["fix"] for r in rules] == ["normalize_phone"] and len(rejected) == 2


# T16 - the prompt sent to the AI never contains the whole file (privacy check)
def test_T16_prompt_contains_only_samples():
    df = c.load_csv(SAMPLE)
    seen = {}
    def create(**kw):
        seen["prompt"] = kw["messages"][-1]["content"]
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(
            content=json.dumps({"rules": [{"column": "ALL", "issue": "dups", "fix": "drop_duplicates"}]})))])
    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    llm.suggest_rules(client, df)
    p = seen["prompt"]
    assert len(p) < 6000
    ids_in_prompt = sum(1 for rid in df["record_id"] if rid in p)
    assert ids_in_prompt == 0   # record ids never leave the machine
    emails_in_prompt = sum(1 for e in set(df["email"]) if e.strip() and e in p)
    assert emails_in_prompt <= 6  # only a handful of sample values, not the column


# T17 - invalid AI city mapping entries are dropped (variant not in data / bad standard name)
def test_T17_city_mapping_sanitised():
    df = mk([row(city="Madras"), row("R2", name="B B", city="Chennai")])
    kept, dropped = c.clean_city_mapping(
        {"Madras": "Chennai", "Atlantis": "Chennai", "Chennai": "<script>"}, df)
    assert kept == {"madras": "Chennai"} and len(dropped) == 2
