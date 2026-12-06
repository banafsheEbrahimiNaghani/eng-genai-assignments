"""Compare the model outputs with the gold labels and build the results table.

Step 1: run this script. It prints, for every pair and strategy, the gold answer
        next to the model answer, checks the conflict type automatically, and
        creates evaluation/manual_scores.csv for you to fill in.
Step 2: open evaluation/manual_scores.csv and fill in, for every row:
          claim_correct      yes / partial / no
          explanation_score  1 (wrong) to 5 (as good as your gold explanation)
          comment            optional short note (useful for the report)
Step 3: run this script again. It writes evaluation/results_table.md, the table
        for your report.

Usage:
    python src/evaluate.py
"""

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GOLD = ROOT / "gold"
OUTPUTS = ROOT / "outputs"
EVAL = ROOT / "evaluation"

PAIRS = ["pair1", "pair2", "pair3"]
STRATEGIES = ["zero_shot", "few_shot"]
MANUAL = EVAL / "manual_scores.csv"
FIELDS = ["pair", "strategy", "gold_type", "model_type", "type_correct",
          "claim_correct", "explanation_score", "comment"]


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def collect_rows() -> list[dict]:
    rows = []
    for pair in PAIRS:
        gold = load(GOLD / f"{pair}.json")
        for strategy in STRATEGIES:
            out_path = OUTPUTS / strategy / f"{pair}.json"
            if not out_path.exists():
                raise SystemExit(f"Missing {out_path}. Run src/run_prompts.py first.")
            model = load(out_path)
            model_type = str(model.get("conflict_type", "")).strip().lower()

            print("=" * 78)
            print(f"{pair} | {strategy}")
            print(f"  GOLD  claim: {gold['conflicting_claim']}")
            print(f"  MODEL claim: {model.get('conflicting_claim', model.get('raw_response'))}")
            print(f"  GOLD  type : {gold['conflict_type']}")
            print(f"  MODEL type : {model_type}")
            print(f"  MODEL explanation: {model.get('explanation', '')}")

            rows.append({
                "pair": pair,
                "strategy": strategy,
                "gold_type": gold["conflict_type"],
                "model_type": model_type,
                "type_correct": "yes" if model_type == gold["conflict_type"] else "no",
            })
    return rows


def main() -> None:
    EVAL.mkdir(exist_ok=True)
    rows = collect_rows()

    # Keep scores you already entered; only the automatic columns are refreshed.
    previous = {}
    if MANUAL.exists():
        with MANUAL.open(newline="", encoding="utf-8") as f:
            previous = {(r["pair"], r["strategy"]): r for r in csv.DictReader(f)}
    for row in rows:
        old = previous.get((row["pair"], row["strategy"]), {})
        for key in ("claim_correct", "explanation_score", "comment"):
            row[key] = old.get(key, "")

    with MANUAL.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)

    if any(not r["claim_correct"] or not r["explanation_score"] for r in rows):
        print("\nNext: fill in claim_correct and explanation_score in", MANUAL.relative_to(ROOT),
              "then run this script again.")
        return

    lines = [
        "| Pair | Strategy | Gold type | Model type | Type correct | Claim correct | Explanation (1-5) |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append(f"| {r['pair']} | {r['strategy']} | {r['gold_type']} | {r['model_type']} | "
                     f"{r['type_correct']} | {r['claim_correct']} | {r['explanation_score']} |")
    for strategy in STRATEGIES:
        sub = [r for r in rows if r["strategy"] == strategy]
        types = sum(r["type_correct"] == "yes" for r in sub)
        claims = sum(r["claim_correct"] == "yes" for r in sub)
        mean = sum(float(r["explanation_score"]) for r in sub) / len(sub)
        lines.append(f"| **all** | **{strategy}** | | | **{types}/{len(sub)}** | "
                     f"**{claims}/{len(sub)}** | **{mean:.1f}** |")

    table = "\n".join(lines) + "\n"
    (EVAL / "results_table.md").write_text(table, encoding="utf-8")
    print("\n" + table)
    print("Saved evaluation/results_table.md")


if __name__ == "__main__":
    main()
