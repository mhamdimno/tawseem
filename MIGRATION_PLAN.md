# Migration Plan — Saudi Arabia FDE Case Study

This project is an **independent Forward-Deployed-Engineering portfolio case study**
built around **Al Noor Medical Group (ANMG)** — a fictional Saudi hospital network
headquartered in Riyadh (branches: Riyadh Main, Jeddah, Dammam). Every patient, payer,
claim and document is synthetic.

## Status: complete

The demo, its documentation and its payer layer are fully aligned to the Saudi
context. There are no outstanding items.

## Saudi identity

| Element | Value |
|---|---|
| Provider | **Al Noor Medical Group (ANMG)** — Riyadh (Riyadh Main, Jeddah, Dammam) |
| Hospital system | **ANMG HIMS** |
| Mail | **ANMG Mail Portal** (`billing@alnoor-medical.sa`) |
| Payer desk | **Saudi Payer Desk** (Bupa Arabia, Tawuniya, MedGulf, Walaa, Arabian Shield, Al Rajhi Takaful) |
| AI solution | **Tawseem** (التسوية — "Reconciliation") |
| Currency | **SAR** (Saudi Riyal, 100 halalas) |
| Regulator / exchange | **CHI** (Council of Health Insurance) · **NPHIES** |
| Addresses | King Fahd Road, Riyadh 12345 · +966 phone numbers |

## Market context used

- **Regulator:** CHI — Council of Health Insurance (formerly CCHI).
- **National exchange:** NPHIES — health-insurance claims / eligibility.
- **Remittance gap:** settlement *remittances* arrive outside NPHIES (email / PDF /
  portal) per payer — the operational premise of the project.
- **Payers:** Bupa Arabia, Tawuniya, MedGulf, Walaa, Arabian Shield, Al Rajhi Takaful.
- **TPA context:** TPAs (e.g. GlobeMed, Nextcare) operate between providers and payers.
- **Model:** cooperative (Takaful) insurance; **coding:** ICD-10-AM / ACHI-style.

## Implementation

See `README.md`, `docs/`, `demo/`, and `integration/` for the running system:
the simulated HIMS + mail portal + payer desk, the Tawseem AI pipeline, the rules and
denial engines, the human-approval gate, the audit trail, the dashboard and the
evaluation harness.