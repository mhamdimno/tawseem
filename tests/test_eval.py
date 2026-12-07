"""Tests that the evaluation harness runs and its deterministic metrics are sane."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "evaluation"))
import run_eval  # noqa: E402


def test_evaluation_runs_and_is_sane():
    report = run_eval.run(n=120, write=False)
    m = report["metrics"]
    assert m["dataset_size"] == 120
    assert m["financial_correctness"] == 1.0
    assert m["classification_accuracy"] == 1.0          # deterministic rules match ground truth by construction
    assert m["denial_accuracy"] >= 0.9
    assert m["matching_accuracy"] > 0.8
    assert 0.0 <= m["human_review_rate"] <= 1.0
    assert m["potential_recovery_sar"] > 0


def test_evaluation_is_deterministic():
    a = run_eval.run(n=40, write=False)["metrics"]
    b = run_eval.run(n=40, write=False)["metrics"]
    # Timing differs between runs; every other metric must be identical.
    a.pop("processing_time_ms")
    a.pop("ms_per_claim")
    b.pop("processing_time_ms")
    b.pop("ms_per_claim")
    assert a == b
