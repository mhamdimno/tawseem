"""Denial Intelligence & Revenue Recovery — deterministic, no AI.

Tawseem's reader agent extracts the payer's free-text *reason* for a deduction and a coarse *category*
(see ai.py). This module turns that into a CHI-style denial code, decides whether the deduction is worth
chasing, recommends the next operational action, and estimates the recoverable amount.

Everything here is a rule (same input -> same output) so the revenue numbers are reproducible and auditable.
The recovery probabilities and the appeal window are DEMO HEURISTICS, not quoted regulations; they are
labelled as such in the UI and in docs/EVALUATION.md.

Import: `import denials` after putting integration/tawseem on sys.path.
"""
# Denial code -> (recoverability, recommended action, recovery probability, appeal window in days)
#   recoverability: 'recoverable' | 'partial' | 'possible' | 'review' | 'contractual'
POLICY = {
    "MEDICAL_NECESSITY": ("recoverable", "Appeal with a clinical-justification (medical-necessity) letter", 0.60, 30),
    "DOCUMENTATION": ("recoverable", "Resubmit the claim with the missing documents", 0.80, 30),
    "CODING": ("recoverable", "Correct the ICD-10-AM / procedure coding and resubmit", 0.70, 30),
    "IMPLANT": ("possible", "Provide the implant invoice and approved-list evidence", 0.50, 30),
    "TARIFF": ("partial", "Request re-adjudication at the CHI tariff schedule", 0.40, 30),
    "PRIOR_AUTH": ("possible", "Request retrospective authorization from the payer", 0.30, 30),
    "ELIGIBILITY": ("review", "Verify eligibility / coverage with the payer", 0.20, 30),
    "OTHER": ("review", "Manual review by the revenue-cycle team", 0.30, 30),
    "ROOM_LIMIT": ("contractual", "No action: policy-backed room-rate limit", 0.00, None),
    "NON_COVERED": ("contractual", "No action: item excluded by the policy schedule", 0.00, None),
    "PATIENT_SHARE": ("contractual", "No action: patient co-pay", 0.00, None),
}
# The recoverability values that mean "there is money to chase".
RECOVERABLE = {"recoverable", "partial", "possible"}

# Human-readable labels for the denial codes.
LABELS = {
    "MEDICAL_NECESSITY": "Medical necessity disputed",
    "DOCUMENTATION": "Documentation incomplete",
    "CODING": "Coding / ICD-10-AM issue",
    "IMPLANT": "Implant not on approved list",
    "TARIFF": "Charges above CHI tariff",
    "PRIOR_AUTH": "No prior authorization",
    "ELIGIBILITY": "Eligibility / coverage",
    "OTHER": "Other / needs review",
    "ROOM_LIMIT": "Room rate above policy limit",
    "NON_COVERED": "Non-covered item",
    "PATIENT_SHARE": "Patient co-pay",
}

# Keyword -> denial code. Checked in order against the payer's written reason.
KEYWORDS = [
    ("investigation", "MEDICAL_NECESSITY"), ("medically", "MEDICAL_NECESSITY"), ("not justified", "MEDICAL_NECESSITY"),
    ("tariff", "TARIFF"), ("excess charge", "TARIFF"),
    ("prior authorization", "PRIOR_AUTH"), ("pre-auth", "PRIOR_AUTH"), ("preauth", "PRIOR_AUTH"),
    ("authorization", "PRIOR_AUTH"),
    ("document", "DOCUMENTATION"),
    ("implant", "IMPLANT"),
    ("room", "ROOM_LIMIT"),
    ("non-covered", "NON_COVERED"), ("non payable", "NON_COVERED"), ("non-payable", "NON_COVERED"),
    ("consumable", "NON_COVERED"),
    ("co-pay", "PATIENT_SHARE"), ("copay", "PATIENT_SHARE"), ("patient share", "PATIENT_SHARE"),
    ("eligib", "ELIGIBILITY"),
    ("coding", "CODING"), ("icd", "CODING"),
]
# Fallback code from the reader's coarse category.
BY_CATEGORY = {"ROOM_LIMIT": "ROOM_LIMIT", "NOT_COVERED_ITEMS": "NON_COVERED", "PATIENT_SHARE": "PATIENT_SHARE"}


# Turns the payer's reason text + category into a denial code.
def classify(reason, category=""):
    """Example: ('Investigation charges not justified', 'OTHER') -> 'MEDICAL_NECESSITY'."""
    text = (reason or "").lower()
    for kw, code in KEYWORDS:
        if kw in text:
            return code
    return BY_CATEGORY.get(category, "OTHER")


# Works out the recoverability, the next action, the appeal window and the expected recovery for a deduction.
def assess(cut, code):
    """One deduction of `cut` SAR with denial `code` -> a dict describing what to do and what it may recover."""
    recoverability, action, rate, window = POLICY.get(code, POLICY["OTHER"])
    return {
        "code": code,
        "label": LABELS.get(code, code),
        "recoverability": recoverability,
        "action": action,
        "appeal_window_days": window,
        "expected_recovery": int(round(max(0, cut) * rate)),
    }


# One call the pipeline/dashboard uses: describe a deduction, or None when there is nothing to chase.
def describe(cut, reason, category=""):
    """A deduction worth looking at -> its denial assessment; None when paid in full / below tolerance."""
    if not cut or cut <= 0:
        return None
    return assess(cut, classify(reason, category))


# True when the denial is worth an operational action (as opposed to a policy-backed contractual deduction).
def is_recoverable(code):
    return POLICY.get(code, POLICY["OTHER"])[0] in RECOVERABLE
