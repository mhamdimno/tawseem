# Evaluation — Tawseem

The full, honest methodology lives in **[../evaluation/README.md](../evaluation/README.md)** and the numbers in
**[../evaluation/report.json](../evaluation/report.json)**. This page is the summary.

> **All results are from a synthetic Saudi dataset.** They do not describe any real hospital, patient or payer.

## Reproduce

```bash
python evaluation/run_eval.py             # deterministic metrics (no network)
python evaluation/run_eval.py --with-llm  # adds real extraction accuracy (needs an API key in .env)
python tests/run_tests.py                 # the full test suite (or: pytest tests/ -v)
```

## What is measured, and how

| Metric | Method | Why this method |
|---|---|---|
| Matching accuracy | Deterministic: perturb names (typos, initials, hyphen/space variants, missing claim no.) then `rules.find_claim` | matching must be reproducible and tolerant of Saudi name spellings |
| Denial classification accuracy | Deterministic: `denials.classify` vs. an independent ground-truth code | the taxonomy is a business rule, not a model guess |
| Contractual vs. recoverable | Deterministic: `rules.decide` vs. ground truth | money decisions stay deterministic |
| Financial correctness | Deterministic: `billed = paid + deduction` on every row | **never** judged by an LLM |
| False positives / negatives | Deterministic counts for "recoverable" detection | a false positive costs a wasted appeal; a false negative loses revenue |
| Human-review rate | Deterministic share of claims needing a human decision | measures the HITL load, not just accuracy |
| Processing time | Wall-clock ms for the deterministic pass | shows the operational cost |
| Extraction accuracy | Optional online run of the real reader agent on generated payer letters | the only place an LLM is scored |

## Current result (seed 2026, 120 claims)

| Metric | Value |
|---|---|
| Matching accuracy | 100% |
| Denial classification | 100% |
| Contractual vs. recoverable | 100% |
| Financial correctness | 100% |
| Recoverable precision / recall | 1.00 / 1.00 |
| Human-review rate | ~54% |
| Processing time | ~1.6 ms / claim |

## LLM-as-a-judge

`evaluation/llm_judge.py` scores **semantic** equivalence only (does an extracted reason mean the same as ground
truth). It is advisory and is **never** used to judge amounts, deductions or reconciliation correctness — those are
deterministic assertions. See the "Why the split" section of `evaluation/README.md`.

## Limitations

- Small, synthetic dataset: proves the logic, not field performance.
- Recovery probabilities and the appeal window are **demo heuristics**, not CHI regulations.
- Extraction quality depends on the model and the real document; it is measured on generated letters here.
- No integration with NPHIES, CHI or any real payer exists or is claimed.
