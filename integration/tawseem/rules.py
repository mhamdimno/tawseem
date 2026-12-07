"""Rules part of Tawseem: plain code for everything with a clear answer. No AI in this file.

Same input -> same answer, every time, and the finance team can read every rule. All amounts are in SAR.
"""
import re
from difflib import SequenceMatcher

# A deduction of up to SAR 100 is rounding, not a real deduction.
TOLERANCE = 100
# The categories the policy allows: a contractual deduction, no appeal needed.
FAIR = {"ROOM_LIMIT", "NOT_COVERED_ITEMS", "PATIENT_SHARE"}


# Lower-cases a name and replaces punctuation (dots, hyphens) with spaces, so "Al-Otaibi" == "Al Otaibi".
def _tokens(name):
    return re.sub(r"[^a-z ]", " ", (name or "").lower()).split()


# Scores from 0 to 1 how alike two names are. Example: 'Nouf Al Otaibe' vs 'Nouf Al-Otaibi' -> high.
def similar(a, b):
    """0..1: how alike two names are. Handles Saudi name spelling: hyphens, spacing, initials ('N. Al-Otaibi')."""
    x, y = _tokens(a), _tokens(b)
    if x and y and x[-1] == y[-1] and x[0][0] == y[0][0]:
        return 1.0
    return SequenceMatcher(None, " ".join(sorted(x)), " ".join(sorted(y))).ratio()


# Finds which HIMS claim a settlement belongs to: by claim number, else by billed amount + similar name.
def find_claim(letter, claims):
    """Which HIMS claim is this letter about? Returns (row index, how) or (None, '').
    1st: the claim number, if the letter prints one. 2nd: same billed amount + a similar patient name."""
    idx, how, _ = find_claim_detail(letter, claims)
    return idx, how


# Same as find_claim but also returns the match confidence (1.0 for a claim-number hit, the name score otherwise).
def find_claim_detail(letter, claims):
    """Returns (row index, how, confidence). confidence is 1.0 when matched on the claim number."""
    if letter.claim_no:
        hit = claims.index[claims.claim_id.str.endswith(letter.claim_no)]
        if len(hit):
            return hit[0], "claim number", 1.0
    pool = claims[claims.amount_claimed == letter.billed]
    scores = {i: similar(pool.at[i, "patient_name"], letter.patient_name) for i in pool.index}
    best = max(scores, key=scores.get, default=None)
    if best is not None and scores[best] >= 0.8:
        return best, "name + amount", round(float(scores[best]), 2)
    return None, "", 0.0


# Labels a settlement. Example: a SAR 78,400 deduction for 'OTHER' -> UNFAIR_CUT; no deduction -> PAID_FULL.
def decide(cut, category):
    """Paid in full, a fair (contractual) deduction, or an unfair deduction (worth challenging)."""
    if cut <= TOLERANCE:
        return "PAID_FULL"
    return "FAIR_CUT" if category in FAIR else "UNFAIR_CUT"
