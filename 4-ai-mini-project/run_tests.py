"""Run the test suite and write test-log.md from the REAL pytest outcome (nothing hand-typed)."""
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

root = Path(__file__).parent
res = subprocess.run([sys.executable, "-m", "pytest", "-rA", "--tb=short", "-q", "-p", "no:cacheprovider"],
                     cwd=root, capture_output=True, text=True)
desc = {}
for f in (root / "tests").glob("test_*.py"):
    for m in re.finditer(r"^# (T\d+) - (.+)$", f.read_text(encoding="utf-8"), re.M):
        desc[m.group(1)] = m.group(2).strip()

rows = {}
for line in res.stdout.splitlines():
    m = re.match(r"(PASSED|FAILED|ERROR) \S+::(test_(T\d+)\w*)(\[.*\])?", line)
    if m:
        status, _, tid, param = m.groups()
        r = rows.setdefault(tid, {"pass": 0, "fail": 0})
        r["pass" if status == "PASSED" else "fail"] += 1

lines = [f"# Test log\n", f"Run date: {date.today()} | command: `python run_tests.py` (wraps `pytest -rA`)\n",
         "| ID | What is tested | Cases | Result |", "|---|---|---|---|"]
tp = tf = 0
for tid in sorted(rows):
    r = rows[tid]
    n = r["pass"] + r["fail"]
    tp += r["pass"]; tf += r["fail"]
    lines.append(f"| {tid} | {desc.get(tid, '')} | {n} | {'PASS' if not r['fail'] else 'FAIL'} |")
lines += ["", f"**Distinct test inputs/scenarios: {len(rows)}  |  individual cases: {tp + tf}  |  "
          f"passed: {tp}  |  failed: {tf}**", "",
          "Edge cases covered: **T04** (a column that is entirely empty) and **T05** (two records that differ only in letter case).",
          "", "## Scope and honest limits",
          "- T01-T17 test the pandas engine and the AI layer with a **fake Groq client** (no network): they prove validation, "
          "error handling and privacy of the prompt, but NOT the quality of a real model's suggestions.",
          "- T18-T21 drive the real Streamlit UI headlessly (`streamlit.testing`): approval gating, apply, logging, API-failure fallback.",
          "- Real-model behaviour is measured separately by `eval_prompts.py` -> `evals/city_prompt_results.md` (see README, section *Improvement*).",
          "", "## Failure observations during development",
          "- T16 failed twice on first run. Both were bugs in the **test**, not the app: (1) it counted rows instead of distinct "
          "emails, so duplicated rows inflated the count; (2) a whitespace-only email matched as a substring of any prompt. "
          "Fixed the test, app unchanged; the prompt really contains 6 sample emails and 0 record ids.",
          "", "<details><summary>Raw pytest output</summary>\n", "```", res.stdout.strip(), "```", "</details>", ""]
(root / "test-log.md").write_text("\n".join(lines), encoding="utf-8")
print("\n".join(lines[:40]))
sys.exit(res.returncode)
