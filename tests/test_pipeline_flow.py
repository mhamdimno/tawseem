"""End-to-end test of Tawseem's pipeline WITHOUT any network or AI key.

The real reader agent is replaced by a deterministic fake, so this exercises the whole flow:
read -> match -> decide -> denial assessment -> results.csv -> idempotency. It is the offline stand-in for
pressing "Import" then "Post" in the Claim Reconciliation tab.
"""
import sys
import tempfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "integration" / "tawseem")]

import ai  # noqa: E402
import connectors  # noqa: E402
import pipeline  # noqa: E402


# The claims the hospital billed (as the HIMS export would return them).
CLAIMS = pd.DataFrame([
    {"claim_id": "ANM-1001", "patient_name": "Nouf Al-Otaibi", "insurer": "Bupa Arabia",
     "admission_date": "2026-11-01", "amount_claimed": 311600, "status": "SUBMITTED"},
    {"claim_id": "ANM-1002", "patient_name": "Khalid Al-Harbi", "insurer": "Tawuniya",
     "admission_date": "2026-11-02", "amount_claimed": 50000, "status": "SUBMITTED"},
    {"claim_id": "ANM-1003", "patient_name": "Aisha Al-Zahrani", "insurer": "MedGulf",
     "admission_date": "2026-11-03", "amount_claimed": 20000, "status": "SUBMITTED"},
])

# What the fake reader agent "extracts" from one e-mail.
SETTLEMENTS = [
    ai.Settlement(claim_no="1001", patient_name="NOUF ALOTAIBI", billed=311600, paid=233200,
                  reason="Investigation charges not justified", category="OTHER", confidence=95,
                  source_quote="Hospital ref ANM-1001 ... Amount settled SAR 233,200"),
    ai.Settlement(claim_no="1002", patient_name="K Al-Harbi", billed=50000, paid=45000,
                  reason="Room rate above policy class limit", category="ROOM_LIMIT", confidence=0.88,
                  source_quote="Room rent above the policy class limit"),
    ai.Settlement(claim_no="1003", patient_name="Aisha Al-Zahrani", billed=20000, paid=20000,
                  reason="", category="OTHER", confidence=0.97, source_quote="Settled in full"),
]


# Wires in the fakes the pipeline should use.
def _patch(monkey=None):
    pipeline.llm.READY = True                       # pretend a key is present
    connectors.fetch_claims = lambda: CLAIMS.copy()
    pipeline.read = lambda email, log: list(SETTLEMENTS)
    pipeline.draft = lambda row, log: f"Appeal for {row['claim_id']}"   # no AI


def test_pipeline_fills_and_assesses_recovery():
    _patch()
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp)
        df, handled = pipeline.run([{"file": "bupa.pdf", "text": "..."}], out=out, log=lambda *_: None)
        assert set(df.claim_id) == {"ANM-1001", "ANM-1002", "ANM-1003"}
        assert handled == {"bupa.pdf"}
        r = df.set_index("claim_id")
        assert r.at["ANM-1001", "result"] == "UNFAIR_CUT"
        assert r.at["ANM-1001", "cut"] == 78400
        assert r.at["ANM-1001", "denial_code"] == "MEDICAL_NECESSITY"
        assert r.at["ANM-1001", "expected_recovery"] == int(round(78400 * 0.60))
        assert r.at["ANM-1001", "confidence"] == 0.95          # a percentage from the model is normalised
        assert r.at["ANM-1002", "result"] == "FAIR_CUT"
        assert r.at["ANM-1002", "expected_recovery"] == 0
        assert r.at["ANM-1003", "result"] == "PAID_FULL"
        # The results file is written with the denial-intelligence columns.
        saved = pd.read_csv(out / "results.csv")
        for col in ("claim_id", "denial_code", "recoverability", "expected_recovery", "match_confidence", "appeal_letter"):
            assert col in saved.columns


def test_pipeline_never_overwrites_a_settled_claim():
    _patch()
    settled = CLAIMS.copy()
    settled.loc[settled.claim_id == "ANM-1001", "status"] = "SETTLEMENT ENTERED"
    connectors.fetch_claims = lambda: settled
    with tempfile.TemporaryDirectory() as tmp:
        df, _ = pipeline.run([{"file": "bupa.pdf", "text": "..."}], out=Path(tmp), log=lambda *_: None)
        assert pd.isna(df.set_index("claim_id").at["ANM-1001", "paid"])   # not touched


def test_pipeline_is_idempotent_with_previous_results():
    _patch()
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp)
        df, _ = pipeline.run([{"file": "bupa.pdf", "text": "..."}], out=out, log=lambda *_: None)
        # Re-running with the previous results must not fill anything again.
        df2, _ = pipeline.run([{"file": "bupa.pdf", "text": "..."}], out=out, log=lambda *_: None, previous=df)
        assert int(df2.new.sum()) == 0
        assert (df2.set_index("claim_id").at["ANM-1001", "paid"]) == 233200   # kept from earlier
