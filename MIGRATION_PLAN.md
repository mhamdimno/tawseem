# Migration Plan — Indian Hospital Claims → Saudi Arabia FDE Case Study

This is the working plan for turning the original **Nirmaya Multispeciality Hospital (Pune, India)** claims
automation demo into a coherent **Al Noor Medical Group (ANMG), Saudi Arabia** Forward-Deployed-Engineering
(FDE) case study.

> A previous pass migrated the *documentation* and the *demo/payer layer*. This plan records the remaining work
> required to remove every Indian-market reference from the **code**, fix the inconsistencies that pass created,
> and add the differentiating Saudi capabilities.

---

## 1. Identity map (old → new)

| Original (India) | New (Saudi Arabia) |
|---|---|
| Nirmaya Multispeciality Hospital, Pune | **Al Noor Medical Group (ANMG)**, Riyadh (branches: Riyadh Main, Jeddah, Dammam) |
| Nirmaya HMS v4.2 | **ANMG HIMS** (legacy `v4.2` → integrated `v5.0`) |
| Nirmaya Mail | **ANMG Mail Portal** (`billing@alnoor-medical.sa`) |
| Insurer Desk (6 Indian insurers/TPAs) | **Saudi Payer Desk** (Bupa Arabia, Tawuniya, MedGulf, Walaa, Arabian Shield, Al Rajhi Takaful) |
| ClaimTrail (AI solution) | **Tawseem (التسوية — "Reconciliation")** |
| ₹ / INR / rupees / `Rs.` | **SAR** (Saudi Riyal) |
| `HSP-1011` (claim) / `NMH260100` (UHID) | `ANM-1001` (claim) / `ANM260100` (UHID) |
| Indian doctors/departments | Saudi doctors + Saudi departments |
| Indian addresses/phones | King Fahd Road, Riyadh 12345 · +966 phone numbers |

---

## 2. Saudi market research (assumptions used, with what they are based on)

| Topic | Assumption used in the demo | Basis |
|---|---|---|
| Regulator | **CHI — Council of Health Insurance** (formerly CCHI) | Public regulator of KSA health insurance |
| National exchange | **NPHIES** — health-insurance claims/eligibility exchange | Public platform; claims pass through it |
| Remittance gap | Settlement *remittances* arrive **outside** NPHIES (email/PDF/portal) per payer | Real-world operational gap; the premise of the project |
| Payers | Bupa Arabia, Tawuniya, MedGulf, Walaa, Arabian Shield, Al Rajhi Takaful | Well-known KSA health insurers (all names fictionalised in story) |
| TPA context | TPAs (e.g. GlobeMed, Nextcare) operate between providers and payers | Documented KSA market structure |
| Cooperative/Takaful model | Insurers act as cooperative entities | KSA cooperative-insurance law |
| Currency | SAR, 100 halalas | — |
| Coding | ICD-10-AM / ACHI-style procedure coding | Common KSA inpatient coding practice |
| Appeal window | ~30 days from remittance (used as a **demo heuristic**) | Illustrative; **not** a quoted regulation |
| Identity | National ID (citizens) / Iqama (residents) | KSA identifiers |

> **Honesty rule:** the demo is **not** integrated with NPHIES, CHI, or any real payer. Every payer, patient,
> claim and remittance is fictional. Heuristics (appeal window, recovery probability) are **demo assumptions**,
> clearly labelled, never presented as regulatory fact.

---

## 3. What was already Saudi (previous pass) vs. what was still Indian

**Already Saudi:** `README.md`, `docs/*`, `demo/seed.py`, `demo/insurers/*`, `demo/insurer_desk/app.py`,
`legacy_system/backend/db.py` docstring, `integration/backend/db.py` docstring, `tests/*` (mostly),
`notebooks/tawseem_evaluation.ipynb`.

**Still Indian (this pass fixes):**
- `integration/claimtrail/**` — module, prompts, examples, currency → rename to `integration/tawseem/**`
- `legacy_system/backend/app.py` and `integration/backend/app.py` — Nirmaya, `NMH`, `HSP-`, Indian doctors
- `legacy_system/frontend/**`, `integration/frontend/**` — Nirmaya, `Rs.`, Pune, Indian insurers, `en-IN` grouping
- `mail_portal/backend/store.py`, `mail_portal/frontend/*` — Nirmaya Mail
- `demo/insurer_desk/static/index.html` — `Rs.`, `arogya` placeholder
- `demo/insurers/policy.py` — "MOH tariff" → CHI tariff
- `start_integration.py`, `.env`, `.vscode/settings.json`, `notebooks/pdf_to_structured_data.ipynb`
- Stale generated data: `integration/claimtrail/output/**`, `mail_portal/storage/maildir/**`,
  `demo/insurers/sent.json`, `notebooks/arogya_letter.pdf`

**Inconsistencies to fix:**
- Seed creates `ANM-1001`/`ANM260100`, but the apps generate `HSP-`/`NMH` → unify on `ANM-`/`ANM`.
- README/PROBLEM example (ANM-1011, SAR 311,600) ≠ seed (ANM-1001, SAR 31,500) → unify on a single running example.
- `integration/frontend/hms.js` links `dashboard.html`, which does not exist → build it.

---

## 4. New Saudi-market capabilities (the differentiation)

| Feature | Why it matters | Where |
|---|---|---|
| **A. Reconciliation** | read remittances, match to claims, detect discrepancies, prevent duplicates | `integration/tawseem/` (existing, cleaned) |
| **B. Denial Intelligence & Revenue Recovery** | classify each denial (CHI-style taxonomy), decide recoverable vs. contractual, recommend the next action, estimate recovery | `integration/tawseem/denials.py` (new) |
| **C. Workflow intelligence** | NPHIES-style claim status, pre-auth/eligibility fields, appeal window | schema + rules |
| **D. Operations Dashboard** | cross-branch KPIs, recovery, accuracy, human-review load | `integration/backend/dashboard.py` + `dashboard.html` (new) |
| **E. Human-in-the-loop** | source document per field, confidence, uncertain-match flags, approval gate, audit trail | model + `audit_log` table + UI (new/enhanced) |

---

## 5. Phases

1. **Identity & docs** — rewrite plan, README, ARCHITECTURE, PROBLEM, GLOSSARY, add CASE_STUDY, EVALUATION, API.
2. **Core code rename** — `claimtrail` → `tawseem`; prompts, examples, currency; `TOLERANCE` in SAR.
3. **HIMS (both variants)** — `ANM-`/`ANM` IDs, Saudi doctors/departments, `branch` column, audit table.
4. **Frontends** — ANMG branding, SAR, `en-US`/`en-GB`, Saudi payers/doctors, fix broken links.
5. **Mail + Payer Desk** — ANMG Mail branding, SAR headers, remove Indian placeholders.
6. **Denial Intelligence** — taxonomy, recoverability, recommended action, expected recovery (deterministic).
7. **Operations Dashboard** — API + UI, KPIs, denial worklist, audit view.
8. **Evaluation** — deterministic harness + synthetic Saudi dataset + `report.json`, optional LLM-as-judge.
9. **Tests** — fix runner, update paths, add tests for denials/dashboard/audit/idempotency/eval.
10. **Clean-up & verify** — delete stale generated data, reseed, run tests, run the end-to-end demo.

## 6. Architecture preserved
Three-process simulation (HIMS · Mail · Payer Desk), read-only connectors, Pydantic-AI structured extraction,
deterministic finance rules, incremental/idempotent processing, human approval before any DB write,
CSV/HTTP as the integration surface, single SQLite file.

## 7. Non-negotiables
- No Indian references remain in the shipped project.
- No fake NPHIES/CHI/payer integration is claimed.
- Financial maths stays deterministic; the LLM only reads/classifies/drafts.
- Everything stays runnable with `python demo/seed.py` + `python start_legacy.py` / `start_integration.py`.
