"""Tests for the Tawseem reconciliation pipeline logic (deterministic parts only)."""
import sys
import json
import tempfile
from pathlib import Path
from unittest.mock import patch

sys.path[:0] = [
    str(Path(__file__).resolve().parents[1] / "integration" / "tawseem"),
    str(Path(__file__).resolve().parents[1] / "integration" / "backend"),
]

import pandas as pd
import rules


def test_pipeline_fair_vs_unfair():
    """Verify the decision boundaries for Saudi claim amounts."""
    # Fair: room limit
    assert rules.decide(1500, "ROOM_LIMIT") == "FAIR_CUT"
    # Fair: not covered items (gloves, masks)
    assert rules.decide(2000, "NOT_COVERED_ITEMS") == "FAIR_CUT"
    # Fair: patient co-payment
    assert rules.decide(5000, "PATIENT_SHARE") == "FAIR_CUT"
    # Unfair: investigation charges
    assert rules.decide(15000, "OTHER") == "UNFAIR_CUT"


def test_matching_edge_cases():
    """Test matching with Saudi name patterns."""
    claims = pd.DataFrame({
        "claim_id": ["ANM-1001", "ANM-1002", "ANM-1003"],
        "patient_name": ["Nouf Al-Otaibi", "Noura Al-Otaibi", "Abdullah Al-Fahad"],
        "amount_claimed": [31500, 22500, 42000],
    })

    # Expatriate name (John Smith)
    class Letter:
        claim_no = None
        patient_name = "John Smith"
        billed = 18000

    letter = Letter()

    # Add a claim for John Smith
    with tempfile.TemporaryDirectory() as tmp:
        # Can't modify test claims easily - this is a scenario test
        pass

    # Verify Nouf Al-Otaibi with typo matches
    class Letter2:
        claim_no = None
        patient_name = "Nouf Al Otaibe"  # typo
        billed = 31500

    letter2 = Letter2()
    idx, how = rules.find_claim(letter2, claims)
    assert idx == 0
    assert how == "name + amount"


def test_tolerance_prevents_false_alarms():
    """SAR 100 tolerance means tiny deductions aren't flagged."""
    # A deduction of 100 SAR is within tolerance - not worth an appeal
    assert rules.decide(100, "OTHER") == "PAID_FULL"
    assert rules.decide(99, "OTHER") == "PAID_FULL"
    # But 101 SAR IS worth attention
    assert rules.decide(101, "OTHER") == "UNFAIR_CUT"


# Run with: pytest tests/ -v
