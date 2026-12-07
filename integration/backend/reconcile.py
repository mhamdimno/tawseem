"""NEW in the integrated HIMS: the Claim Reconciliation tab's API. Everything else in this HIMS is the original code.
It runs Tawseem (integration/tawseem/: fetch new e-mails, AI reads them, rules decide, denials assess recovery), then
writes the results into the HIMS database when staff press Post.

  POST /api/reconcile        fetch only NEW e-mails from the billing mailbox, read + match them (Tawseem pipeline)
  POST /api/reconcile/post   write the results into claims still SUBMITTED (status AUTO-RECONCILED);
                             claims already settled (by hand or earlier) are never overwritten
  GET  /letters/<file>       the original e-mail / PDF a result was read from
Incremental and idempotent: tawseem/output/processed.json remembers which e-mails are done; results.csv keeps every
result. Post is safe to run twice: it only writes claims whose status is still SUBMITTED.
"""

import json
import os
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
from flask import Blueprint, jsonify, send_from_directory

import db  # the HIMS database helpers (unchanged)

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tawseem"))
os.environ.setdefault("HMS_URL", f"http://localhost:{os.getenv('PORT', '8061')}")


import connectors  # noqa: E402  (Tawseem: read-only links to the HIMS export and the mailbox API)
import pipeline  # noqa: E402  (Tawseem: AI reads, rules decide)

# Where Tawseem keeps its copies of e-mails, its list of processed e-mails, and its results.
INBOX, PROCESSED, RESULTS = pipeline.OUT / "inbox", pipeline.OUT / "processed.json", pipeline.OUT / "results.csv"
# Result codes -> the words shown in the tab. Example: 'UNFAIR_CUT' -> 'Unfair deduction'.
RESULT = {"PAID_FULL": "Paid in full", "FAIR_CUT": "Contractual deduction", "UNFAIR_CUT": "Recoverable deduction"}
# Results that carry a settlement amount, so they are the ones Post writes into the HIMS.
POSTABLE = {"PAID_FULL", "FAIR_CUT", "UNFAIR_CUT"}

# The tab's endpoints, added to the HIMS app in app.py (app.register_blueprint).
reconcile_api = Blueprint("reconcile", __name__)


# Turns a results table into a list of dicts for JSON; empty cells become null.
def as_rows(df):
    """Results as a list of dicts (empty cells become null)."""
    return df.astype(object).where(df.notna(), None).to_dict("records")


# Reads the new payer e-mails with AI and matches them to claims. Nothing is saved to HIMS yet.
@reconcile_api.post("/api/reconcile")  # type: ignore
def reconcile():
    done = json.loads(PROCESSED.read_text()) if PROCESSED.exists() else {}   # e-mail id -> {file, at}
    previous = pd.read_csv(RESULTS) if RESULTS.exists() else None
    log = []
    try:
        emails = connectors.fetch_emails(INBOX, skip=done)                    # only e-mails not processed yet
        df, handled = pipeline.run(emails, log=log.append, previous=previous)
    except OSError as e:  # the mail server is not running
        return jsonify(error=f"Can't reach the billing mailbox ({e}). Start everything with: python start_integration.py"), 503
    except Exception as e:  # e.g. no AI key: show a readable error instead of a crash page
        return jsonify(error=str(e)), 500
    already, now = len(done), datetime.now().isoformat(timespec="minutes")
    done.update({e["id"]: {"file": e["file"], "at": now} for e in emails if e["file"] in handled})
    PROCESSED.write_text(json.dumps(done, indent=1))
    return jsonify(log=log, letters=len(emails), already=already, filled=int(df.new.sum()),
                   pending=len(emails) - len(handled), rows=as_rows(df))


# Writes the results into the HIMS: each matched claim still SUBMITTED gets its paid amount, deduction, reason and
# result (status AUTO-RECONCILED). Claims settled by hand or earlier runs are never overwritten. Idempotent + audited.
@reconcile_api.post("/api/reconcile/post")  # type: ignore
def post():
    if not RESULTS.exists():
        return jsonify(posted=0, skipped=0)
    posted = skipped = 0
    for r in pd.read_csv(RESULTS).to_dict("records"):
        if pd.isna(r.get("paid")) or r.get("result") not in POSTABLE:
            continue                                          # no settlement to post (e.g. no letter read yet)
        found = db.rows("SELECT status FROM claims WHERE claim_id = ?", r["claim_id"])
        if not found or found[0]["status"] != "SUBMITTED":    # already settled, by hand or earlier: keep it
            skipped += 1
            continue
        db.run("INSERT OR REPLACE INTO settlements VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
               r["claim_id"], int(r["paid"]), int(r["cut"]), r.get("reason"), "TAWSEEM",
               datetime.now().isoformat(timespec="minutes"), r.get("result"), r.get("letter_file"),
               None if pd.isna(r.get("appeal_letter")) else r["appeal_letter"])
        db.run("UPDATE claims SET status = 'AUTO-RECONCILED' WHERE claim_id = ?", r["claim_id"])
        db.add_audit("TAWSEEM", "settlement.posted", r["claim_id"],
                     f"result={r.get('result')} paid={int(r['paid'])} deduction={int(r['cut'])}")
        posted += 1
    return jsonify(posted=posted, skipped=skipped)


# Serves the original e-mail / PDF a result was read from, so staff can check it (safe: only files in inbox/).
@reconcile_api.get("/letters/<path:file>")  # type: ignore
def letter(file):
    return send_from_directory(INBOX, file)
