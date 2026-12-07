"""Al Noor Medical Group HIMS database (SQLite file hms.db): patients, insurance claims with their itemised bills,
settlements typed in by staff or posted by Tawseem, and an audit log of every financial change.
One database, used by the original HIMS and the integrated HIMS, just like one hospital database: it lives in
database/ at the project root, so both variants read and write the same file.
"""
import sqlite3
from datetime import datetime
from pathlib import Path

# Where the database file lives: database/hms.db at the project root.
DB = Path(__file__).resolve().parents[2] / "database" / "hms.db"

# The five tables: patients, claims, bill_items, settlements and audit_log.
SCHEMA = """
CREATE TABLE IF NOT EXISTS patients (
  uhid TEXT PRIMARY KEY, name TEXT NOT NULL, age INTEGER, phone TEXT, dept TEXT, doctor TEXT,
  diagnosis TEXT, admitted TEXT, discharged TEXT, insurer TEXT, policy TEXT, branch TEXT);
CREATE TABLE IF NOT EXISTS claims (
  claim_id TEXT PRIMARY KEY, uhid TEXT NOT NULL REFERENCES patients(uhid), insurer TEXT NOT NULL,
  billed INTEGER NOT NULL, submitted TEXT, status TEXT NOT NULL DEFAULT 'SUBMITTED');
CREATE TABLE IF NOT EXISTS bill_items (
  claim_id TEXT NOT NULL REFERENCES claims(claim_id), head TEXT NOT NULL, qty INTEGER, rate INTEGER, amount INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS settlements (
  claim_id TEXT PRIMARY KEY REFERENCES claims(claim_id), paid INTEGER, deduction INTEGER, reason TEXT,
  entered_by TEXT, entered_at TEXT, result TEXT, letter TEXT, appeal TEXT);
CREATE TABLE IF NOT EXISTS audit_log (
  id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT, actor TEXT, action TEXT, claim_id TEXT, detail TEXT);
"""

# The standard lines of a hospital bill.
HEADS = ["Room rent", "Doctor & surgeon fees", "Investigations (lab, imaging)", "Medicines & pharmacy",
         "Consumables (gloves, masks, syringes)", "Implants", "OT & procedure charges"]

# The network's three branches (used across the Operations Dashboard).
BRANCHES = ["Riyadh Main", "Jeddah", "Dammam"]

# The query that gives one row per claim, joined with its patient and its settlement.
CLAIMS = """SELECT c.claim_id, c.uhid, p.name AS patient_name, p.branch, c.insurer, p.admitted AS admission_date,
  c.billed AS amount_claimed, c.status, c.submitted, s.paid, s.deduction, s.reason, s.entered_by, s.entered_at,
  s.result, s.letter, s.appeal
  FROM claims c JOIN patients p USING (uhid) LEFT JOIN settlements s USING (claim_id)"""


# Opens the database (creates the file and tables the first time).
def connect():
    DB.parent.mkdir(exist_ok=True)  # database/ is not in git: create it on first use
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    return con


# Runs a SELECT and returns the rows as dicts. Example: rows('SELECT * FROM claims') -> [{'claim_id': 'ANM-1001', ...}].
def rows(sql, *args):
    with connect() as con:
        return [dict(r) for r in con.execute(sql, args)]


# Runs an INSERT, UPDATE or DELETE.
def run(sql, *args):
    with connect() as con:
        con.execute(sql, args)


# Works out the next free id. Example: highest claim is ANM-1030 -> returns 'ANM-1031'.
def next_id(table, column, prefix, start):
    """Next free id, e.g. ANM-1031 or ANM260130: one past the highest id so far (never reuses an id)."""
    top = rows(f"SELECT MAX(CAST(SUBSTR({column}, ?) AS INTEGER)) AS n FROM {table}", len(prefix) + 1)[0]["n"]
    return f"{prefix}{max(start, (top or 0) + 1)}"


# Writes one entry to the audit trail (who did what to which claim, and when).
def add_audit(actor, action, claim_id=None, detail=None, at=None):
    """Append an audit entry. Example: add_audit('SAH-002', 'settlement.posted', 'ANM-1001', 'paid 233200')."""
    run("INSERT INTO audit_log (at, actor, action, claim_id, detail) VALUES (?, ?, ?, ?, ?)",
        at or datetime.now().isoformat(timespec="seconds"), actor, action, claim_id, detail)


# The most recent audit entries, newest first.
def audit(limit=100):
    return rows("SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", limit)


# Saves what the insurer paid for a claim and marks the claim 'SETTLEMENT ENTERED'. Records an audit entry.
def save_settlement(claim_id, paid, deduction, reason, entered_by, at, result=None, letter=None, appeal=None):
    """Insert or replace the settlement of one claim, update the claim's status, and audit it."""
    run("INSERT OR REPLACE INTO settlements VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        claim_id, paid, deduction, reason, entered_by, at, result, letter, appeal)
    run("UPDATE claims SET status = 'SETTLEMENT ENTERED' WHERE claim_id = ?", claim_id)
    add_audit(entered_by, "settlement.saved", claim_id, f"paid={paid} deduction={deduction}", at)


# Saves a claim's itemised bill lines and returns the bill total.
def add_bill(claim_id, items):
    """Save a claim's itemised bill: items = [{head, qty, rate, amount}]. Returns the total."""
    for i in items:
        run("INSERT INTO bill_items VALUES (?, ?, ?, ?, ?)", claim_id, i["head"], i.get("qty") or 1,
            i.get("rate") or i["amount"], int(i["amount"]))
    return sum(int(i["amount"]) for i in items)
