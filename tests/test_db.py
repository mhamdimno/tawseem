"""Tests for the ANMG HIMS database layer."""
import sys
import tempfile
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "legacy_system" / "backend")]
import db
import sqlite3


def test_schema_creates_tables():
    """Verify the five app tables are created (sqlite_sequence is an internal SQLite table)."""
    with tempfile.TemporaryDirectory() as tmp:
        db.DB = Path(tmp) / "test.db"
        con = db.connect()
        tables = {r[0] for r in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        assert tables - {"sqlite_sequence"} == {"audit_log", "bill_items", "claims", "patients", "settlements"}


def test_round_trip_patient():
    with tempfile.TemporaryDirectory() as tmp:
        db.DB = Path(tmp) / "test.db"
        db.connect()
        db.run("INSERT INTO patients (uhid, name) VALUES (?, ?)", "ANM260100", "Nouf Al-Otaibi")
        result = db.rows("SELECT * FROM patients WHERE uhid = ?", "ANM260100")
        assert len(result) == 1
        assert result[0]["name"] == "Nouf Al-Otaibi"


def test_next_id():
    with tempfile.TemporaryDirectory() as tmp:
        db.DB = Path(tmp) / "test.db"
        db.connect()
        first = db.next_id("patients", "uhid", "ANM", 260100)
        assert first.startswith("ANM26")
        # Insert and get next
        db.run("INSERT INTO patients (uhid, name) VALUES (?, ?)", first, "Test Patient")
        second = db.next_id("patients", "uhid", "ANM", 260100)
        # Insert and get next - must be different
        db.run("INSERT INTO patients (uhid, name) VALUES (?, ?)", second, "Test Patient 2")
        third = db.next_id("patients", "uhid", "ANM", 260100)
        assert third != first and third != second


def test_heads_defined():
    assert len(db.HEADS) == 7
    assert "Room rent" in db.HEADS


def test_branches_defined():
    assert db.BRANCHES == ["Riyadh Main", "Jeddah", "Dammam"]


def test_save_settlement_is_audited():
    """Saving a settlement must leave an audit trail entry."""
    with tempfile.TemporaryDirectory() as tmp:
        db.DB = Path(tmp) / "test.db"
        db.connect()
        db.run("INSERT INTO patients (uhid, name, branch) VALUES (?, ?, ?)", "ANM260100", "Nouf Al-Otaibi", "Riyadh Main")
        db.run("INSERT INTO claims (claim_id, uhid, insurer, billed) VALUES (?, ?, ?, ?)",
               "ANM-1001", "ANM260100", "Bupa Arabia", 311600)
        db.save_settlement("ANM-1001", 233200, 78400, "Investigation charges not justified", "SAH-002", "2026-10-15 10:30")
        log = db.audit(10)
        assert len(log) == 1
        assert log[0]["actor"] == "SAH-002"
        assert log[0]["action"] == "settlement.saved"
        assert log[0]["claim_id"] == "ANM-1001"


def test_save_settlement():
    with tempfile.TemporaryDirectory() as tmp:
        db.DB = Path(tmp) / "test.db"
        db.connect()
        db.run("INSERT INTO patients (uhid, name) VALUES (?, ?)", "ANM260100", "Test Patient")
        db.run("INSERT INTO claims (claim_id, uhid, insurer, billed) VALUES (?, ?, ?, ?)",
               "ANM-1001", "ANM260100", "Bupa Arabia", 50000)
        db.save_settlement("ANM-1001", 45000, 5000, "Co-payment", "SAH-002", "2026-10-15 10:30")
        result = db.rows("SELECT * FROM settlements WHERE claim_id = ?", "ANM-1001")
        assert len(result) == 1
        assert result[0]["paid"] == 45000
        status = db.rows("SELECT status FROM claims WHERE claim_id = ?", "ANM-1001")
        assert status[0]["status"] == "SETTLEMENT ENTERED"


def test_add_bill():
    with tempfile.TemporaryDirectory() as tmp:
        db.DB = Path(tmp) / "test.db"
        db.connect()
        db.run("INSERT INTO patients (uhid, name) VALUES (?, ?)", "ANM260100", "Test Patient")
        db.run("INSERT INTO claims (claim_id, uhid, insurer, billed) VALUES (?, ?, ?, ?)",
               "ANM-1001", "ANM260100", "Bupa Arabia", 0)
        total = db.add_bill("ANM-1001", [
            {"head": "Room rent", "qty": 5, "rate": 3000, "amount": 15000},
            {"head": "Doctor fees", "qty": 1, "rate": 10000, "amount": 10000},
        ])
        assert total == 25000


# Run with: pytest tests/test_db.py -v
