"""Tests for Saudi payer policy deduction rules."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "demo" / "insurers")]
import policy


def test_deduction_room_limit():
    """Room rent above policy class limit - should only cut excess."""
    bill = [{"head": "Room rent", "qty": 5, "rate": 4000, "amount": 20000}]
    # For Bupa Arabia (limit 1200): excess = 5 * (4000 - 1200) = 14000, rounded to SAR 100 -> 14000
    cut = policy.deduction("Room rate above policy class limit", bill, "Bupa Arabia")
    assert cut == 14000


def test_deduction_entire_line_disallowed():
    """Investigation charges - entire line disallowed."""
    bill = [{"head": "Investigations (lab, imaging)", "qty": 1, "rate": 15000, "amount": 15000}]
    cut = policy.deduction("Investigation charges not justified", bill, "Bupa Arabia")
    assert cut == 15000


def test_deduction_co_pay():
    """Co-payment: 20% of total bill (Saudi standard)."""
    bill = [
        {"head": "Room rent", "qty": 3, "rate": 3000, "amount": 9000},
        {"head": "Doctor & surgeon fees", "qty": 1, "rate": 10000, "amount": 10000},
    ]
    cut = policy.deduction("Co-pay 20% per policy terms", bill, "Bupa Arabia")
    # 20% of 19000 = 3800, rounded to SAR 100 -> 3800
    assert cut == 3800


def test_deduction_implants_not_payable():
    bill = [{"head": "Implants", "qty": 1, "rate": 45000, "amount": 45000}]
    cut = policy.deduction("Implant not on approved list", bill, "Tawuniya")
    assert cut == 45000


def test_deduction_charges_exceed_tariff():
    """Excess charges: 30% of the fee line."""
    bill = [{"head": "Doctor & surgeon fees", "qty": 1, "rate": 50000, "amount": 50000}]
    cut = policy.deduction("Charges exceed CHI tariff schedule", bill, "Tawuniya")
    assert cut == 15000  # 30% of 50000


def test_room_limits_per_insurer():
    assert policy.ROOM_LIMIT["Bupa Arabia"] == 1200
    assert policy.ROOM_LIMIT["Tawuniya"] == 1000
    assert policy.ROOM_LIMIT["Al Rajhi Takaful"] == 1200


def test_co_pay_rate():
    assert policy.CO_PAY == 0.20
