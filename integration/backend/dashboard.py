"""NEW in the integrated HIMS: the Operations Dashboard API, the Denial worklist and the Audit trail.

Everything here is computed from the HIMS database with deterministic code (see integration/tawseem/denials.py).
No AI is involved at read time; the AI only produced the reason/amounts earlier, and a human still approves any
financial update through the Claim Reconciliation tab.

  GET /api/dashboard   KPIs across the three branches (claims, awaiting, deducted, recovery, review load, accuracy)
  GET /api/denials     the deduction/denial worklist: code, recoverability, recommended action, expected recovery
  GET /api/audit       the audit trail (who changed what, when)
"""

import json
import sys
from datetime import datetime
from pathlib import Path

from flask import Blueprint, jsonify

import db

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tawseem"))
import denials  # noqa: E402  (deterministic denial taxonomy, recoverability and recovery estimates)

# The last evaluation report (written by evaluation/run_eval.py), if it has been generated.
REPORT = Path(__file__).resolve().parents[2] / "evaluation" / "report.json"

# Deductions at or below this (SAR) are rounding, not a real deduction (mirrors rules.TOLERANCE).
TOLERANCE = 100

dashboard_api = Blueprint("dashboard", __name__)


# Parses a date or datetime string leniently; returns None when it cannot.
def _date(value):
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "")).date()
    except ValueError:
        return None


# The operations KPIs, computed from the claims register.
def compute_dashboard():
    """Returns a dict of KPIs plus per-branch and per-payer breakdowns."""
    rows = db.rows(db.CLAIMS)
    total = len(rows)
    settled = [r for r in rows if r["paid"] is not None]
    awaiting = [r for r in rows if r["status"] == "SUBMITTED"]
    auto = [r for r in rows if r["status"] == "AUTO-RECONCILED"]

    deductions, mismatch, disputed, contractual, recovery, review = [], 0, 0, 0, 0, 0
    by_branch, by_payer, denial_mix = {}, {}, {}
    gaps = []
    for r in rows:
        cut = int(r.get("deduction") or 0)
        billed = int(r.get("amount_claimed") or 0)
        paid = r.get("paid")
        if paid is not None and abs((int(paid) + cut) - billed) > 1:
            mismatch += 1
        if paid is not None:
            start, end = _date(r.get("submitted")), _date(r.get("entered_at"))
            if start and end:
                gaps.append((end - start).days)
        assessment = denials.describe(cut, r.get("reason"), "") if cut > TOLERANCE else None
        if assessment:
            deductions.append(cut)
            denial_mix[assessment["code"]] = denial_mix.get(assessment["code"], 0) + 1
            if assessment["recoverability"] in denials.RECOVERABLE:
                recovery += assessment["expected_recovery"]
                review += 1
        if r.get("result") == "UNFAIR_CUT":
            disputed += 1
        elif r.get("result") == "FAIR_CUT":
            contractual += 1
        for key, table in (("branch", by_branch), ("payer", by_payer)):
            name = (r.get("branch") if key == "branch" else r.get("insurer")) or "—"
            cell = table.setdefault(name, {"claims": 0, "billed": 0, "paid": 0, "deducted": 0, "recovery": 0})
            cell["claims"] += 1
            cell["billed"] += billed
            cell["paid"] += int(paid or 0) if paid is not None else 0
            cell["deducted"] += cut
            cell["recovery"] += assessment["expected_recovery"] if assessment else 0

    accuracy = None
    if REPORT.exists():
        try:
            accuracy = json.loads(REPORT.read_text()).get("metrics", {})
        except (ValueError, OSError):
            accuracy = None
    settled_n = len(settled)
    return {
        "total_claims": total,
        "awaiting_reconciliation": len(awaiting),
        "settled": settled_n,
        "auto_reconciled": len(auto),
        "deducted_claims": len(deductions),
        "total_deducted": sum(deductions),
        "mismatched": mismatch,
        "disputed": disputed,
        "contractual": contractual,
        "potential_recovery": recovery,
        "recoverable_claims": review,
        "human_review_rate": round(review / settled_n, 3) if settled_n else 0.0,
        "avg_reconciliation_days": round(sum(gaps) / len(gaps), 1) if gaps else None,
        "automation_accuracy": accuracy,
        "denial_mix": denial_mix,
        "by_branch": by_branch,
        "by_payer": by_payer,
        "updated_at": datetime.now().isoformat(timespec="seconds"),
    }


# The denial/deduction worklist: every deduction worth an action, richest first.
def compute_denials():
    """Returns the deduction worklist with code, recoverability, recommended action and expected recovery."""
    out = []
    for r in db.rows(db.CLAIMS):
        cut = int(r.get("deduction") or 0)
        assessment = denials.describe(cut, r.get("reason"), "")
        if not assessment:
            continue
        entered = _date(r.get("entered_at"))
        window = assessment["appeal_window_days"]
        deadline = None
        if entered and window:
            from datetime import timedelta
            deadline = (entered + timedelta(days=window)).isoformat()
        out.append({
            "claim_id": r["claim_id"], "patient_name": r["patient_name"], "branch": r.get("branch"),
            "payer": r.get("insurer"), "billed": r.get("amount_claimed"), "paid": r.get("paid"), "cut": cut,
            "reason": r.get("reason"), "result": r.get("result"), "code": assessment["code"],
            "label": assessment["label"], "recoverability": assessment["recoverability"],
            "action": assessment["action"], "expected_recovery": assessment["expected_recovery"],
            "appeal_deadline": deadline,
        })
    return sorted(out, key=lambda d: d["expected_recovery"], reverse=True)


@dashboard_api.get("/api/dashboard")  # type: ignore
def dashboard():
    return jsonify(compute_dashboard())


@dashboard_api.get("/api/denials")  # type: ignore
def denial_worklist():
    return jsonify(denials=compute_denials())


@dashboard_api.get("/api/audit")  # type: ignore
def audit_trail():
    return jsonify(audit=db.audit(200))
