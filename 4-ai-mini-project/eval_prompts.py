"""ONE prompt change, re-tested: city_map_v1 vs city_map_v2 on the sample CSV.

Needs a real GROQ_API_KEY (in .env or the environment):   python eval_prompts.py
Ground truth is known by construction (data/generate_messy_contacts.py builds each city from a
standard name + variants). The script writes the numbers to evals/city_prompt_results.md so the
README / test-log can quote them honestly - whether v2 helped or not.
"""
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

import cleaning
import llm

load_dotenv()
GOLD = {  # variant (lowercase) -> standard.  Must match data/generate_messy_contacts.py
    **{v.lower(): "Chennai" for v in ["Chennai", "Chenai", "Chennnai", "Madras"]},
    **{v.lower(): "Bengaluru" for v in ["Bengaluru", "Bangalore", "Bengalooru", "Banglore"]},
    **{v.lower(): "Mumbai" for v in ["Mumbai", "Bombay", "Mumbay"]},
    **{v.lower(): "Hyderabad" for v in ["Hyderabad", "Hyderbad", "Hydrabad"]},
    **{v.lower(): "Delhi" for v in ["Delhi", "New Delhi", "Dilli"]},
    **{v.lower(): "Pune" for v in ["Pune", "Poona"]},
}


def score(df, mapping):
    """Compare AI mapping + pandas application against gold, per distinct city value."""
    mp = {cleaning._city_key(k): v for k, v in mapping.items()}
    ok = bad = 0
    wrong = []
    for raw in cleaning.unique_cities(df, 10_000):
        key = cleaning._city_key(raw)
        result = mp.get(key, raw).title() if key in mp else raw.title()
        if result == GOLD.get(key):
            ok += 1
        else:
            bad += 1
            wrong.append(f"{raw!r} -> {result!r} (expected {GOLD.get(key)!r})")
    return ok, bad, wrong


def main():
    key = os.getenv("GROQ_API_KEY")
    if not key:
        sys.exit("Set GROQ_API_KEY first (see .env.example).")
    df = cleaning.load_csv(Path(__file__).parent / "data" / "messy_contacts.csv")
    client = llm.get_client(key)
    lines = [f"# City-mapping prompt experiment\n\nModel: `{llm.DEFAULT_MODEL}`  |  distinct city values: "
             f"{len(cleaning.unique_cities(df, 10_000))}\n",
             "| prompt | correct | wrong | accuracy |", "|---|---|---|---|"]
    details = []
    for version in ("v1", "v2"):
        try:
            mapping, dropped = llm.suggest_city_mapping(client, df, version=version)
        except llm.LLMError as e:
            lines.append(f"| {version} | - | - | ERROR: {e} |")
            continue
        ok, bad, wrong = score(df, mapping)
        lines.append(f"| {version} | {ok} | {bad} | {100 * ok / (ok + bad):.1f}% |")
        details.append(f"\n## {version}: wrong cases\n" + ("\n".join(f"- {w}" for w in wrong) or "- none"))
        details.append(f"Dropped by validator: {len(dropped)}")
    out = Path(__file__).parent / "evals"
    out.mkdir(exist_ok=True)
    (out / "city_prompt_results.md").write_text("\n".join(lines + details), encoding="utf-8")
    print("\n".join(lines + details))


if __name__ == "__main__":
    main()
