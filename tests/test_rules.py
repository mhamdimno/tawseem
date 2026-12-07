"""Tests for Tawseem's rules engine: claim matching, name similarity, and decision logic.
All tests use deterministic code (no AI), so results are always the same."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "integration" / "tawseem")]
import rules
import pandas as pd


class FakeSettlement:
    """A settlement from an insurer's letter, the way rules.py expects it."""
    def __init__(self, claim_no, patient_name, billed):
        self.claim_no = claim_no
        self.patient_name = patient_name
        self.billed = billed


def test_similar_identical():
    assert rules.similar("Nouf Al-Otaibi", "Nouf Al-Otaibi") == 1.0


def test_similar_typo():
    assert rules.similar("Nouf Al Otaibe", "Nouf Al-Otaibi") > 0.8


def test_similar_initials():
    """Saudi name with initial: 'N. Al-Otaibi' should match 'Nouf Al-Otaibi'"""
    assert rules.similar("N. Al-Otaibi", "Nouf Al-Otaibi") == 1.0


def test_similar_surname_only():
    assert rules.similar("Al-Otaibi", "Nouf Al-Otaibi") > 0.5


def test_similar_different():
    assert rules.similar("Ahmed Al-Rajhi", "Nouf Al-Otaibi") < 0.5


def test_find_claim_by_number():
    claims = pd.DataFrame({
        "claim_id": ["ANM-1001", "ANM-1002"],
        "patient_name": ["Nouf Al-Otaibi", "Khalid Al-Harbi"],
        "amount_claimed": [31500, 22500],
    })
    letter = FakeSettlement("1001", "Nouf Al-Otaibi", 31500)
    idx, how = rules.find_claim(letter, claims)
    assert idx == 0
    assert how == "claim number"


def test_find_claim_by_name_and_amount():
    claims = pd.DataFrame({
        "claim_id": ["ANM-1001", "ANM-1002"],
        "patient_name": ["Nouf Al-Otaibi", "Khalid Al-Harbi"],
        "amount_claimed": [31500, 22500],
    })
    # No claim number, similar name, same amount
    letter = FakeSettlement(None, "Nouf Al Otaibe", 31500)
    idx, how = rules.find_claim(letter, claims)
    assert idx == 0
    assert how == "name + amount"


def test_find_claim_no_match():
    claims = pd.DataFrame({
        "claim_id": ["ANM-1001"],
        "patient_name": ["Nouf Al-Otaibi"],
        "amount_claimed": [31500],
    })
    letter = FakeSettlement(None, "John Doe", 50000)
    idx, how = rules.find_claim(letter, claims)
    assert idx is None
    assert how == ""


def test_decide_paid_full():
    """Paid in full when cut is within tolerance."""
    assert rules.decide(0, "OTHER") == "PAID_FULL"
    assert rules.decide(50, "OTHER") == "PAID_FULL"  # Within SAR 100 tolerance


def test_decide_fair_cut():
    assert rules.decide(5000, "ROOM_LIMIT") == "FAIR_CUT"
    assert rules.decide(2000, "NOT_COVERED_ITEMS") == "FAIR_CUT"
    assert rules.decide(3000, "PATIENT_SHARE") == "FAIR_CUT"


def test_decide_unfair_cut():
    assert rules.decide(78400, "OTHER") == "UNFAIR_CUT"


def test_decide_tolerance_edge():
    """At exactly TOLERANCE, it's still PAID_FULL."""
    assert rules.decide(100, "OTHER") == "PAID_FULL"


def test_decide_tolerance_above():
    """Just above TOLERANCE should be UNFAIR_CUT for OTHER."""
    assert rules.decide(101, "OTHER") == "UNFAIR_CUT"


def test_find_claim_best_score():
    """When multiple match by amount, pick the most similar name."""
    claims = pd.DataFrame({
        "claim_id": ["ANM-1001", "ANM-1003"],
        "patient_name": ["Nouf Al-Otaibi", "Noura Al-Otaibi"],
        "amount_claimed": [31500, 31500],
    })
    letter = FakeSettlement(None, "Nouf Al-Otaibi", 31500)
    idx, how = rules.find_claim(letter, claims)
    assert idx == 0  # Should match the more similar name
    assert how == "name + amount"


def test_similar_full_name_vs_partial():
    """Handle Saudi full names with tribal/family component."""
    assert rules.similar("Khalid Al-Qahtani", "K. Al-Qahtani") == 1.0


# Run with: pytest tests/test_rules.py -v
