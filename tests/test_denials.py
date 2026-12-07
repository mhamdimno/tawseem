"""Tests for Tawseem's Denial Intelligence & Revenue Recovery engine (deterministic)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "integration" / "tawseem"))
import denials  # noqa: E402


def test_classify_medical_necessity():
    assert denials.classify("Investigation charges not justified", "OTHER") == "MEDICAL_NECESSITY"


def test_classify_tariff():
    assert denials.classify("Charges exceed CHI tariff schedule", "OTHER") == "TARIFF"


def test_classify_documentation_and_prior_auth():
    assert denials.classify("Required documentation incomplete", "OTHER") == "DOCUMENTATION"
    assert denials.classify("Prior authorization not obtained", "OTHER") == "PRIOR_AUTH"


def test_classify_contractual_from_reason_and_category():
    assert denials.classify("Room rate above policy class limit", "ROOM_LIMIT") == "ROOM_LIMIT"
    assert denials.classify("Non-covered items per policy schedule", "NOT_COVERED_ITEMS") == "NON_COVERED"
    assert denials.classify("Co-pay 20% per policy terms", "PATIENT_SHARE") == "PATIENT_SHARE"


def test_assess_recoverable_has_action_and_estimate():
    a = denials.assess(78400, "MEDICAL_NECESSITY")
    assert a["recoverability"] == "recoverable"
    assert a["action"].startswith("Appeal")
    assert a["appeal_window_days"] == 30
    assert a["expected_recovery"] == int(round(78400 * 0.60))


def test_assess_contractual_recovers_nothing():
    a = denials.assess(5000, "ROOM_LIMIT")
    assert a["recoverability"] == "contractual"
    assert a["expected_recovery"] == 0
    assert not denials.is_recoverable("ROOM_LIMIT")


def test_describe_none_when_paid_in_full():
    assert denials.describe(0, "", "OTHER") is None
    assert denials.describe(None, "anything", "OTHER") is None


def test_describe_recovers_for_recoverable_reason():
    a = denials.describe(78400, "Investigation charges not justified", "OTHER")
    assert a["code"] == "MEDICAL_NECESSITY" and a["expected_recovery"] > 0
