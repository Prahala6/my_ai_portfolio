# Test log

Run date: 2026-12-18 | command: `python run_tests.py` (wraps `pytest -rA`)

| ID | What is tested | Cases | Result |
|---|---|---|---|
| T01 | sample file loads, passes validation, has >= 100 rows | 1 | PASS |
| T02 | wrong file (missing columns) gives a clear error | 1 | PASS |
| T03 | empty file gives a clear error | 1 | PASS |
| T04 | EDGE: column that is entirely empty is profiled, scored, and only droppable when truly empty | 1 | PASS |
| T05 | EDGE: two records differing only in letter case are detected as duplicates and one is dropped | 1 | PASS |
| T06 | different people who merely share a name are NOT merged | 1 | PASS |
| T07 | phone formats normalise; unfixable numbers are left unchanged | 7 | PASS |
| T08 | dates normalise to ISO; garbage dates are left untouched and flagged unparseable | 1 | PASS |
| T09 | invalid emails are detected by regex and blanked only by an explicit rule | 1 | PASS |
| T10 | city mapping: AI mapping + fuzzy baseline merge, chains resolved, case variants fixed | 1 | PASS |
| T11 | hallucinated / invalid AI rules are blocked by the validator | 5 | PASS |
| T12 | end to end on the sample: counts computed by pandas, 120 -> fewer rows, score improves, log complete | 1 | PASS |
| T13 | nothing is applied unless rules are explicitly passed (original frame is never mutated) | 1 | PASS |
| T14 | API error, empty reply and invalid JSON each give a clear LLMError (no crash) | 4 | PASS |
| T15 | mixed AI output: valid rule kept, hallucinated rule rejected with reason, nothing crashes | 1 | PASS |
| T16 | the prompt sent to the AI never contains the whole file (privacy check) | 1 | PASS |
| T17 | invalid AI city mapping entries are dropped (variant not in data / bad standard name) | 1 | PASS |
| T18 | nothing is applied until the user approves; "apply" with nothing ticked only warns | 1 | PASS |
| T19 | approving rules executes them with pandas, logs applied + rejected, shows rows before/after | 1 | PASS |
| T20 | AI path with a fake Groq client: valid rule shown, hallucinated rule blocked and reported | 1 | PASS |
| T21 | Groq failure in the UI: clear error + automatic offline fallback, no crash | 1 | PASS |

**Distinct test inputs/scenarios: 21  |  individual cases: 34  |  passed: 34  |  failed: 0**

Edge cases covered: **T04** (a column that is entirely empty) and **T05** (two records that differ only in letter case).

## Scope and honest limits
- T01-T17 test the pandas engine and the AI layer with a **fake Groq client** (no network): they prove validation, error handling and privacy of the prompt, but NOT the quality of a real model's suggestions.
- T18-T21 drive the real Streamlit UI headlessly (`streamlit.testing`): approval gating, apply, logging, API-failure fallback.
- Real-model behaviour is measured separately by `eval_prompts.py` -> `evals/city_prompt_results.md` (see README, section *Improvement*).

## Failure observations during development
- T16 failed twice on first run. Both were bugs in the **test**, not the app: (1) it counted rows instead of distinct emails, so duplicated rows inflated the count; (2) a whitespace-only email matched as a substring of any prompt. Fixed the test, app unchanged; the prompt really contains 6 sample emails and 0 record ids.

<details><summary>Raw pytest output</summary>

```
..................................                                       [100%]
==================================== PASSES ====================================
_____________________ test_T18_no_change_without_approval ______________________
----------------------------- Captured stderr call -----------------------------
2026-12-18 04:48:50.364 WARNING streamlit.runtime.scriptrunner_utils.script_run_context: Thread 'MainThread': missing ScriptRunContext! This warning can be ignored when running in bare mode.
------------------------------ Captured log call -------------------------------
WARNING  streamlit.runtime.scriptrunner_utils.script_run_context:script_run_context.py:542 Thread 'MainThread': missing ScriptRunContext! This warning can be ignored when running in bare mode.
__________________________ test_T19_approve_and_apply __________________________
----------------------------- Captured stderr call -----------------------------
2026-12-18 04:48:50.914 Thread 'MainThread': missing ScriptRunContext! This warning can be ignored when running in bare mode.
------------------------------ Captured log call -------------------------------
WARNING  streamlit.runtime.scriptrunner_utils.script_run_context:script_run_context.py:542 Thread 'MainThread': missing ScriptRunContext! This warning can be ignored when running in bare mode.
______________________ test_T20_ai_path_with_fake_client _______________________
----------------------------- Captured stderr call -----------------------------
2026-12-18 04:48:51.522 Thread 'MainThread': missing ScriptRunContext! This warning can be ignored when running in bare mode.
------------------------------ Captured log call -------------------------------
WARNING  streamlit.runtime.scriptrunner_utils.script_run_context:script_run_context.py:542 Thread 'MainThread': missing ScriptRunContext! This warning can be ignored when running in bare mode.
________________________ test_T21_api_error_falls_back _________________________
----------------------------- Captured stderr call -----------------------------
2026-12-18 04:48:51.954 Thread 'MainThread': missing ScriptRunContext! This warning can be ignored when running in bare mode.
------------------------------ Captured log call -------------------------------
WARNING  streamlit.runtime.scriptrunner_utils.script_run_context:script_run_context.py:542 Thread 'MainThread': missing ScriptRunContext! This warning can be ignored when running in bare mode.
=========================== short test summary info ============================
PASSED tests/test_app.py::test_T18_no_change_without_approval
PASSED tests/test_app.py::test_T19_approve_and_apply
PASSED tests/test_app.py::test_T20_ai_path_with_fake_client
PASSED tests/test_app.py::test_T21_api_error_falls_back
PASSED tests/test_cleaning.py::test_T01_sample_loads_and_validates
PASSED tests/test_cleaning.py::test_T02_wrong_columns_error
PASSED tests/test_cleaning.py::test_T03_empty_file_error
PASSED tests/test_cleaning.py::test_T04_entirely_empty_column
PASSED tests/test_cleaning.py::test_T05_case_only_duplicates
PASSED tests/test_cleaning.py::test_T06_same_name_different_person_kept
PASSED tests/test_cleaning.py::test_T07_phone_normalisation[9876543210-+91 98765 43210]
PASSED tests/test_cleaning.py::test_T07_phone_normalisation[+91-98765-43210-+91 98765 43210]
PASSED tests/test_cleaning.py::test_T07_phone_normalisation[09876543210-+91 98765 43210]
PASSED tests/test_cleaning.py::test_T07_phone_normalisation[919876543210-+91 98765 43210]
PASSED tests/test_cleaning.py::test_T07_phone_normalisation[(98765) 43210-+91 98765 43210]
PASSED tests/test_cleaning.py::test_T07_phone_normalisation[12345-12345]
PASSED tests/test_cleaning.py::test_T07_phone_normalisation[5876543210-5876543210]
PASSED tests/test_cleaning.py::test_T08_dates
PASSED tests/test_cleaning.py::test_T09_emails
PASSED tests/test_cleaning.py::test_T10_city_mapping
PASSED tests/test_cleaning.py::test_T11_validator_blocks_bad_rules[bad0]
PASSED tests/test_cleaning.py::test_T11_validator_blocks_bad_rules[bad1]
PASSED tests/test_cleaning.py::test_T11_validator_blocks_bad_rules[bad2]
PASSED tests/test_cleaning.py::test_T11_validator_blocks_bad_rules[bad3]
PASSED tests/test_cleaning.py::test_T11_validator_blocks_bad_rules[not a dict]
PASSED tests/test_cleaning.py::test_T12_end_to_end_sample_with_log
PASSED tests/test_cleaning.py::test_T13_original_not_mutated
PASSED tests/test_cleaning.py::test_T14_llm_failures_are_handled[client0-Groq API error]
PASSED tests/test_cleaning.py::test_T14_llm_failures_are_handled[client1-empty response]
PASSED tests/test_cleaning.py::test_T14_llm_failures_are_handled[client2-invalid JSON]
PASSED tests/test_cleaning.py::test_T14_llm_failures_are_handled[client3-unexpected shape]
PASSED tests/test_cleaning.py::test_T15_ai_mixed_output_is_filtered
PASSED tests/test_cleaning.py::test_T16_prompt_contains_only_samples
PASSED tests/test_cleaning.py::test_T17_city_mapping_sanitised
34 passed in 3.19s
```
</details>
