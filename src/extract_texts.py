"""Extract the input text (abstract, or a substitute section) from each paper PDF.

The same extracted text is used for every prompting strategy, so that only the
prompt changes between strategies.

Usage:
    python src/extract_texts.py

Requires the `pdftotext` command-line tool (poppler-utils).
"""

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAPERS = ROOT / "papers"
DATA = ROOT / "data"

# For each paper: (start marker, end marker). The text between them is kept.
# Pair 3 / Paper A (an ACM Queue magazine article) has no abstract, so its
# Conclusion section is used instead.
SECTIONS = {
    "pair1_paper_a": ("Abstract:", "INTRODUCTION"),
    "pair1_paper_b": ("Abstract—", "Index Terms"),
    "pair2_paper_a": ("ABSTRACT", "CCS CONCEPTS"),
    "pair2_paper_b": ("Abstract—", "Index Terms"),
    "pair3_paper_a": ("CONCLUSION", "The authors can be contacted"),
    "pair3_paper_b": ("ABSTRACT", "INTRODUCTION"),
}

# Running headers / page numbers of the ACM Queue layout.
NOISE = [
    r"acmqueue \| september-october 2016 \d+",
    r"^networks$",
    r"^\d+ of 34$",
]


def pdf_to_text(pdf: Path) -> str:
    result = subprocess.run(
        ["pdftotext", str(pdf), "-"], capture_output=True, text=True, check=True
    )
    return result.stdout


def clean(text: str) -> str:
    lines = []
    for line in text.splitlines():
        line = line.strip()
        if any(re.search(p, line) for p in NOISE):
            continue
        lines.append(line)
    text = " ".join(l for l in lines if l)
    text = re.sub(r"-\s+(?=[a-z])", "", text)  # re-join hyphenated line breaks
    text = re.sub(r"\s+", " ", text).strip()
    return re.sub(r"\s\d$", "", text)  # drop a trailing footnote/section number


def main() -> None:
    DATA.mkdir(exist_ok=True)
    for name, (start, end) in SECTIONS.items():
        raw = pdf_to_text(PAPERS / f"{name}.pdf")
        i = raw.find(start)
        j = raw.find(end, i + len(start))
        if i == -1 or j == -1:
            raise ValueError(f"Markers not found in {name}: {start!r} / {end!r}")
        section = clean(raw[i + len(start) : j])
        (DATA / f"{name}.txt").write_text(section + "\n", encoding="utf-8")
        print(f"{name}: {len(section.split())} words")


if __name__ == "__main__":
    main()
