# 3 · Productivity samples (AI-made)

Each sample was produced with AI from the AI-60 project. **Before submitting, tick what you actually verified yourself.**

---
## A. Summary (of the AI-60 brief)
The AI-60 assignment asks for a Streamlit app that helps a user clean a messy contacts CSV. The app profiles the file with pandas, asks a Groq-hosted LLM to suggest cleaning rules as JSON, and shows before/after previews. The key constraint is human approval: nothing changes until the user approves a rule, and every fix is run by pandas code rather than the AI rewriting rows. Outputs are a cleaned CSV, a log of every change, and a quality score. Evaluation focuses on approval, pandas-executed fixes and a complete log.

**Verified:** ☐ each requirement against the PDF brief  ☐ no feature added that the brief does not ask for

## B. Email (submission to trainer)
**Subject:** AI-60 Messy Data Cleaning Assistant: submission and demo availability

Dear Sir/Madam,

I have completed the AI-60 mini-project and my portfolio. The app (Streamlit, Groq, pandas) lets a user upload a messy contacts CSV, review AI-suggested cleaning rules, approve them individually, and download the cleaned file and a full cleaning log.

Repository: _<GitHub link>_
Live app: _<Streamlit link>_
Test log: `4-ai-mini-project/test-log.md` (21 scenarios, including the entirely-empty-column and case-only-duplicate edge cases)

I am available for a live demo at your convenience.

Regards,
Prahala

**Verified:** ☐ both links open in a private window  ☐ test numbers match `test-log.md`  ☐ name/batch correct

## C. Slide outline (5-minute demo)
1. **Problem:** messy contact data costs time; AI "cleaning" can silently corrupt it
2. **Idea:** AI suggests, human approves, pandas executes
3. **Architecture:** upload → profile → AI rules → validator → approval → pandas → log
4. **Live demo:** sample CSV: score 37.2 → 95.5, 120 → 115 rows, download log
5. **Safety:** whitelist, validator, no full-CSV prompts, no hard-coded key
6. **Testing:** 21 scenarios; the 2 edge cases; one failure story
7. **Improvement:** city prompt v1 → v2: _insert your measured result_
8. **Lessons and next steps**

**Verified:** ☐ every number on the slides matches the app/test log  ☐ demo run once end-to-end before presenting
