"""Ask an LLM to identify the conflict in each paper pair, with each prompting strategy.

For every pair (pair1, pair2, pair3) and every strategy (zero_shot, few_shot), this
script fills the prompt template with the two paper texts from data/, sends it to
the LLM and saves the JSON answer to outputs/<strategy>/<pair>.json.

Usage:
    python src/run_prompts.py              # run everything
    python src/run_prompts.py --dry-run    # only print the prompts, no API calls
    python src/run_prompts.py --list-models

Settings are read from a .env file in the project folder (see .env.example).
"""

import argparse
import json
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
PROMPTS = ROOT / "prompts"
OUTPUTS = ROOT / "outputs"

PAIRS = ["pair1", "pair2", "pair3"]
STRATEGIES = ["zero_shot", "few_shot"]
REQUIRED_KEYS = {"conflicting_claim", "conflict_type", "explanation"}


def load_env(path: Path) -> None:
    """Read KEY=VALUE lines from .env into environment variables."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def build_prompt(strategy: str, pair: str) -> str:
    template = (PROMPTS / f"{strategy}.txt").read_text(encoding="utf-8")
    paper_a = (DATA / f"{pair}_paper_a.txt").read_text(encoding="utf-8").strip()
    paper_b = (DATA / f"{pair}_paper_b.txt").read_text(encoding="utf-8").strip()
    return template.format(paper_a=paper_a, paper_b=paper_b)


def extract_json(text: str) -> dict:
    """Parse the model's answer; tolerate ```json fences or text around the object."""
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if match:
            return json.loads(match.group(0))
        raise


def make_client():
    from openai import OpenAI  # imported here so --dry-run works without the package

    api_key = os.environ.get("LLM_API_KEY")
    if not api_key:
        raise SystemExit("LLM_API_KEY is missing. Copy .env.example to .env and add your key.")
    return OpenAI(api_key=api_key, base_url=os.environ.get("LLM_BASE_URL") or None)


def ask_llm(client, model: str, prompt: str, retries: int = 6) -> str:
    """Call the LLM; on temporary errors (overload 503, rate limit 429) wait and retry."""
    for attempt in range(1, retries + 1):
        try:
            response = client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0,  # as deterministic as possible, so runs are comparable
            )
            return response.choices[0].message.content
        except Exception as error:
            status = getattr(error, "status_code", None)
            print(f"  API error {status or ''} ({error.__class__.__name__}): {str(error)[:200]}")
            # Errors like a wrong key (401/403) or model name (404) will not fix themselves.
            if status in (400, 401, 403, 404) or attempt == retries:
                raise
            wait = min(30 * attempt, 120)
            print(f"  attempt {attempt}/{retries} failed, retrying in {wait}s ...")
            time.sleep(wait)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dry-run", action="store_true", help="print prompts, do not call the API")
    parser.add_argument("--list-models", action="store_true", help="list models your key can use")
    parser.add_argument("--force", action="store_true", help="redo pairs that already have an output")
    args = parser.parse_args()

    load_env(ROOT / ".env")

    if args.list_models:
        for m in make_client().models.list():
            print(m.id)
        return

    model = os.environ.get("LLM_MODEL", "")
    client = None if args.dry_run else make_client()
    if not args.dry_run and not model:
        raise SystemExit("LLM_MODEL is missing in .env (run with --list-models to see options).")

    for strategy in STRATEGIES:
        (OUTPUTS / strategy).mkdir(parents=True, exist_ok=True)
        for pair in PAIRS:
            prompt = build_prompt(strategy, pair)
            print(f"[{strategy}] {pair}: {len(prompt.split())} words in prompt")

            if args.dry_run:
                print("-" * 70 + "\n" + prompt + "\n" + "-" * 70)
                continue

            out_file = OUTPUTS / strategy / f"{pair}.json"
            if out_file.exists() and not args.force:
                print(f"  already done ({out_file.relative_to(ROOT)}), skipping (use --force to redo)")
                continue

            raw = ask_llm(client, model, prompt)
            try:
                answer = extract_json(raw)
                missing = REQUIRED_KEYS - answer.keys()
                if missing:
                    print(f"  warning: answer is missing keys {sorted(missing)}")
            except json.JSONDecodeError:
                print("  warning: answer was not valid JSON; saving the raw text instead")
                answer = {"raw_response": raw}

            answer["_meta"] = {
                "pair": pair,
                "strategy": strategy,
                "model": model,
                "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            }
            out_file.write_text(json.dumps(answer, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            print(f"  saved {out_file.relative_to(ROOT)}  ->  conflict_type: {answer.get('conflict_type')}")
            time.sleep(4)  # stay under free-tier rate limits


if __name__ == "__main__":
    main()
