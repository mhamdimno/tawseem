"""Sets up "last month" at Al Noor Medical Group: the HIMS database's 30 demo patients + claims with itemised
bills, and the settlements 6 Saudi payers e-mailed to the billing mailbox (letters, tables, PDFs, several
patients per e-mail).
Run: python demo/seed.py      (also resets the demo: run it before each demo session; patients staff added are kept)

Running example: Nouf Al-Otaibi, claim ANM-1001, payer Bupa Arabia — billed SAR 311,600, paid SAR 233,200,
deduction SAR 78,400 for "Investigation charges not justified" (a recoverable deduction).
"""
import random
import shutil
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "legacy_system" / "backend"), str(ROOT / "mail_portal" / "backend"),
                str(ROOT / "demo" / "insurers")]
import db  # noqa: E402  (the HIMS database)
import insurers  # noqa: E402
import policy  # noqa: E402  (the payers' policy terms: what each reason cuts)
import store  # noqa: E402  (the mail server's mailbox)

# A fixed seed, so every reseed gives the same 30 patients and amounts.
random.seed(7)
AST = timezone(timedelta(hours=3))  # Arabia Standard Time (UTC+3)
# The 30 demo patients (Saudi and expatriate).
NAMES = [
    "Nouf Al-Otaibi", "Khalid Al-Harbi", "Aisha Al-Zahrani", "Mohammed Al-Qahtani",
    "Sarah Al-Ghamdi", "Faisal Al-Mutairi", "Lamia Al-Shehri", "Majed Al-Dossari",
    "Hind Al-Rashid", "Abdullah Al-Fahad", "Nora Al-Ajmi", "Sultan Al-Otaibi",
    "Maha Al-Shammari", "Omar Al-Balawi", "Dana Al-Abdulkarim", "Hassan Al-Asiri",
    "Razan Al-Huqbani", "Turki Al-Anzi", "Manal Al-Harbi", "John Smith",
    "Samir Al-Malki", "Fatima Al-Juhani", "Yousef Al-Ahmad", "Huda Al-Tamimi",
    "Ahmed Al-Rajhi", "Laila Al-Bishi", "Nasser Al-Subaie", "Rania Al-Hazmi",
    "Ibrahim Al-Sharif", "Mona Al-Fifi"
]
# The department, consultant and diagnosis a patient can have.
CASES = [("Cardiology", "Dr. Abdullah Al-Qahtani", "Coronary Artery Disease"),
         ("Orthopedics", "Dr. Noura Al-Saud", "Knee Osteoarthritis"),
         ("General Surgery", "Dr. Fahad Al-Omari", "Cholelithiasis"),
         ("Internal Medicine", "Dr. Haya Al-Rashid", "Diabetes Type 2"),
         ("Obstetrics & Gynecology", "Dr. Layla Al-Faisal", "Pregnancy Care"),
         ("Pediatrics", "Dr. Mohammed Al-Shehri", "Bronchiolitis")]
NOUF = 0  # running example: Bupa Arabia claim ANM-1001, billed 311,600, paid 233,200 (deduction 78,400)
NOUF_BILL = [("Room rent", 5, 3000), ("Doctor & surgeon fees", 1, 32000), ("Investigations (lab, imaging)", 1, 78400),
             ("Medicines & pharmacy", 1, 24000), ("Consumables (gloves, masks, syringes)", 1, 6000),
             ("Implants", 1, 98200), ("OT & procedure charges", 1, 58000)]   # total 311,600
# Price range of implants for the departments that use them.
IMPLANTS = {"Cardiology": (4500, 9000), "Orthopedics": (6000, 12000), "Obstetrics & Gynecology": (0, 0)}


# Makes a realistic itemised bill. Example: [('Room rent', 5, 5000), ('Doctor & surgeon fees', 1, 60000), ...].
def make_bill(dept, insurer, room_above_limit):
    """A realistic itemised bill: (head, qty, rate) rows. Room rent is above the payer's limit only when asked."""
    r = lambda lo, hi: random.randrange(lo, hi, 100)  # noqa: E731
    limit = policy.ROOM_LIMIT[insurer]
    rate = limit + random.choice([500, 800, 1200]) if room_above_limit else random.randrange(limit // 2, limit + 1, 100)
    rows = [("Room rent", random.randint(2, 7), rate), ("Doctor & surgeon fees", 1, r(15000, 80000)),
            ("Investigations (lab, imaging)", 1, r(8000, 60000)), ("Medicines & pharmacy", 1, r(10000, 70000)),
            ("Consumables (gloves, masks, syringes)", 1, r(3000, 20000))]
    lo, hi = IMPLANTS.get(dept, (0, 0))
    if hi > lo:
        rows.append(("Implants", 1, r(lo, hi)))
    if dept != "Internal Medicine":
        rows.append(("OT & procedure charges", 1, r(20000, 90000)))
    return rows


# Deletes the 30 demo patients and their claims, bills and settlements (patients staff added stay).
def clear_demo_records():
    """Remove the demo's own patients and claims (ANM260100.., ANM-1001..). Patients staff added keep their records."""
    uhids, claim_ids = [f"ANM{260100 + i}" for i in range(len(NAMES))], [f"ANM-{1001 + i}" for i in range(len(NAMES))]
    for table, column, ids in [("settlements", "claim_id", claim_ids), ("bill_items", "claim_id", claim_ids),
                               ("claims", "claim_id", claim_ids), ("patients", "uhid", uhids)]:
        db.run(f"DELETE FROM {table} WHERE {column} IN ({', '.join('?' * len(ids))})", *ids)


# Resets the demo: refills the HIMS database and the billing mailbox.
def main():
    clear_demo_records()
    store.clear()
    insurers.SENT.unlink(missing_ok=True)
    shutil.rmtree(ROOT / "integration" / "tawseem" / "output", ignore_errors=True)  # forget Tawseem's last run
    results = ["FAIR_CUT"] * 5 + ["UNFAIR_CUT"] * 5 + ["PAID_FULL"] * 20
    random.shuffle(results)
    swap = results.index("UNFAIR_CUT")
    results[swap], results[NOUF] = results[NOUF], results[swap]

    claims = []
    for i, (name, result) in enumerate(zip(NAMES, results)):
        insurer = list(insurers.INSURERS)[i % 6]
        dept, doctor, diagnosis = CASES[0] if i == NOUF else random.choice(CASES)
        reason = policy.FAIR[i % 3] if result == "FAIR_CUT" else ""
        rows = NOUF_BILL if i == NOUF else make_bill(dept, insurer, reason == policy.FAIR[0])
        bill = [{"head": h, "qty": q, "rate": rate, "amount": q * rate} for h, q, rate in rows]
        if result == "UNFAIR_CUT":   # a recoverable reason that really applies to this bill
            reason = "Investigation charges not justified" if i == NOUF else random.choice(
                [x for x in policy.UNFAIR if policy.deduction(x, bill, insurer)])
        billed = sum(b["amount"] for b in bill)
        paid = billed - (policy.deduction(reason, bill, insurer) if reason else 0)
        admitted = date(2026, 11, 1 + i % 28)
        uhid, claim_id, branch = f"ANM{260100 + i}", f"ANM-{1001 + i}", db.BRANCHES[i % 3]

        # 1) The hospital's own records, in the HIMS database
        db.run("INSERT INTO patients VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", uhid, name, random.randint(24, 80),
               f"05{random.randint(10**7, 10**8 - 1)}", dept, doctor, diagnosis, admitted.isoformat(),
               (admitted + timedelta(days=random.randint(1, 7))).isoformat(), insurer,
               f"POL/{random.randint(10**7, 10**8 - 1)}", branch)
        db.run("INSERT INTO claims (claim_id, uhid, insurer, billed, submitted) VALUES (?, ?, ?, ?, ?)",
               claim_id, uhid, insurer, billed, (admitted + timedelta(days=8)).isoformat())
        db.add_bill(claim_id, bill)
        claims.append(SimpleNamespace(claim_id=claim_id, patient_name=name, insurer=insurer, amount_claimed=billed,
                                      admission_date=admitted.isoformat(), paid=paid, reason=reason))

    # 2) The payers' settlement e-mails, already sitting in the billing mailbox. Payers that batch send 3 claims
    #    per e-mail, the others one e-mail per claim.
    emails = 0
    for insurer, t in insurers.INSURERS.items():
        mine, size = [c for c in claims if c.insurer == insurer], 1 if t["batch"] == 1 else 3
        for k in range(0, len(mine), size):
            group = mine[k:k + size]
            when = datetime(2026, 12, 5 + int(group[0].claim_id[4:]) % 20, random.randint(9, 18), random.randint(0, 59),
                            tzinfo=AST)
            for c in group:
                c.paid_on = when.date().isoformat()
            msg, _ = insurers.settlement_email(group, when)
            store.deliver(msg.as_bytes())
            insurers.record_sent(group)
            emails += 1
    db.run("DELETE FROM audit_log")  # reseed = known state (in production an audit log is append-only)
    db.add_audit("SYSTEM", "demo.seeded", None, f"{len(NAMES)} patients/claims, {emails} payer e-mails")
    print(f"Seeded: {len(NAMES)} demo patients + claims in {db.DB.name}, {emails} e-mails from {len(insurers.INSURERS)} "
          "payers in the billing mailbox.")


# Runs main() when this file is started directly.
if __name__ == "__main__":
    main()
