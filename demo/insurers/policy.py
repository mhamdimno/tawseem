"""The payers' policy terms (the payer's side, not the hospital's): room-rent limits, co-pay, and how much each
reason for a cut takes off a claim's itemised bill. Used by the Insurer Desk (to suggest the deduction while the
payer reviews the bill) and by seed.py (so last month's planted cuts match real lines of each bill).
"""
# Reasons for a cut that the policy allows (contractual).
FAIR = ["Room rate above policy class limit", "Non-covered items per policy schedule", "Co-pay 20% per policy terms"]
# Reasons for a cut that is worth challenging (recoverable).
UNFAIR = ["Investigation charges not justified", "Charges exceed CHI tariff schedule",
          "Prior authorization not obtained", "Required documentation incomplete",
          "Implant not on approved list"]
# The most room rent each payer pays per day, in SAR.
ROOM_LIMIT = {"Bupa Arabia": 1200, "Tawuniya": 1000, "MedGulf": 1500,  # SAR per day
              "Walaa": 800, "Arabian Shield": 1000, "Al Rajhi Takaful": 1200}
# The patient's own share of the bill: 20% (SAR 20-50 per visit copay).
CO_PAY = 0.20
HEAD = {  # reason -> the bill head it cuts
    "Room rate above policy class limit": "Room rent",
    "Non-covered items per policy schedule": "Consumables (gloves, masks, syringes)",
    "Investigation charges not justified": "Investigations (lab, imaging)",
    "Charges exceed CHI tariff schedule": "Doctor & surgeon fees",
    "Prior authorization not obtained": "OT & procedure charges",
    "Required documentation incomplete": "Medicines & pharmacy",
    "Implant not on approved list": "Implants",
}


# SAR a reason takes off a bill. Example: 'Investigation charges not justified' on a bill with SAR 78,400 of tests -> 78400.
def deduction(reason, bill, insurer):
    """SAR that `reason` takes off the bill ([{head, qty, rate, amount}]), rounded to SAR 100."""
    line = [b for b in bill if b["head"] == HEAD.get(reason)]
    if reason == "Room rate above policy class limit":   # only the part of the daily rate above the limit
        cut = sum(b["qty"] * max(0, b["rate"] - ROOM_LIMIT[insurer]) for b in line)
    elif reason == "Co-pay 20% per policy terms":     # the patient's share of the whole bill
        cut = CO_PAY * sum(b["amount"] for b in bill)
    elif reason == "Charges exceed CHI tariff schedule":  # fees above the CHI tariff: about 30% of them
        cut = 0.3 * sum(b["amount"] for b in line)
    else:                                          # the whole line is disallowed
        cut = sum(b["amount"] for b in line)
    return int(round(cut, -2))
