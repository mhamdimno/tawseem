# Architecture: Every Component and How They Connect

Three small systems, each its own program on its own port, talking over real protocols (HTTP, SMTP), like the separate servers of a real hospital network. `python start_legacy.py` starts all three.

---

## 1. The big picture

```mermaid
flowchart LR
    subgraph OUTSIDE["Outside the hospital"]
        DESK["🏢 Saudi Payer Desk · port 8070<br/>demo: plays the 6 Saudi payers"]
    end
    subgraph HOSPITAL["Inside the hospital"]
        MAIL["📧 ANMG Mail Portal · port 8025<br/>SMTP server (port 2525) + webmail"]
        HIM["💻 ANMG HIMS · port 8061<br/>patients · claims · bills"]
        DB[("hims.db<br/>SQLite")]
        CLERK["👩‍💼 Billing clerk"]
    end

    HIM -- "claims + itemised bills<br/>(CSV export)" --> DESK
    DESK -- "settlement remittance emails<br/>(SMTP)" --> MAIL
    MAIL -- "reads every email and PDF" --> CLERK
    CLERK -- "retypes each settlement" --> HIM
    HIM --- DB
```

The only link between the mailbox and the HIMS is a person: the billing clerk.

| System | Port | Folder | What it is |
|---|---|---|---|
| **ANMG HIMS** | 8061 | `legacy_system/` (before) · `integration/` (after) | The hospital network's billing system; the FDE version adds the Claim Reconciliation tab, Operations Dashboard, denial worklist and audit trail |
| **ANMG Mail Portal** | 8025 (web), 2525 (SMTP) | `mail_portal/` | The hospital's email server and webmail |
| **Saudi Payer Desk** | 8070 | `demo/insurer_desk/` | Demo only: lets you play a Saudi payer and send real settlement remittance emails |

---

## 2. ANMG HIMS (the billing system)

A Flask web app on a SQLite database, written in an old style on purpose (it's the hospital network's legacy software).

| File | Job |
|---|---|
| `backend/app.py` | The web server: pages, the JSON API and two CSV exports |
| `backend/db.py` | The database: creates the tables, runs queries, saves a settlement |
| `frontend/patients.html` | Patient register; *Register New Patient* with an itemised bill creates a claim |
| `frontend/claims.html` | The Claims Register: every claim with billed, paid and status |
| `frontend/claim.html` | One claim: patient, itemised bill, and the settlement form the clerk types into |
| `frontend/hms.js`, `style.css` | Shared header and menu, the old-style look |
| `frontend/index.html`, `login.html` | The hospital's home page and the staff login |

**Its API** (what the pages and other systems call):

| Address | What it does |
|---|---|
| `GET /api/patients` · `POST /api/patients` | list patients · register a patient (an insured one also gets a claim) |
| `GET /api/claims` · `GET /api/claims/<id>` | list claims · one claim with its patient and bill |
| `POST /api/claims/<id>/settlement` | save what the insurer paid (the clerk's form) |
| `GET /export/claims.csv` · `GET /export/bill_items.csv` | read-only exports, like "Export to Excel" |

**The database** (`database/hims.db`):

```mermaid
erDiagram
    patients ||--o{ claims : "has"
    claims ||--|{ bill_items : "itemised in"
    claims ||--o| settlements : "settled by"
    patients {
        text uhid PK "ANM260100"
        text name
        text insurer
        text branch "Riyadh Main | Jeddah | Dammam"
    }
    claims {
        text claim_id PK "ANM-1001"
        text uhid FK
        int billed
        text status
    }
    bill_items {
        text claim_id FK
        text head "Room rent, Implants..."
        int amount
    }
    settlements {
        text claim_id PK
        int paid
        int deduction
        text reason
        text entered_by "SAH-002 (clerk) or TAWSEEM"
        text result
    }
    audit_log {
        int id PK
        text at
        text actor
        text action
        text claim_id
        text detail
    }
```

**A claim's lifecycle (simplified):**

```mermaid
stateDiagram-v2
    state "SUBMITTED to the payer" as S
    state "AUTO-RECONCILED (Tawseem, approved)" as A
    state "SETTLEMENT ENTERED (by hand)" as E
    [*] --> S : patient registered with an insurer, claim submitted
    S --> A : a clerk approves Tawseem's reconciliation (Post)
    S --> E : a clerk types the settlement (claim page)
```

> **Note:** In real Saudi hospitals the lifecycle includes additional NPHIES stages (Under Review, Partially Paid,
> Approved, Rejected, Appeal). This project uses a simplified model that captures the essential billing workflow,
> plus `audit_log` for every financial change.

---

## 3. ANMG Mail Portal (the hospital's email)

| File | Job |
|---|---|
| `backend/server.py` | An **SMTP server** (port 2525) that accepts mail for `billing@anmg-hospital.example`, plus the webmail and the **mailbox API** (port 8025) |
| `backend/store.py` | Stores each email as one file in a **Maildir** folder (`mail_portal/storage/maildir/`) |
| `frontend/mail.html`, `mail.css` | The webmail page staff use to read emails and open PDFs |

| Address | What it does |
|---|---|
| `GET /api/messages` | list emails: sender, subject, date, attachment names |
| `GET /api/messages/<id>` | one email with its body (`?peek=1` reads it without marking it as read) |
| `GET /api/messages/<id>/attachments/<name>` | download a PDF |

---

## 4. A settlement's journey today

```mermaid
sequenceDiagram
    actor Staff as Front office
    participant HIM as ANMG HIMS
    participant Desk as Saudi Payer (Payer Desk)
    participant Mail as ANMG Mail Portal
    actor Clerk as Billing clerk

    Staff->>HIM: register the patient with an itemised bill
    HIM-->>Desk: the claim and its bill (claims export)
    Desk->>Desk: review the bill, cut some lines
    Desk->>Mail: settlement remittance email over SMTP (PDF, table or letter)
    Clerk->>Mail: open the email and its PDF
    Clerk->>HIM: search for the patient (misspelt name, no claim number)
    Clerk->>HIM: type paid, deduction and reason
    Clerk->>Clerk: decide contractual or recoverable from memory
```

---

## 5. Demo tools (they play the outside world)

| File | Job |
|---|---|
| `demo/insurer_desk/` | The **Saudi Payer Desk**: log in as a payer (password `demo`), review a claim's bill, pick a reason, send the settlement email over real SMTP |
| `demo/insurers/insurers.py` | The 6 Saudi payers: who they are and how each writes its remittance email |
| `demo/insurers/documents.py`, `statements.py` | Build each payer's PDF letters with `fpdf2` |
| `demo/insurers/policy.py` | Each payer's policy: room-rent limit, co-pay, what each reason cuts from a bill |
| `demo/seed.py` | Resets the demo: 30 patients with claims and 21 settlement remittance emails |

### The 6 Saudi payers

| Payer | Type | Email format |
|---|---|---|
| **Bupa Arabia** | Cooperative insurer | PDF letter with details box |
| **Tawuniya** | Cooperative insurer | PDF typed letter |
| **Medgulf** | Cooperative insurer | Email body letter |
| **Walaa Cooperative** | Cooperative insurer | PDF remittance, batch format |
| **Arabian Shield** | Cooperative insurer | Email body table, batch format |
| **Al Rajhi Takaful** | Takaful (cooperative) | PDF statement, batch format |

---

## 6. Tech stack

| Layer | Tools |
|---|---|
| Language | Python 3.11+ |
| Web servers | Flask |
| Database | SQLite |
| Email | aiosmtpd (SMTP server), smtplib (sending), Maildir |
| Data | pandas |
| PDFs | fpdf2 |
| AI | Pydantic AI — **DeepSeek V4.1 Flash via tokenharbor** (OpenAI-compatible) → OpenRouter → OpenAI fallback, structured output |
| Evaluation | deterministic harness (`evaluation/run_eval.py`) + optional LLM-as-judge |
| Front ends | plain HTML, CSS, JavaScript (no build step) |

---

## 7. The Tawseem Integration Module

The FDE's solution (on the `fde-solution` branch) adds a **Tawseem Reconciliation Engine** that fits inside the systems above, alongside an **Operations Dashboard** for cross-branch visibility.

> **Tawseem (التسوية)** = "Reconciliation" in Arabic.

| Component | What it does |
|---|---|
| **Tawseem Reader Agent** | A Pydantic AI agent that reads remittance PDFs/emails and extracts structured settlement data (amounts, reason, category, confidence, source quote) |
| **Tawseem Matcher** | Finds the right claim in the HIMS by fuzzy-matching patient name, UHID, and billed amount (tolerant of Saudi name variants and missing IDs) |
| **Tawseem Classifier** | Applies policy rules to decide *contractual* vs. *recoverable* deduction |
| **Denial Intelligence** (`tawseem/denials.py`) | Deterministic taxonomy: CHI-style denial code, recoverability, recommended next action and an estimated recovery |
| **Tawseem Appeal Engine** | Drafts appeal letters for recoverable deductions and tracks the demo appeal window |
| **Operations Dashboard** (`backend/dashboard.py`) | Cross-branch KPIs (deducted, recovery, review load, accuracy), the denial worklist and the audit trail |

The integration module calls the same APIs (`GET /api/claims`, `POST /api/claims/<id>/settlement`, `GET /api/messages`)
that a human clerk would use in a browser, and exposes what Tawseem adds as
`POST /api/reconcile`, `POST /api/reconcile/post`, `GET /api/dashboard`, `GET /api/denials`, `GET /api/audit`.
Financial decisions are made in `rules.py` / `denials.py` — **never** by the LLM.

---

## 8. In a real hospital network

| In this project | In a real Saudi hospital network |
|---|---|
| SQLite `hims.db` | the HIMS vendor's database (Oracle, SQL Server, MySQL…) |
| `/export/claims.csv` | the HIMS's "Export to Excel" report, or a read-only database view |
| our SMTP server and Maildir | the hospital's mail server (Microsoft 365, Google Workspace) |
| the mailbox API | the Gmail API, Microsoft Graph, or IMAP |
| **Saudi Payer Desk** | the payers' own claim systems (which are not standardised) |
| **Simplified two-state lifecycle** | Full NPHIES claim lifecycle with CHI-mandated status codes |
| **Claim ID prefix ANM** | Real hospital UHID formats vary (facility + year + sequence) |
