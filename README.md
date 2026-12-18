# my_ai_portfolio
Messy Data Cleaning Assistant: upload a messy contacts CSV, get a pandas quality report and AI-suggested cleaning rules (Groq LLM), approve each fix, and download the cleaned file plus a full change log. AI suggests, you approve, pandas executes. Includes prompt templates, tests and reflection.
# Messy Data Cleaning Assistant 🧹

## Overview
The Messy Data Cleaning Assistant is an intelligent data-quality application that detects problems in a messy contacts CSV file and suggests cleaning steps. The user reviews and approves each step before it runs. It combines pandas profiling with a Groq-hosted Large Language Model (LLM) to suggest fixes, while pandas code executes every approved change.

**Core idea: AI suggests · you approve · pandas executes.**

## Features
- CSV Upload with Column Validation and Clear Error Messages
- Automated Data Quality Report (missing values, duplicates, invalid formats) and 0–100 Quality Score
- AI-Suggested Cleaning Rules in JSON Format
- City Spelling Variant Mapping to a Standard Name
- Plain-Language Explanation of the Quality Report
- Before / After Preview for Every Rule
- Human Approval Required for Every Change
- Row Count Before and After Cleaning
- Download Cleaned CSV and Complete Cleaning Log
- Offline Fallback Suggestions When the AI Is Unavailable

## Technologies Used
- Python
- Streamlit (User Interface)
- Groq API (LLM: `llama-3.3-70b-versatile`)
- Pandas
- python-dotenv
- Pytest
- JSON

## Project Structure
- `app.py` – Streamlit user interface and workflow
- `cleaning.py` – pandas cleaning engine, validation and quality score
- `llm.py` – Groq API layer (rule suggestions, city mapping, report explanation)
- `prompts/` – All prompt templates (rule suggestion, city mapping v1 and v2, report explanation)
- `data/messy_contacts.csv` – Synthetic sample dataset (120 rows)
- `data/generate_messy_contacts.py` – Dataset generator
- `tests/` – Automated tests (21 scenarios, 34 cases)
- `test-log.md` – Pass / fail results and failure observations
- `eval_prompts.py` – Prompt A/B experiment (v1 vs v2)
- `.env.example` – Environment template (no secrets)
- `requirements.txt` – Dependencies

## Working Process
1. The user uploads a messy CSV file (or uses the bundled sample).
2. The app validates the columns and profiles the data with pandas.
3. A data quality report and score are displayed.
4. The AI receives only counts and a few sample values and suggests cleaning rules as JSON.
5. A validator blocks invalid or made-up suggestions.
6. The user reviews the before / after preview and approves the rules.
7. pandas executes only the approved rules.
8. The app shows row counts and the score before and after, and provides the cleaned CSV and a cleaning log.

## Problem Statement
Real-world contact data contains mixed name cases, inconsistent phone and date formats, invalid emails, misspelt city names and duplicate records. Manual cleaning is slow and error-prone, and letting an AI rewrite data directly can silently corrupt it.

## Solution
This application automates the detection and suggestion of fixes while keeping the human in control. The AI only chooses from a whitelist of safe fixes, every change needs user approval, and every fix is executed by pandas code. All changes, including rejected suggestions, are recorded in a cleaning log.

## Responsible AI
- No change is applied without user approval
- AI never edits rows; pandas executes every fix
- Counts and totals are computed by pandas, never by the LLM
- Only column samples are sent to the AI, never the full CSV or record IDs
- API key stored in `.env` or Streamlit Secrets, never in code
- API errors, empty results and invalid AI output are handled with clear messages

## Testing
Automated tests cover validation, phone / date / email / city cleaning, AI error handling, privacy of prompts and the full approval workflow. Edge cases include a column that is entirely empty and two records that differ only in letter case. Results are in `test-log.md`.

## How to Run
```bash
cd 4-ai-mini-project
pip install -r requirements.txt
copy .env.example .env      # add your Groq API key to .env
streamlit run app.py
```

## Future Enhancements
- Support for more file types (Excel, JSON) and more column types
- Undo / rollback for applied rules
- Fuzzy duplicate matching across more fields
- Multi-language and region-aware phone and date handling
- Database connection for large datasets
- User-defined custom cleaning rules

## Outcome
The project demonstrates a safe, practical use of Generative AI for data cleaning. It reduces manual effort while preserving human control, transparency and a complete audit trail. On the sample dataset, the quality score improved from 37.2 to 95.5 and duplicates were reduced from 120 to 115 rows.
