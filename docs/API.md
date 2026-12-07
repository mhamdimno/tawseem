# API — ANMG HIMS (FDE version)

The HIMS exposes a small JSON API over HTTP on port **8061**. The pages use it, and so does Tawseem; the payer
desk and the AI module read the CSV exports. No authentication in the demo (see `SECURITY.md`).

## Patients & claims (unchanged from the legacy HIMS)

| Method & path | What it does |
|---|---|
| `GET /api/patients` | every patient (with their claim id) — join of `patients` + `claims` |
| `POST /api/patients` | register a patient; an insured patient also gets a `SUBMITTED` claim with an itemised bill |
| `GET /api/claims` | every claim with its patient and settlement (the `CLAIMS` view) |
| `GET /api/claims/<claim_id>` | one claim + its patient + its itemised bill |
| `POST /api/claims/<claim_id>/settlement` | save a settlement typed by a clerk (audited as `SAH-002`) |
| `GET /export/claims.csv` | read-only CSV of all claims (the "Export to Excel" surface used by Tawseem/desk) |
| `GET /export/bill_items.csv` | read-only CSV of every claim's bill lines |

`POST /api/patients` body (example):

```json
{"name": "Nouf Al-Otaibi", "age": 41, "phone": "0512345678", "dept": "Cardiology",
 "branch": "Riyadh Main", "diagnosis": "Coronary Artery Disease", "admitted": "2026-11-01",
 "discharged": "2026-11-06", "insurer": "Bupa Arabia", "policy": "POL/1234567",
 "bill": [{"head": "Room rent", "qty": 5, "rate": 3000, "amount": 15000}]}
```

## Tawseem (the FDE additions)

| Method & path | What it does |
|---|---|
| `POST /api/reconcile` | fetch only **new** payer e-mails, have the AI read + match them, return the results (nothing is written) |
| `POST /api/reconcile/post` | **human approval**: write results into claims still `SUBMITTED` (status `AUTO-RECONCILED`); never overwrites; audited as `TAWSEEM` |
| `GET /letters/<file>` | the original e-mail / PDF a result was read from (served from `tawseem/output/inbox/`) |
| `GET /api/dashboard` | KPIs: totals, awaiting, deducted, disputed/contractual, potential recovery, avg reconciliation days, human-review rate, automation accuracy, by-branch and by-payer breakdowns |
| `GET /api/denials` | the deduction/denial worklist: denial code, recoverability, recommended action, expected recovery, appeal deadline |
| `GET /api/audit` | the audit trail (most recent 200 entries) |

### `POST /api/reconcile` response (shape)

```json
{"log": ["…"], "letters": 21, "already": 0, "filled": 24, "pending": 2,
 "rows": [{"claim_id": "ANM-1001", "patient_name": "Nouf Al-Otaibi", "insurer": "Bupa Arabia",
           "matched_by": "name + amount", "match_confidence": 1.0, "confidence": 0.95,
           "amount_claimed": 311600, "paid": 233200, "cut": 78400,
           "reason": "Investigation charges not justified", "category": "OTHER",
           "result": "UNFAIR_CUT", "denial_code": "MEDICAL_NECESSITY", "recoverability": "recoverable",
           "expected_recovery": 47040, "action": "Appeal with a clinical-justification (medical-necessity) letter",
           "letter_file": "bupa_letter_64244.pdf", "new": true}]}
```

### `GET /api/dashboard` response (shape)

```json
{"total_claims": 30, "awaiting_reconciliation": 4, "settled": 26, "auto_reconciled": 24,
 "deducted_claims": 10, "total_deducted": 297900, "mismatched": 0, "disputed": 5, "contractual": 3,
 "potential_recovery": 157710, "recoverable_claims": 5, "human_review_rate": 0.192,
 "avg_reconciliation_days": 15.1, "automation_accuracy": {"classification_accuracy": 1.0, "…": "…"},
 "denial_mix": {"MEDICAL_NECESSITY": 3, "DOCUMENTATION": 1, "…": 0},
 "by_branch": {"Riyadh Main": {"claims": 10, "billed": 1998100, "paid": 0, "deducted": 0, "recovery": 0}},
 "by_payer": {"Bupa Arabia": {"claims": 5, "…": "…"}}}
```

## Mail Portal (port **8025**)

| Method & path | What it does |
|---|---|
| `GET /api/messages` | the mailbox + the list of e-mails (sender, subject, date, attachments) |
| `GET /api/messages/<id>` | one e-mail (`?peek=1` reads it without marking it read — how Tawseem fetches) |
| `GET /api/messages/<id>/attachments/<name>` | one PDF attachment |

## Errors

Errors return JSON `{"error": "…"}` with a 4xx/5xx status. No AI key → `500` with a readable message;
mail server down → `503`.

> The API is a **demo**: no authentication, no TLS, synthetic data only. See `SECURITY.md`.
