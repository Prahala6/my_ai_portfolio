"""Deterministic cleaning engine (pandas only).

CRITICAL AI RULE: the LLM may *suggest* rules, but every fix is executed here by
pandas/Python code, and only after the user approves it. The LLM never rewrites rows
and never computes counts.
"""
from __future__ import annotations

import difflib
import re
from datetime import datetime, timezone

import pandas as pd

REQUIRED_COLUMNS = ["record_id", "full_name", "phone", "email", "city", "signup_date"]
CHECKED_COLUMNS = ["full_name", "phone", "email", "city", "signup_date"]

MISSING_TOKENS = {"", "n/a", "na", "null", "none", "nan", "-", "--"}
EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}$")
PHONE_STD_RE = re.compile(r"^\+91 [6-9]\d{4} \d{5}$")
DATE_STD_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
# Day-first is assumed for ambiguous numeric dates such as 03/04/2024 (Indian convention).
DATE_FORMATS = [
    "%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%Y/%m/%d",
    "%d %b %Y", "%d %B %Y", "%b %d, %Y", "%B %d, %Y", "%d-%b-%Y", "%d/%m/%y",
]

# Whitelist of fixes the AI may choose from. Anything else is rejected by the validator.
FIXES = {
    "trim_collapse_spaces": "Trim ends and collapse repeated spaces",
    "title_case": "Convert to Title Case",
    "normalize_phone": "Normalise Indian phone numbers to '+91 XXXXX XXXXX'",
    "lowercase_email": "Trim and lowercase emails",
    "blank_invalid_email": "Blank out emails that are not valid addresses",
    "standardize_date_iso": "Convert recognised date formats to YYYY-MM-DD",
    "map_city_variants": "Map city spelling variants to a standard name (needs a mapping)",
    "drop_duplicates": "Drop duplicate records (case/format-insensitive), keep first",
    "drop_empty_column": "Drop a column that is entirely empty",
}
# Which columns each fix may touch ("*" = any / whole table).
FIX_COLUMNS = {
    "trim_collapse_spaces": {"full_name", "phone", "email", "city", "signup_date"},
    "title_case": {"full_name", "city"},
    "normalize_phone": {"phone"},
    "lowercase_email": {"email"},
    "blank_invalid_email": {"email"},
    "standardize_date_iso": {"signup_date"},
    "map_city_variants": {"city"},
    "drop_duplicates": {"ALL"},
    "drop_empty_column": {"*"},
}
# Safe execution order (whitespace first, dedupe after fields are normalised).
FIX_ORDER = list(FIXES)


# ---------------------------------------------------------------- loading / validation
def load_csv(file_or_path) -> pd.DataFrame:
    """Read everything as text so nothing is silently coerced."""
    return pd.read_csv(file_or_path, dtype=str, keep_default_na=False)


def validate_df(df: pd.DataFrame) -> str | None:
    """Return a clear error message, or None if the file is usable."""
    if df is None or df.shape[1] == 0 or len(df) == 0:
        return "The file is empty (no rows or no columns). Please upload a CSV with data."
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        return (f"Wrong file: missing required column(s): {', '.join(missing)}. "
                f"Expected columns: {', '.join(REQUIRED_COLUMNS)}.")
    return None


# ---------------------------------------------------------------- helpers
def missing_mask(s: pd.Series) -> pd.Series:
    return s.isna() | s.astype(str).str.strip().str.lower().isin(MISSING_TOKENS)


def _collapse(v):
    return re.sub(r"\s+", " ", v).strip() if isinstance(v, str) else v


def normalize_phone(v):
    if not isinstance(v, str):
        return v
    d = re.sub(r"\D", "", v)
    if len(d) == 12 and d.startswith("91"):
        d = d[2:]
    elif len(d) == 11 and d.startswith("0"):
        d = d[1:]
    if len(d) == 10 and d[0] in "6789":
        return f"+91 {d[:5]} {d[5:]}"
    return v  # unfixable: left untouched, reported as such


def parse_date(v):
    """Return a datetime or None."""
    if not isinstance(v, str):
        return None
    s = _collapse(v)
    for f in DATE_FORMATS:
        try:
            return datetime.strptime(s, f)
        except ValueError:
            continue
    return None


def normalize_date(v):
    d = parse_date(v)
    return d.strftime("%Y-%m-%d") if d else v


def _city_key(v: str) -> str:
    return re.sub(r"[^a-z ]", "", _collapse(v).lower())


def fuzzy_city_map(cities: pd.Series, threshold: float = 0.8) -> dict[str, str]:
    """Deterministic fallback: cluster near-identical spellings, most frequent spelling wins.

    Returns {lowercase_variant_key: Standard Name}. Cannot know aliases (Madras -> Chennai);
    that is what the AI suggestion adds.
    """
    keys = cities[~missing_mask(cities)].map(_city_key)
    standards: list[str] = []
    mapping: dict[str, str] = {}
    for k in keys.value_counts().index:  # most frequent first
        match = next((st for st in standards
                      if difflib.SequenceMatcher(None, k, st).ratio() >= threshold), None)
        if match is None:
            standards.append(k)
            match = k
        mapping[k] = match.title()
    return mapping


def _city_variants_mask(cities: pd.Series) -> pd.Series:
    miss = missing_mask(cities)
    m = fuzzy_city_map(cities)
    return (~miss) & cities.map(lambda v: isinstance(v, str) and v != m.get(_city_key(v), v))


def duplicate_key(df: pd.DataFrame) -> pd.Series:
    """Format-insensitive identity: name (case/space-insensitive) + phone digits + email lowercase."""
    name = df["full_name"].fillna("").map(lambda v: _collapse(v).lower())
    phone = df["phone"].fillna("").map(lambda v: re.sub(r"\D", "", v)[-10:])
    email = df["email"].fillna("").map(lambda v: v.strip().lower())
    return name + "|" + phone + "|" + email


# ---------------------------------------------------------------- profiling
def issue_masks(df: pd.DataFrame) -> dict[str, pd.Series]:
    """Boolean masks (True = problem) per check. All computed with pandas/Python."""
    masks: dict[str, pd.Series] = {}
    false = pd.Series(False, index=df.index)
    for col in CHECKED_COLUMNS:
        masks[f"missing:{col}"] = missing_mask(df[col]) if col in df else false
    ok = lambda c: ~missing_mask(df[c]) if c in df else false  # noqa: E731
    if "full_name" in df:
        masks["name_untidy"] = ok("full_name") & (df["full_name"] != df["full_name"].map(lambda v: _collapse(v).title()))
    if "phone" in df:
        masks["phone_nonstandard"] = ok("phone") & ~df["phone"].map(lambda v: bool(PHONE_STD_RE.match(v)))
        masks["phone_unfixable"] = masks["phone_nonstandard"] & (df["phone"].map(normalize_phone) == df["phone"])
    if "email" in df:
        valid = df["email"].map(lambda v: bool(EMAIL_RE.match(v.strip())))
        masks["email_invalid"] = ok("email") & ~valid
        masks["email_untidy"] = ok("email") & valid & (df["email"] != df["email"].str.strip().str.lower())
    if "signup_date" in df:
        masks["date_nonstandard"] = ok("signup_date") & ~df["signup_date"].map(lambda v: bool(DATE_STD_RE.match(v)))
        masks["date_unparseable"] = ok("signup_date") & df["signup_date"].map(parse_date).isna()
    if "city" in df:
        masks["city_variant"] = _city_variants_mask(df["city"])
    masks["duplicate_row"] = duplicate_key(df).duplicated(keep="first")
    return masks


def profile(df: pd.DataFrame) -> dict:
    masks = issue_masks(df)
    cols = {}
    for c in df.columns:
        miss = missing_mask(df[c])
        cols[c] = {
            "missing": int(miss.sum()),
            "missing_pct": round(100 * float(miss.mean()), 1),
            "entirely_empty": bool(miss.all()),
            "unique": int(df[c].nunique()),
        }
    return {
        "rows": int(len(df)),
        "columns": list(df.columns),
        "column_profile": cols,
        "exact_duplicate_rows": int(df.duplicated().sum()),
        "duplicate_records_insensitive": int(masks["duplicate_row"].sum()),
        "issues": {k: int(v.sum()) for k, v in masks.items() if not k.startswith("missing:")},
        "quality_score": quality_score(df),
    }


def quality_score(df: pd.DataFrame) -> float:
    """Share of checked cells that are clean (0-100). Duplicate rows count as fully bad."""
    cols = [c for c in CHECKED_COLUMNS if c in df.columns]
    if not len(df) or not cols:
        return 0.0
    m = issue_masks(df)
    bad = pd.DataFrame(False, index=df.index, columns=cols)
    cell_checks = {
        "full_name": ["missing:full_name", "name_untidy"],
        "phone": ["missing:phone", "phone_nonstandard"],
        "email": ["missing:email", "email_invalid", "email_untidy"],
        "city": ["missing:city", "city_variant"],
        "signup_date": ["missing:signup_date", "date_nonstandard"],
    }
    for col in cols:
        for key in cell_checks[col]:
            if key in m:
                bad[col] |= m[key]
    bad.loc[m["duplicate_row"], :] = True
    return round(100 * (1 - bad.values.sum() / bad.size), 1)


def column_samples(df: pd.DataFrame, n: int = 6, max_len: int = 40) -> dict[str, list[str]]:
    """Small, de-duplicated samples per column. Never the whole CSV (Responsible AI)."""
    out = {}
    for c in df.columns:
        if c == "record_id":
            continue
        vals = df.loc[~missing_mask(df[c]), c].astype(str).drop_duplicates().head(n)
        out[c] = [v[:max_len] for v in vals]
    return out


def unique_cities(df: pd.DataFrame, limit: int = 60) -> list[str]:
    s = df.loc[~missing_mask(df["city"]), "city"].map(_collapse)
    return sorted(s.unique())[:limit]


# ---------------------------------------------------------------- rules
def validate_rule(rule: dict, df: pd.DataFrame, need_mapping: bool = True) -> tuple[bool, str]:
    """Guard against invalid / hallucinated AI output before anything is shown as approvable."""
    if not isinstance(rule, dict):
        return False, "Rule is not an object."
    for k in ("column", "issue", "fix"):
        if not isinstance(rule.get(k), str) or not rule[k].strip():
            return False, f"Missing or empty field '{k}'."
    fix, col = rule["fix"], rule["column"]
    if fix not in FIXES:
        return False, f"Unknown fix '{fix}' (not in the allowed list)."
    allowed = FIX_COLUMNS[fix]
    if fix == "drop_duplicates":
        rule["column"] = "ALL"
        return True, "ok"
    if col not in df.columns:
        return False, f"Column '{col}' does not exist in the file."
    if "*" not in allowed and col not in allowed:
        return False, f"Fix '{fix}' cannot be applied to column '{col}'."
    if fix == "drop_empty_column" and not missing_mask(df[col]).all():
        return False, f"Column '{col}' is not entirely empty; refusing to drop it."
    if fix == "map_city_variants" and need_mapping:
        mp = rule.get("mapping")
        if not isinstance(mp, dict) or not mp:
            return False, "City mapping is missing or empty."
    return True, "ok"


def clean_city_mapping(mapping: dict, df: pd.DataFrame) -> tuple[dict, list[str]]:
    """Keep only plausible entries: variant must exist in data, standard must look like a city name."""
    present = {_city_key(v): v for v in unique_cities(df, limit=10_000)}
    kept, dropped = {}, []
    for variant, std in (mapping or {}).items():
        if (not isinstance(variant, str) or not isinstance(std, str)
                or not re.fullmatch(r"[A-Za-z][A-Za-z .'-]{1,39}", std.strip())):
            dropped.append(f"{variant!r} -> {std!r} (bad format)")
        elif _city_key(variant) not in present:
            dropped.append(f"{variant!r} -> {std!r} (variant not in data)")
        else:
            kept[_city_key(variant)] = std.strip()
    return kept, dropped


def merge_city_maps(ai_map: dict, fuzzy_map: dict) -> dict:
    """AI mapping wins over the fuzzy baseline; chains (a->b, b->c) are resolved so results are consistent."""
    merged = {**{k: v for k, v in fuzzy_map.items()}, **{_city_key(k): v for k, v in ai_map.items()}}
    for k in list(merged):
        seen, v = {k}, merged[k]
        while _city_key(v) in merged and _city_key(v) not in seen and merged[_city_key(v)] != v:
            seen.add(_city_key(v))
            v = merged[_city_key(v)]
        merged[k] = v
    return merged  # identity-by-key entries are kept: they still fix letter case (CHENNAI -> Chennai)


def _transform(df: pd.DataFrame, rule: dict) -> pd.DataFrame:
    out = df.copy()
    fix, col = rule["fix"], rule["column"]
    if fix == "trim_collapse_spaces":
        out[col] = out[col].map(_collapse)
    elif fix == "title_case":
        out[col] = out[col].map(lambda v: _collapse(v).title() if isinstance(v, str) else v)
    elif fix == "normalize_phone":
        out[col] = out[col].map(normalize_phone)
    elif fix == "lowercase_email":
        out[col] = out[col].map(lambda v: v.strip().lower() if isinstance(v, str) else v)
    elif fix == "blank_invalid_email":
        bad = ~missing_mask(out[col]) & ~out[col].map(lambda v: bool(EMAIL_RE.match(v.strip())))
        out.loc[bad, col] = ""
    elif fix == "standardize_date_iso":
        out[col] = out[col].map(normalize_date)
    elif fix == "map_city_variants":
        mp = {_city_key(k): v for k, v in rule["mapping"].items()}
        out[col] = out[col].map(lambda v: mp.get(_city_key(v), v) if isinstance(v, str) else v)
    elif fix == "drop_duplicates":
        out = out.loc[~duplicate_key(out).duplicated(keep="first")]
    elif fix == "drop_empty_column":
        out = out.drop(columns=[col])
    return out


def _changed_cells(before: pd.DataFrame, after: pd.DataFrame) -> int:
    if len(before) != len(after):
        return 0
    common = [c for c in before.columns if c in after.columns]
    return int((before[common].fillna("").values != after[common].fillna("").values).sum())


def preview_rule(df: pd.DataFrame, rule: dict, n: int = 5) -> pd.DataFrame:
    """Before/after of the first n rows that would change. Does NOT modify df."""
    after = _transform(df, rule)
    col = rule["column"]
    if rule["fix"] == "drop_duplicates":
        dropped = df.loc[~df.index.isin(after.index)]
        return dropped.head(n).assign(note="would be dropped")
    if rule["fix"] == "drop_empty_column":
        return pd.DataFrame({"note": [f"column '{col}' would be removed"]})
    changed = df[col].fillna("") != after[col].fillna("")
    return pd.DataFrame({"before": df.loc[changed, col], "after": after.loc[changed, col]}).head(n)


def apply_rule(df: pd.DataFrame, rule: dict) -> tuple[pd.DataFrame, dict]:
    """Execute one APPROVED rule with pandas and return (new_df, log_entry)."""
    after = _transform(df, rule)
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "status": "applied",
        "approved_by_user": True,
        "column": rule["column"],
        "issue": rule["issue"],
        "fix": rule["fix"],
        "rows_before": int(len(df)),
        "rows_after": int(len(after)),
        "cells_changed": _changed_cells(df, after),
        "source": rule.get("source", "ai"),
    }
    return after, entry


def apply_rules(df: pd.DataFrame, rules: list[dict]) -> tuple[pd.DataFrame, list[dict]]:
    """Apply approved rules in safe order."""
    ordered = sorted(rules, key=lambda r: FIX_ORDER.index(r["fix"]))
    log = []
    for r in ordered:
        df, entry = apply_rule(df, r)
        log.append(entry)
    return df, log


# ---------------------------------------------------------------- deterministic fallback suggestions
def fallback_rules(df: pd.DataFrame) -> list[dict]:
    """Rule suggestions from the profile alone (used when the AI is unavailable or returns junk)."""
    p = profile(df)
    iss = p["issues"]
    rules = []
    def add(col, issue, fix, **kw):
        rules.append({"column": col, "issue": issue, "fix": fix, "source": "fallback", **kw})
    for c, cp in p["column_profile"].items():
        if cp["entirely_empty"]:
            add(c, "Column is entirely empty", "drop_empty_column")
    if iss.get("name_untidy"):
        add("full_name", "Mixed case / extra spaces", "title_case")
    if iss.get("phone_nonstandard"):
        add("phone", "Mixed phone formats", "normalize_phone")
    if iss.get("email_untidy"):
        add("email", "Upper-case or padded emails", "lowercase_email")
    if iss.get("email_invalid"):
        add("email", "Invalid email addresses", "blank_invalid_email")
    if iss.get("date_nonstandard"):
        add("signup_date", "Mixed date formats", "standardize_date_iso")
    if iss.get("city_variant"):
        mp = fuzzy_city_map(df["city"])
        add("city", "City spelling variants", "map_city_variants", mapping=mp)
    if iss.get("duplicate_row"):
        add("ALL", "Duplicate records", "drop_duplicates")
    return rules


def rule_example(df: pd.DataFrame, rule: dict) -> tuple[str, str]:
    """Real before/after example computed by pandas (replaces any AI-claimed example)."""
    pv = preview_rule(df, rule, n=1)
    if {"before", "after"} <= set(pv.columns) and len(pv):
        return str(pv["before"].iloc[0]), str(pv["after"].iloc[0])
    return "", ""
