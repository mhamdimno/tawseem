"""Multi-claim PDFs: one settlement document that covers several patients at once (built on documents.py).
Tawuniya: a remittance note, one table row per patient. Al Rajhi Takaful: a statement with a small table for each patient."""
from documents import finish, sar, letterhead, para, split_name, table


# Tawuniya's short patient name. Example: 'Nouf Al-Otaibi' -> 'Nouf A.'.
def member(name):
    """Tawuniya's way of writing a member: first name + surname initial ("Nouf A."), or the name if it is one word."""
    first, last = split_name(name)
    return f"{first} {last[0]}." if last else first


# Tawuniya's PDF remittance note: one table row per patient.
def tawuniya(cs):
    dark_green = (0, 100, 60)
    pdf = letterhead("Tawuniya - The Company for Cooperative Insurance", dark_green,
                     ["King Fahd Road, Riyadh 12345, Saudi Arabia",
                      "CHI Reg. No. SA-162 | remittance@tawuniya.sa"], f"TW-RN-{cs[0].claim_id[4:]}-{len(cs)}",
                     cs[0].paid_on)
    para(pdf, "REMITTANCE NOTE", bold=True)
    para(pdf, f"Provider ID: PRV-ANM-001. Payment details for the {len(cs)} claims below. Amounts in SAR.")
    rows = [[member(c.patient_name), f"ANM/{c.claim_id}", sar(c.amount_claimed),
             sar(c.amount_claimed - c.paid), sar(c.paid), c.reason or "Nil"] for c in cs]
    table(pdf, [["Member", "Hosp. Ref", "Gross", "Disallowed", "Net Paid", "Remarks"]] + rows,
          (28, 30, 22, 22, 22, 56), (240, 225, 228))
    return finish(pdf, "Tawuniya - The Company for Cooperative Insurance", "Provider Payments", dark_green)


# Al Rajhi Takaful's PDF statement: a small table for each patient.
def alrajhi(cs):
    dark_blue = (0, 51, 102)
    pdf = letterhead("Al Rajhi Takaful", dark_blue, ["Al Olaya District, Riyadh 12221, Saudi Arabia",
                     "CHI Reg. No. SA-177 | hospital.desk@alrajhi-takaful.sa"], f"ART/STMT/{cs[0].paid_on}", cs[0].paid_on)
    para(pdf, "CLAIM SETTLEMENT STATEMENT", bold=True)
    for n, c in enumerate(cs, 1):
        para(pdf, f"{n}. Insured: {c.patient_name.title()}   |   Hospital bill ref: {c.claim_id}", bold=True, gap=1)
        table(pdf, [["Claimed", "Admissible", "Non-admissible", "Remarks"],
                    [f"SAR {sar(c.amount_claimed)}", f"SAR {sar(c.paid)}", f"SAR {sar(c.amount_claimed - c.paid)}",
                     c.reason or "Fully admissible"]], (35, 35, 35, 75), (232, 224, 242))
    para(pdf, "Admissible amounts are released by bank transfer to the account registered with us.")
    return finish(pdf, "Al Rajhi Takaful", "Hospital Claims Cell", dark_blue)
