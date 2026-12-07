"""Tests for the Operations Dashboard KPIs and the denial worklist (deterministic, from the HIMS DB)."""
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "integration" / "backend"), str(ROOT / "integration" / "tawseem")]

import dashboard  # noqa: E402  (imports db + denials)
import db  # noqa: E402


# Seeds a tiny HIMS database: one recoverable deduction and one contractual deduction.
def _seed(tmp):
    db.DB = Path(tmp) / "test.db"
    db.connect()
    for uhid, name, branch in [("ANM260100", "Nouf Al-Otaibi", "Riyadh Main"), ("ANM260101", "Khalid Al-Harbi", "Jeddah")]:
        db.run("INSERT INTO patients (uhid, name, branch) VALUES (?, ?, ?)", uhid, name, branch)
    db.run("INSERT INTO claims (claim_id, uhid, insurer, billed, submitted, status) VALUES (?, ?, ?, ?, ?, ?)",
           "ANM-1001", "ANM260100", "Bupa Arabia", 311600, "2026-11-09", "AUTO-RECONCILED")
    db.run("INSERT INTO claims (claim_id, uhid, insurer, billed, submitted, status) VALUES (?, ?, ?, ?, ?, ?)",
           "ANM-1002", "ANM260101", "Tawuniya", 100000, "2026-11-09", "AUTO-RECONCILED")
    db.run("INSERT OR REPLACE INTO settlements VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
           "ANM-1001", 233200, 78400, "Investigation charges not justified", "TAWSEEM", "2026-11-10T09:00",
           "UNFAIR_CUT", "bupa.pdf", None)
    db.run("INSERT OR REPLACE INTO settlements VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
           "ANM-1002", 95000, 5000, "Room rate above policy class limit", "TAWSEEM", "2026-11-11T09:00",
           "FAIR_CUT", "tawuniya.pdf", None)


def test_dashboard_recovery_and_branches():
    with tempfile.TemporaryDirectory() as tmp:
        _seed(tmp)
        d = dashboard.compute_dashboard()
        assert d["total_claims"] == 2
        assert d["awaiting_reconciliation"] == 0
        assert d["deducted_claims"] == 2
        assert d["total_deducted"] == 83400
        assert d["disputed"] == 1 and d["contractual"] == 1
        # Only the recoverable (medical-necessity) deduction contributes, at the demo 60% heuristic.
        assert d["potential_recovery"] == int(round(78400 * 0.60))
        assert set(d["by_branch"]) == {"Riyadh Main", "Jeddah"}
        assert d["by_branch"]["Riyadh Main"]["recovery"] > 0
        assert d["by_branch"]["Jeddah"]["recovery"] == 0


def test_denial_worklist_sorted_and_actionable():
    with tempfile.TemporaryDirectory() as tmp:
        _seed(tmp)
        work = dashboard.compute_denials()
        assert len(work) == 2
        assert work[0]["claim_id"] == "ANM-1001"           # highest expected recovery first
        assert work[0]["code"] == "MEDICAL_NECESSITY"
        assert work[0]["action"] and work[0]["appeal_deadline"] == "2026-12-10"
        contractual = [w for w in work if w["claim_id"] == "ANM-1002"][0]
        assert contractual["expected_recovery"] == 0


def test_dashboard_mismatch_detection():
    with tempfile.TemporaryDirectory() as tmp:
        _seed(tmp)
        # Break the arithmetic on one claim: paid + deduction != billed.
        db.run("UPDATE settlements SET paid = 1 WHERE claim_id = 'ANM-1001'")
        assert dashboard.compute_dashboard()["mismatched"] == 1
