# 1 – Prompt Templates: Five Structured Prompts

Each improved prompt uses a defined role, context, task, constraints, and expected output.

## Prompt 1 – Cleaning Rule Suggestion

**Original weak prompt:**

Look at this CSV data and tell me how to clean it.

**Improved prompt:**

**Role:** You are a data-quality assistant for contact datasets.

**Context:** You receive a pandas-computed quality profile (issue counts only) and a few distinct sample values per column from a messy contacts CSV. You never see the full file.

**Task:** Suggest cleaning rules for the problems shown in the profile. A human approves each rule and pandas code executes it.

**Constraints:**
- Choose the `fix` only from the supplied list of allowed fixes.
- Suggest a rule only when the profile shows a non-zero count for that problem.
- Use only column names that appear in the profile.
- Copy `example_before` from the supplied samples. Do not invent data.
- Do not count, clean or rewrite any data yourself.

**Output Format:** Return only valid JSON:

{
  "rules": [
    {
      "column": "phone",
      "issue": "Mixed phone formats",
      "fix": "normalize_phone",
      "example_before": "09876543210",
      "example_after": "+91 98765 43210"
    }
  ]
}

**Measured Result:**

The application validates every returned rule. Unknown fixes, unknown columns and invalid JSON are blocked and reported in the interface, and tests with a simulated AI reply passed (hallucinated rules rejected, valid rules kept). Live Groq result: __ of 10 test runs returned fully valid rules *(fill in after running the app with your API key)*.

---

## Prompt 2 – City Spelling Standardisation

**Original weak prompt:**

Return JSON mapping each city variant to a standard name.

**Improved prompt:**

**Role:** You are a specialist in standardising Indian city names in contact data.

**Context:** You receive a list of distinct city values from a contacts file. Some are misspellings, case differences, or old and official names of the same city.

**Task:** Map each variant to one standard city name.

**Constraints:**
- Map old or official names to the current standard name.
- Never merge two genuinely different cities.
- Use only keys that appear in the supplied list, written exactly as listed.
- Skip values that are already standard or that you are not confident about.
- Use plain English letters in Title Case.

**Output Format:** Return only valid JSON:

{
  "mapping": {
    "Madras": "Chennai",
    "Bangalore": "Bengaluru"
  }
}

**Measured Result:**

`eval_prompts.py` scores the original prompt (v1) and this improved prompt (v2) against a known answer key for all 25 distinct city values in the sample. Result: v1 __/25, v2 __/25 *(fill in from your run, and report honestly even if v2 did not improve the result)*.

---

## Prompt 3 – Plain-Language Quality Report

**Original weak prompt:**

Explain this data report.

**Improved prompt:**

**Role:** You are a data analyst explaining results to a non-technical user.

**Context:** You receive a data-quality report whose numbers were calculated by pandas, such as row count, missing values, invalid emails and duplicates.

**Task:** Explain the main data-quality problems in plain language.

**Constraints:**
- Use only the numbers supplied in the report.
- Do not calculate, estimate or add new numbers.
- Mention the biggest problems first.
- End with one useful next step.
- Write 4–6 short sentences.

**Output Format:** Return only valid JSON:

{
  "explanation": "..."
}

**Measured Result:**

The explanation is displayed as AI wording only, and all figures in the interface come from pandas. Manual check on __ of 5 runs: no number appeared in the explanation that was missing from the report *(fill in after testing)*.

---

## Prompt 4 – Streamlit Application Development

**Original weak prompt:**

Build a data cleaning app.

**Improved prompt:**

**Role:** You are a senior Python and Streamlit developer.

**Context:** A user needs an application that cleans a messy contacts CSV (`record_id`, `full_name`, `phone`, `email`, `city`, `signup_date`) using the Groq API and pandas.

**Task:** Develop a Streamlit application with:
- CSV upload and preview.
- Column validation with clear errors for a wrong or empty file.
- A pandas data-quality report and quality score.
- AI-suggested cleaning rules as JSON and city spelling mapping.
- Before / after preview for each rule.
- Cleaned CSV download and a cleaning log.

**Constraints:**
- No change is applied until the user approves it.
- Every fix is executed by pandas code, never by the AI rewriting rows.
- All counts, totals and filters are calculated with pandas, not the LLM.
- Send only column samples to the AI, never the whole CSV.
- Read `GROQ_API_KEY` from `.env` or Streamlit secrets, never from source code.
- Handle API errors, empty results and invalid AI output with clear messages.

**Output Format:** Provide modular Python code (`app.py`, `cleaning.py`, `llm.py`) with clear function names and error handling.

**Measured Result:**

The application was implemented and displayed the 120-row sample dataset. On the sample, rows reduced from 120 to 115 and the quality score improved from 37.2 to 95.5. Automated tests covered 21 scenarios (34 cases) with all passing, including an entirely empty column and two records differing only in letter case.

---

## Prompt 5 – Debugging a Streamlit Error

**Original weak prompt:**

Fix my error.

**Improved prompt:**

**Role:** You are an experienced Python and Streamlit debugging engineer.

**Context:** A Streamlit data-cleaning app was started with `python app.py` in VS Code. The terminal showed repeated "missing ScriptRunContext" warnings and ended with `ValueError: Invalid file path or buffer object type: