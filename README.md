# Assignment 1: Detecting Scientific Conflicts with Prompting

Engineering with Generative AI, Winter Semester 2026/27 · Banafsheh Ebrahimi Naghani

This repository asks a large language model (LLM) to identify the disagreement between
two research papers, using two prompting strategies, and compares the answers with
hand-written reference answers (gold labels).

## Paper pairs

| Pair | Topic | Paper A | Paper B | Gold conflict type |
|---|---|---|---|---|
| 1 | Intrusion detection dataset (CICIDS2017) | [Sharafaldin et al., 2018](https://www.scitepress.org/papers/2018/66398/66398.pdf) | [Engelen et al., 2021](https://intrusion-detection.distrinet-research.be/WTMC2021/Resources/wtmc2021_Engelen_Troubleshooting.pdf) | methodological_disagreement |
| 2 | Encrypted traffic classification (ET-BERT) | [Lin et al., 2022](https://arxiv.org/pdf/2202.06335) | [Yu et al., 2026](https://arxiv.org/pdf/2610.17961) | replication_failure |
| 3 | Congestion control (BBR vs. CUBIC) | [Cardwell et al., 2016](https://web.stanford.edu/class/cs244/papers/bbr.pdf) | [Ware et al., 2019](https://par.nsf.gov/servlets/purl/10121285) | contradictory_results |

## Repository structure

```
gold/            gold-label JSON files (my reference answers), one per pair
data/            input text given to the model: the abstract of each paper
                 (Pair 3, Paper A has no abstract, so its Conclusion is used)
prompts/         the two prompt templates: zero_shot.txt and few_shot.txt
src/             Python code
  extract_texts.py   extracts the input text from the PDFs into data/
  run_prompts.py     sends every pair to the LLM with every strategy
  evaluate.py        compares outputs with gold labels, builds the results table
outputs/         model answers: outputs/<strategy>/<pair>.json
evaluation/      manual scores and the final results table
papers/          place the six PDFs here (not included, see below)
```

## Prompting strategies

1. **zero_shot**: task description, list of the six conflict types, the two paper texts,
   and the required JSON format.
2. **few_shot**: the same, plus one worked example before the real papers. The example
   is a real, well-known disagreement from machine learning that is not one of the three
   evaluated pairs: Keskar et al., "On Large-Batch Training for Deep Learning:
   Generalization Gap and Sharp Minima" (ICLR 2017, arXiv:1609.04836) versus Dinh et al.,
   "Sharp Minima Can Generalize For Deep Nets" (ICML 2017, arXiv:1703.04933). The example
   uses short summaries of the two abstracts and is labelled `definition_scope_mismatch`,
   a type that none of the evaluated pairs has, so it does not hint at their answers.

Both strategies use exactly the same paper texts, so only the prompt differs.
All results in `outputs/` were produced with **gemini-flash-lite-latest** via the Gemini API
(temperature 0, one run per pair and strategy).

## How to run

**1. Install Python 3.10+ and the dependency**

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

**2. Add your API key**

Copy `.env.example` to `.env` and paste your key. By default the code uses the Google
Gemini API (free key at https://aistudio.google.com/apikey); OpenAI or a local Ollama
model also work, see `.env.example`. To see which model names your key can use:

```bash
python src/run_prompts.py --list-models
```

**3. (Optional) Re-create the input texts from the PDFs**

The extracted texts are already in `data/`. To re-create them, download the six PDFs
(links above) into `papers/` as `pair1_paper_a.pdf`, `pair1_paper_b.pdf`, ... and run
(requires `pdftotext` from poppler-utils):

```bash
python src/extract_texts.py
```

**4. Run the prompts**

```bash
python src/run_prompts.py --dry-run   # optional: only show the prompts
python src/run_prompts.py             # writes outputs/<strategy>/<pair>.json
```

**5. Evaluate**

```bash
python src/evaluate.py   # creates evaluation/manual_scores.csv
# fill in claim_correct and explanation_score in that file, then:
python src/evaluate.py   # writes evaluation/results_table.md
```

The conflict type is checked automatically. Whether the model found the right
conflicting claim and the quality of its explanation (1 = wrong, 5 = as good as the gold
explanation) are scored by hand.

## Use of AI tools

Claude (Anthropic) was used to help understand the assignment, draft the gold-label
files (which I checked against the papers), and write the Python code.
