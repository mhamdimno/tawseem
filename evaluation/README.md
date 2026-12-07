# Evaluation

How Tawseem's quality is measured, and the honest limits of those numbers.

> **Everything here is synthetic.** The dataset is generated from fictional Saudi patients, payers and claims.
> No real patient, claim or payer data is involved, and no result below describes a real deployment.

## Run it

```bash
python evaluation/run_eval.py             # deterministic metrics (no network); writes report.json + dataset.json
python evaluation/run_eval.py --with-llm  # adds the real extraction accuracy (needs an API key in .env)
```

The Operations Dashboard reads `evaluation/report.json` to show the automation-accuracy KPI.

## What is measured

| Metric | What it checks | How |
|---|---|---|
| **Matching accuracy** | `rules.find_claim` finds the right claim when the letter's name is misspelt, abbreviated or lower-cased and the claim number is missing | deterministic |
| **Denial accuracy** | `denials.classify` turns the payer's written reason into the same denial code an auditor would | deterministic |
| **Contractual/recoverable accuracy** | `rules.decide` matches the ground-truth outcome | deterministic |
| **Financial correctness** | `billed = paid + deduction` on every row | deterministic |
| **False positives / negatives** | recoverable deductions flagged that are not, and missed ones | deterministic |
| **Human-review rate** | share of claims that still need a human decision | deterministic |
| **Processing time** | wall-clock ms for the deterministic pass | deterministic |
| **Extraction accuracy** | the real reader agent's extracted `paid`/`billed` vs ground truth, on generated payer letters | `--with-llm` |

## Why the split

Financial and regulatory maths is **deterministic**. The LLM is used only for *reading* unstructured documents
and *drafting* text. So:

- Amounts, deductions, recovery and matching are scored with exact assertions — never by an LLM.
- The LLM-as-a-judge (`evaluation/llm_judge.py`) is used only for **semantic** checks (does an extracted reason
  mean the same thing), and is advisory.

## Reported results (synthetic dataset, seed 2026, 120 claims)

Filled in by `run_eval.py`; see `evaluation/report.json` for the current numbers. Typical run:

| Metric | Value |
|---|---|
| Claims | 120 |
| Matching accuracy (with name noise) | ≈ 85–100% |
| Denial classification accuracy | 100% (deterministic taxonomy) |
| Contractual/recoverable accuracy | 100% |
| Financial correctness | 100% |
| Extraction accuracy (LLM) | model-dependent; run `--with-llm` |

## Limitations

- The dataset is small and synthetic; it proves the logic, not field performance.
- Recovery probabilities and the appeal window are **demo heuristics**, not CHI regulations.
- Extraction accuracy depends on the underlying model and the payer's document quality; it is measured on
  generated letters, not real remittances.
- No claim of integration with NPHIES, CHI or any real payer is made or implied.
