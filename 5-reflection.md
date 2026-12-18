# 5 – Reflection

## What AI did well
- AI helped me draft the pandas cleaning engine quickly: phone, date, email and city rules, duplicate detection and the quality score.
- It suggested the safest design for this project: the AI only chooses a fix from a whitelist, I approve each rule, and pandas executes it. This made the output easy to validate.
- It helped me generate test cases, including the two required edge cases (an entirely empty column and two records that differ only in letter case).
- It explained the data-quality report in plain language while all numbers stayed computed by pandas.

## Where AI failed
- The AI-drafted `merge_city_maps()` had a bug: it dropped mapping entries where the lower-case key equalled the standard name, so values like `CHENNAI` were never corrected to `Chennai`. I found it by reading the code and reproducing it, fixed it, and test T10 now guards against it.
- Some of my own tests failed at first (T16). The cause was the test, not the app: it counted rows instead of distinct emails and treated a blank value as a match. AI-written tests also need checking.
- [Add your own: anything Groq returned that was wrong, invalid JSON, a blocked suggestion, or a model name error.]

## What I learned
- AI should suggest and humans should approve. Code, not the AI, should make the changes.
- Never trust AI output directly. Validate fixes, columns and mappings before showing or using them.
- Send the AI only what it needs (counts and column samples), never the whole file, to protect privacy.
- Tests show what works but have limits. My tests used a fake Groq client, so they prove safety and error handling, not the quality of a real model's answers.
- A Streamlit app must be started with `streamlit run app.py`, not by running the file like a normal script. API keys belong in `.env` or Streamlit Secrets, never in code or shared text.
- Report results honestly, including when a prompt change does not help.

## What I will do differently
- Write and run tests before trusting AI-generated code.
- Measure each prompt change on more inputs before claiming it improved results.
- Keep secrets out of files that go to GitHub from the start.
- Document every AI suggestion I reject and why.