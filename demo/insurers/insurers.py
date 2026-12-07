"""The payers' side (outside the hospital): 6 Saudi payers, each e-mailing its settlements in its own way.
Used by seed.py (last month's e-mails) and the demo Insurer Desk (new e-mails, sent by real SMTP).
Each write function takes the claims for ONE e-mail and returns (subject, body text, body HTML or None, PDF files).
"""
import json
import random
from email.message import EmailMessage
from email.utils import format_datetime
from pathlib import Path

import documents
import statements
from documents import sar, split_name

# The hospital's billing mailbox, where every settlement is sent.
MAILBOX = "billing@alnoor-medical.sa"
SENT = Path(__file__).resolve().parent / "sent.json"   # the payers' own record: claim_id -> day its settlement was e-mailed


# The short note e-mailed with a PDF. Example: cover('Bupa Arabia') -> 'السادة / ... Regards, Bupa Arabia'.
def cover(company):
    return f"السادة / \n\nPlease find attached the settlement details for your hospital.\n\nRegards,\n{company}"


# Gives a PDF a random file name. Example: pdf('bupa_letter', data) -> [('bupa_letter_48213.pdf', data)].
def pdf(prefix, data):
    return [(f"{prefix}_{random.randint(10000, 99999)}.pdf", data)]


# Bupa Arabia's e-mail: a PDF letter with a cover note, one claim.
def bupa(cs):
    c = cs[0]
    return (f"Claim settlement - {c.claim_id.replace('-', '')}", cover("Bupa Arabia Claims"), None,
            pdf("bupa_letter", documents.bupa(c)))


# Arabian Shield's e-mail: a PDF letter, no claim number, patient name variations.
def arabianshield(cs):
    return "Settlement advice", cover("Arabian Shield Claims"), None, pdf("arabianshield_letter", documents.arabianshield(cs[0]))


# Tawuniya's e-mail: a PDF remittance note with a row for each patient.
def tawuniya(cs):
    return "Remittance note", cover("Tawuniya Remittances"), None, pdf("tawuniya_remittance", statements.tawuniya(cs))


# Al Rajhi Takaful's e-mail: a PDF statement with a small table for each patient.
def alrajhi(cs):
    return (f"Settlement statement ({len(cs)} claims)", cover("Al Rajhi Takaful Claims"), None,
            pdf("alrajhi_statement", statements.alrajhi(cs)))


# MedGulf's e-mail: the letter is typed in the body, no attachment.
def medgulf(cs):  # no attachment: the letter IS the e-mail. Patient as initial + surname, no hospital claim number.
    c = cs[0]
    first, last = split_name(c.patient_name)
    text = (f"Dear Billing Team,\n\nGreetings from MedGulf (Mediterranean & Gulf Insurance).\n\nThis is to inform you that the "
            f"hospitalisation claim of {f'{first[0]}. {last}' if last else first} (admitted {c.admission_date}), our ref MG/CL/{c.claim_id[4:]}77, "
            f"has been processed.\n\n  Amount claimed by hospital : SAR {sar(c.amount_claimed)}.00\n"
            f"  Amount settled             : SAR {sar(c.paid)}.00\n"
            f"  Remarks                    : {c.reason or 'Settled in full'}\n\nPayment will reach your account by "
            "bank transfer within 3 working days.\n\nWarm regards,\nSettlements Desk\nMedGulf Insurance Co.")
    return f"Claim processed - ref MG/CL/{c.claim_id[4:]}77", text, None, []


# Walaa's e-mail: a table in the body with one row per patient.
def walaa(cs):  # no attachment: one e-mail, a table in the body with one row per patient
    head = ["Sr", "Patient", "Bill No", "Bill Amt", "Approved", "Short-paid reason"]
    rows = [[n, c.patient_name.upper(), c.claim_id.replace("-", "/"), sar(c.amount_claimed), sar(c.paid),
             c.reason or "-"] for n, c in enumerate(cs, 1)]
    text = "Dear Team,\n\nSettlement summary for this week:\n\n" + "\n".join(
        " | ".join(str(v) for v in r) for r in [head] + rows) + "\n\nRegards,\nWalaa Cooperative Insurance - Provider Cell"
    cells = lambda r, tag: "".join(f'<{tag} style="border:1px solid #999;padding:4px 8px">{v}</{tag}>' for v in r)
    html = (f'<p>Dear Team,</p><p>Settlement summary for this week:</p><table style="border-collapse:collapse;'
            f'font:13px Arial"><tr style="background:#FDE68A">{cells(head, "th")}</tr>'
            + "".join(f"<tr>{cells(r, 'td')}</tr>" for r in rows) + "</table><p>Regards,<br>Walaa Cooperative Insurance - Provider Cell</p>")
    return f"Weekly settlement summary - {len(cs)} claims", text, html, []


# The 6 Saudi payers and how each one sends its settlements.
INSURERS = {  # name -> desk login, e-mail sender, max claims in one e-mail, template, what the hospital receives
    "Bupa Arabia": dict(login="bupa", sender="Bupa Arabia Claims <claims@bupaarabia.sa>",
                        batch=1, write=bupa, format="PDF letter with a details box, one claim per e-mail"),
    "Tawuniya": dict(login="tawuniya", sender="Tawuniya Remittances <remittance@tawuniya.sa>",
                     batch=4, write=tawuniya, format="PDF remittance note: one table row per patient, several claims"),
    "MedGulf": dict(login="medgulf", sender="MedGulf Settlements <settlements@medgulf.sa>",
                    batch=1, write=medgulf, format="Letter typed in the e-mail body, no attachment, no claim number"),
    "Walaa": dict(login="walaa", sender="Walaa Provider Cell <provider.cell@walaa.sa>",
                  batch=4, write=walaa, format="Table in the e-mail body, one row per patient, several claims"),
    "Arabian Shield": dict(login="arabianshield", sender="Arabian Shield Claims <noreply@arabianshield.sa>",
                           batch=1, write=arabianshield, format="PDF typed letter, no claim number, name variations"),
    "Al Rajhi Takaful": dict(login="alrajhi", sender="Al Rajhi Claims Cell <hospital.desk@alrajhi-takaful.sa>",
                             batch=4, write=alrajhi, format="PDF statement: a small table for each patient, several claims"),
}


# Which claims the payers have already e-mailed a settlement for. Example: {'ANM-1001': '2026-10-15'}.
def reviewed():
    """The claims the insurers have reviewed and e-mailed a settlement for: {claim_id: day e-mailed}."""
    return json.loads(SENT.read_text()) if SENT.exists() else {}


# Remembers that these claims' settlements were e-mailed.
def record_sent(cs):
    """Remember that the settlement of these claims (see settlement_email) was e-mailed."""
    SENT.write_text(json.dumps({**reviewed(), **{c.claim_id: c.paid_on for c in cs}}, indent=1))


# Builds the real e-mail (and its PDFs) for the given claims in the insurer's own format.
def settlement_email(cs, when):
    """cs = the claims for one e-mail (same insurer), each with: claim_id, patient_name, insurer, admission_date,
    amount_claimed, paid, reason, paid_on. Returns (the e-mail message, [(PDF file name, PDF bytes)])."""
    t = INSURERS[cs[0].insurer]
    subject, text, html, files = t["write"](cs)
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Date"], msg["Subject"] = t["sender"], MAILBOX, format_datetime(when), subject
    msg.set_content(text)
    if html:
        msg.add_alternative(html, subtype="html")
    for name, data in files:
        msg.add_attachment(data, maintype="application", subtype="pdf", filename=name)
    return msg, files
