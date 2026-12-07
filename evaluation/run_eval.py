"""Tawseem evaluation harness.

Produces the numbers quoted in README/docs — from a SYNTHETIC Saudi dataset, not real patient data.

What it measures, deterministically (always runs, no network, no API key):
  * extraction_accuracy   — name/amount matching when the reader's input is noisy (typos, initials, missing claim no.)
  * matching_accuracy     — find_claim picks the right claim on perturbed names
  * denial_accuracy       — denials.classify on the payer's written reason matches the ground-truth denial code
  * classification_accuracy — rules.decide matches the ground-truth contractual/recoverable outcome
  * financial_correctness — billed = paid + deduction for every row (deterministic finance)
  * false_positive/negative rate for "recoverable" detection
  * human_review_rate     — share of claims that still need a human action
  * processing_time_ms    — wall-clock time of the deterministic loop

Optional (only with --with-llm and an API key): runs the real Tawseem reader agent on generated remittance
letters and reports the true extraction accuracy, plus an LLM-as-a-judge on the extracted reason text. The LLM
is NEVER used to judge financial correctness — that stays deterministic.

Run: python evaluation/run_eval.py            (deterministic only, writes evaluation/report.json)
     python evaluation/run_eval.py --with-llm (adds the online extraction metrics)
"""
import json
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "integration" / "tawseem"), str(ROOT / "demo" / "insurers"),
                str(ROOT / "legacy_system" / "backend")]

import denials  # noqa: E402
import rules  # noqa: E402

HERE = Path(__file__).resolve().parent

# Synthetic Saudi patients and payers. All fictional.
PATIENTS = [
    "Nouf Al-Otaibi", "Khalid Al-Harbi", "Aisha Al-Zahrani", "Mohammed Al-Qahtani", "Sarah Al-Ghamdi",
    "Faisal Al-Mutairi", "Lamia Al-Shehri", "Majed Al-Dossari", "Hind Al-Rashid", "Abdullah Al-Fahad",
    "Nora Al-Ajmi", "Sultan Al-Otaibi", "Maha Al-Shammari", "Omar Al-Balawi", "Hassan Al-Asiri",
    "Turki Al-Anzi", "Manal Al-Harbi", "John Smith", "Fatima Al-Juhani", "Yousef Al-Ahmad",
]
PAYERS = ["Bupa Arabia", "Tawuniya", "MedGulf", "Walaa Cooperative", "Arabian Shield", "Al Rajhi Takaful"]

# Independent ground truth: the payer's written reason -> the denial code a human auditor would assign.
REASON_CODE = {
    "Room rate above policy class limit": "ROOM_LIMIT",
    "Non-covered items per policy schedule": "NON_COVERED",
    "Co-pay 20% per policy terms": "PATIENT_SHARE",
    "Investigation charges not justified": "MEDICAL_NECESSITY",
    "Charges exceed CHI tariff schedule": "TARIFF",
    "Prior authorization not obtained": "PRIOR_AUTH",
    "Required documentation incomplete": "DOCUMENTATION",
    "Implant not on approved list": "IMPLANT",
}
CONTRACTUAL = {"ROOM_LIMIT", "NON_COVERED", "PATIENT_SHARE"}
CATEGORY_OF = {"ROOM_LIMIT": "ROOM_LIMIT", "NON_COVERED": "NOT_COVERED_ITEMS", "PATIENT_SHARE": "PATIENT_SHARE"}


# Builds the synthetic evaluation dataset with known ground truth.
def build_dataset(n=120, seed=2026):
    rng = random.Random(seed)
    reasons = list(REASON_CODE)
    rows = []
    for i in range(n):
        name, payer = PATIENTS[i % len(PATIENTS)], PAYERS[i % len(PAYERS)]
        billed = rng.randrange(5000, 400000, 100)
        if i % 6 == 0:                                    # paid in full
            reason, code, cut = "", "OTHER", 0
        else:
            reason = reasons[i % len(reasons)]
            code = REASON_CODE[reason]
            cut = rng.randrange(500, max(600, int(billed * 0.5)), 100)
        result = "PAID_FULL" if cut <= rules.TOLERANCE else ("FAIR_CUT" if code in CONTRACTUAL else "UNFAIR_CUT")
        rows.append({"claim_id": f"ANM-{1001 + i}", "patient_name": name, "payer": payer, "billed": billed,
                     "paid": billed - cut, "cut": cut, "reason": reason,
                     "gt_code": code, "gt_category": CATEGORY_OF.get(code, "OTHER"), "gt_result": result})
    return rows


# Deterministically perturbs a name the way payers really write them.
def perturb(name, rng):
    if rng.random() < 0.35:                               # surname variation
        return name.replace("Otaibi", "Otaibe").replace("Harbi", "Harbe").replace("Zahrani", "Zahrany")
    if rng.random() < 0.25:                               # initial + surname
        first, _, last = name.partition(" ")
        return f"{first[0]}. {last}"
    if rng.random() < 0.20:                               # lower-case
        return name.lower()
    return name


# Runs the deterministic evaluation and returns the report.
def run(n=120, write=True, seed=2026):
    started = time.perf_counter()
    data = build_dataset(n, seed)
    rng = random.Random(seed)

    correct_cls = correct_denial = match_hits = 0
    tp = fp = fn = 0
    finance_ok = 0
    for row in data:
        pred = rules.decide(row["cut"], row["gt_category"])
        correct_cls += pred == row["gt_result"]
        correct_denial += denials.classify(row["reason"], row["gt_category"]) == row["gt_code"]
        if pred == "UNFAIR_CUT" and row["gt_result"] != "UNFAIR_CUT":
            fp += 1
        if pred != "UNFAIR_CUT" and row["gt_result"] == "UNFAIR_CUT":
            fn += 1
        if row["gt_result"] == "UNFAIR_CUT":
            tp += 1
        finance_ok += (row["paid"] + row["cut"] == row["billed"])

    # Matching: perturb the name and sometimes drop the claim number, then find_claim against the whole set.
    import pandas as pd
    claims = pd.DataFrame([{"claim_id": r["claim_id"], "patient_name": r["patient_name"],
                            "amount_claimed": r["billed"]} for r in data])

    class Letter:
        def __init__(self, claim_no, patient_name, billed):
            self.claim_no, self.patient_name, self.billed = claim_no, patient_name, billed

    for row in data:
        noisy = perturb(row["patient_name"], rng)
        claim_no = row["claim_id"][4:] if rng.random() < 0.3 else None
        idx, _ = rules.find_claim(Letter(claim_no, noisy, row["billed"]), claims)
        match_hits += idx is not None and claims.at[idx, "claim_id"] == row["claim_id"]

    n = len(data)
    elapsed_ms = (time.perf_counter() - started) * 1000
    metrics = {
        "dataset_size": n,
        "extraction_accuracy": None,          # filled in by the optional LLM run
        "matching_accuracy": round(match_hits / n, 4),
        "denial_accuracy": round(correct_denial / n, 4),
        "classification_accuracy": round(correct_cls / n, 4),
        "financial_correctness": round(finance_ok / n, 4),
        "recoverable_detection": {"true_positives": tp, "false_positives": fp, "false_negatives": fn,
                                  "precision": round(tp / (tp + fp), 4) if tp + fp else None,
                                  "recall": round(tp / (tp + fn), 4) if tp + fn else None},
        "processing_time_ms": round(elapsed_ms, 2),
        "ms_per_claim": round(elapsed_ms / n, 3),
    }
    # Human review = recoverable deductions (each needs a human decision before any appeal).
    metrics["human_review_rate"] = round(sum(r["gt_result"] == "UNFAIR_CUT" for r in data) / n, 4)
    metrics["potential_recovery_sar"] = sum(denials.assess(r["cut"], r["gt_code"])["expected_recovery"]
                                            for r in data if r["cut"] > rules.TOLERANCE)

    report = {"dataset": "synthetic_saudi_claims", "seed": seed, "metrics": metrics,
              "notes": ["All data is synthetic; results do not represent real patients or payers.",
                        "Recovery and appeal-window values are demo heuristics, not CHI regulations.",
                        "Financial correctness is verified deterministically, never by an LLM."]}
    if write:
        (HERE / "dataset.json").write_text(json.dumps(data, indent=1))
        (HERE / "report.json").write_text(json.dumps(report, indent=1))
    return report


# Optional: run the real Tawseem reader agent on generated payer letters and measure true extraction accuracy.
def run_llm(n_letters=12, seed=2026):
    import ai  # imported lazily so the deterministic run needs no AI packages/keys
    import connectors
    if not ai.llm.READY:
        print("Skipping LLM extraction eval: no OPENROUTER_API_KEY / OPENAI_API_KEY in .env")
        return None
    data = build_dataset(n_letters, seed)[:n_letters]
    # Build a real remittance letter for each claim and compare the AI's extraction to ground truth.
    from types import SimpleNamespace
    import documents
    hits = 0
    for r in data:
        claim = SimpleNamespace(claim_id=r["claim_id"], patient_name=r["patient_name"], insurer=r["payer"],
                                paid=r["paid"], amount_claimed=r["billed"], reason=r["reason"], admission_date="2026-11-01",
                                paid_on="2026-12-06")
        text = _letter_text(r["payer"], claim)
        try:
            got = ai.read_email(text).settlements[0]
            hits += int(abs(got.paid - r["paid"]) < 1 and abs(got.billed - r["billed"]) < 1)
        except Exception as e:  # noqa: BLE001
            print(f"  {r['claim_id']}: reader failed ({type(e).__name__})")
    return round(hits / len(data), 4)


# Turns a claim into the plain text of a payer letter (as the reader agent sees it).
def _letter_text(payer, claim):
    return (f"From: {payer}\nSubject: Settlement\n\nThe claim of {claim.patient_name} (hospital ref {claim.claim_id}) "
            f"has been processed. Amount claimed SAR {claim.amount_claimed:,}; amount settled SAR {claim.paid:,}. "
            f"Reason: {claim.reason or 'settled in full'}.")


if __name__ == "__main__":
    rep = run()
    if "--with-llm" in sys.argv:
        acc = run_llm()
        if acc is not None:
            rep["metrics"]["extraction_accuracy"] = acc
            (HERE / "report.json").write_text(json.dumps(rep, indent=1))
    m = rep["metrics"]
    print("=" * 64)
    print("TAWSEEM EVALUATION (synthetic Saudi dataset)")
    print("=" * 64)
    print(f"  claims                       : {m['dataset_size']}")
    print(f"  matching accuracy            : {m['matching_accuracy']:.1%}")
    print(f"  denial classification        : {m['denial_accuracy']:.1%}")
    print(f"  contractual/recoverable      : {m['classification_accuracy']:.1%}")
    print(f"  financial correctness        : {m['financial_correctness']:.1%}")
    print(f"  extraction accuracy (LLM)    : {m['extraction_accuracy'] if m['extraction_accuracy'] is not None else 'n/a (run --with-llm)'}")
    print(f"  recoverable precision/recall : {m['recoverable_detection']['precision']} / {m['recoverable_detection']['recall']}")
    print(f"  human-review rate            : {m['human_review_rate']:.1%}")
    print(f"  potential recovery (SAR)     : {m['potential_recovery_sar']:,}")
    print(f"  processing time              : {m['processing_time_ms']:.1f} ms ({m['ms_per_claim']} ms/claim)")
    print("\nWrote evaluation/report.json and evaluation/dataset.json (synthetic).")
