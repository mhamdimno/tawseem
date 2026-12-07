# Al Noor Medical Group — AI Claims Reconciliation & Revenue Recovery

*An independent FDE portfolio project. **Al Noor Medical Group (ANMG)** is a fictional Saudi hospital network; every
patient, payer, claim and document is **synthetic**. Nothing here is a real client, a production system, or a real
deployment.*

> ### Project status — read first
>
> - **What it is:** a self-initiated, end-to-end **portfolio / demonstration** project showing how a Forward Deployed
>   Engineer would tackle a realistic Saudi healthcare revenue-cycle problem.
> - **What it is not:** it is **not** a production system, **not** real client work, and **not** connected to NPHIES,
>   CHI, or any real payer. All people, payers and claims are **fictional**; all data is **synthetic**.
> - **What is genuinely built:** the three simulated systems, the Tawseem AI module, the deterministic rules and
>   denial engine, the Operations Dashboard, the audit trail, the evaluation harness and the test suite all run for
>   real — and the engineering decisions (integration, HITL, evaluation) are the point.
>
> See **[docs/SCOPE.md](docs/SCOPE.md)** for the exact scope and **[docs/SECURITY.md](docs/SECURITY.md)** for the
> demo's limitations. Any resemblance to real organisations or individuals is coincidental.

<img src="docs/images/social-preview.png" alt="Tawseem — AI insurance-claims reconciliation for a fictional Saudi hospital network (FDE portfolio demo, synthetic data)." width="100%">

---

This repository is a hospital network's IT setup **as it works today**: an old billing system (the HIMS), the
network's email portal, and the Saudi payers who settle its claims. Run it, work it like the billing staff do, and
see why insurance settlement reconciliation costs the hospital days of work and hundreds of thousands of riyals
every month. Then switch to the FDE solution — **Tawseem** — and watch the same work get done in minutes, with a
human still in control.

---

## Architecture at a glance

```mermaid
flowchart TB
    subgraph OUT["Outside the hospital · simulated"]
        DESK["🏢 Saudi Payer Desk :8070<br/>plays the 6 payers"]
    end
    subgraph HOSP["ANMG hospital network · simulated"]
        HIMS["💻 ANMG HIMS :8061<br/>patients · claims · itemised bills · audit_log"]
        MAIL["📧 ANMG Mail Portal :8025<br/>SMTP :2525 · Maildir"]
    end
    subgraph SOL["Tawseem — the FDE solution (integration/)"]
        CONN["connectors.py<br/>read-only: HIMS CSV + mailbox API"]
        READER["ai.py · reader agent<br/>🧠 DeepSeek V4.1 Flash (tokenharbor)<br/>→ validated JSON + confidence + source quote"]
        RULES["rules.py · match and decide<br/>⚙️ deterministic"]
        DEN["denials.py · denial &amp; recovery<br/>⚙️ deterministic"]
        POST["reconcile/post<br/>🔒 human approval gate + audit"]
        DASH["dashboard.py<br/>KPIs · denial worklist · audit trail"]
    end

    DESK -- "1 · settlement email (SMTP)" --> MAIL
    HIMS -- "2 · claims + bills (CSV export)" --> CONN
    MAIL -- "3 · emails + PDFs (API)" --> CONN
    CONN --> READER --> RULES --> DEN --> POST
    POST -- "4 · writes settlement (audited)" --> HIMS
    HIMS --> DASH
    DEN --> DASH
    READER -. "results.csv + source quotes" .-> DASH

    classDef brain fill:#fff7ed,stroke:#f59e0b,color:#7c2d12;
    classDef det fill:#ecfdf5,stroke:#10b981,color:#064e3b;
    classDef gate fill:#eef2ff,stroke:#6366f1,color:#1e1b4b;
    class READER brain;
    class RULES,DEN det;
    class POST gate;
```

**Reading the chart:** 🧠 = the LLM (reading only) · ⚙️ = deterministic code (all money/decisions) · 🔒 = a human
approves before anything is written. The LLM never computes amounts and never writes to the HIMS.

<img src="docs/images/architecture.png" alt="Tawseem architecture: payer emails flow through a mail portal and an LLM reader into deterministic rules and a denial engine, then a human approval gate writes audited settlements to the HIMS and an operations dashboard." width="100%">

---

New here? Read **[docs/SCOPE.md](docs/SCOPE.md)** (what this is and is not), then
**[docs/PROBLEM.md](docs/PROBLEM.md)**, **[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)**, the
**[FDE case study](docs/CASE_STUDY.md)** and the **[evaluation](docs/EVALUATION.md)**.

---

## 1. The Saudi healthcare business problem

Saudi Arabia's private health insurance is regulated by the **Council of Health Insurance (CHI)** and claims are
exchanged through **NPHIES** (the national health-insurance platform). But the **settlement remittances** — the
messages that say *"we paid SAR X and deducted SAR Y, because…"* — arrive **outside** NPHIES: as PDF letters, email
tables and portal exports, each payer in its own format.

ANMG submits ~300 claims a month across **three branches** (Riyadh Main, Jeddah, Dammam). A clerk opens each
remittance, finds the patient in the HIMS (the name is often misspelt and the claim number missing), and retypes
the amount paid, the deduction and the reason by hand — then decides from memory whether the deduction is
**contractual** (policy-backed) or **recoverable** (worth an appeal).

```mermaid
flowchart LR
    H["🏥 ANMG HIMS"] -- "1 · claim to the payer<br/>(via NPHIES)" --> P["🏢 Saudi payers<br/>Bupa, Tawuniya, …"]
    P -- "2 · settlement remittance<br/>6 formats by email / portal" --> M["📧 ANMG Mail Portal"]
    M -- "3 · read every PDF/mail" --> C["😓 Billing clerk"]
    C -- "4 · retype, guess, appeal" --> H
```

| Problem | Effect |
|---|---|
| **Slow** | ~5 working days of typing every month across three branches |
| **Error-prone** | misspelt Arabic/English names → wrong matches; amounts mistyped |
| **Incomplete** | only ~60 of ~300 claims a month get properly reconciled |
| **Money lost** | recoverable deductions are only challenged if someone notices — and within a tight appeal window |

> **The running example — Nouf Al-Otaibi, claim ANM-1001, payer Bupa Arabia.** Billed **SAR 311,600**, paid
> **SAR 233,200**: a **SAR 78,400** deduction for *"Investigation charges not justified."* The letter writes her
> "NOUF ALOTAIBI" with **no claim number**. Her policy covers the tests, so the deduction is **recoverable** — but
> only if someone finds the remittance, matches it to the claim, and checks it in time.

## 2. What the AI system does (and what stays human)

**Tawseem** (Arabic التسوية, "reconciliation") is an AI-powered integration module that fits **inside the systems
ANMG already has**:

| Tawseem does | A human still |
|---|---|
| Reads payer remittances (PDFs, email tables, English/Arabic) with a Pydantic-AI agent into validated structured data | reviews every extraction, seeing the **source quote** and a **confidence score** |
| **Matches** each remittance to the right claim (tolerant of misspelt, abbreviated and hyphenated Saudi names, and missing claim numbers) | resolves **uncertain matches** that Tawseem flags |
| **Classifies** each deduction as contractual or recoverable, using deterministic rules against the payer's policy | decides whether to act on borderline cases |
| Produces **denial intelligence**: a CHI-style denial code, a recommended next action, and an estimated recovery | **approves** the action (files it / resubmits / drops it) |
| Drafts **appeal letters** for recoverable deductions | checks and sends them |
| Surfaces everything on an **Operations Dashboard** across the three branches | — |

**Hard rule:** financial arithmetic and the contractual/recoverable and denial decisions are **deterministic code**,
never the LLM. The LLM
only **reads** unstructured documents and **drafts** text. **No financial record is written to the HIMS until a
human presses *Post*, and every write is audited.**

## 3. The systems

| Portal | Address | What it is |
|---|---|---|
| **ANMG HIMS** (FDE solution) | http://127.0.0.1:8061 | The billing system + the **Claim Reconciliation** tab, **Operations Dashboard**, denial worklist and audit trail |
| **ANMG Mail Portal** | http://127.0.0.1:8025 | The hospital's email. Payers send remittances to `billing@alnoor-medical.sa` (SMTP on 2525) |
| **Saudi Payer Desk** | http://127.0.0.1:8070 | A demo tool that plays the **6 Saudi payers**. Log in, review a claim's bill, send a remittance |

Saudi Payer Desk logins (password `demo` for all):

| Login | Payer | | Login | Payer |
|---|---|---|---|---|
| `bupa` | Bupa Arabia | | `walaa` | Walaa Cooperative |
| `tawuniya` | Tawuniya | | `arabianshield` | Arabian Shield |
| `medgulf` | MedGulf | | `alrajhi` | Al Rajhi Takaful |

## 4. Run it

You need Python 3.11+. The legacy demo needs **no API key**; the AI solution needs a free OpenRouter key.

```bash
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python demo/seed.py                  # reset the demo: 30 patients/claims, 21 payer e-mails
python start_legacy.py               # the hospital BEFORE the FDE (Ctrl+C stops everything)
# or
python start_integration.py          # the hospital WITH Tawseem (Claim Reconciliation + Dashboard)
```

For the AI part, put a **tokenharbor** key in `.env` (`TOKENHARBOR_API_KEY=…`; it runs **DeepSeek V4.1 Flash**).
OpenRouter/OpenAI keys are optional fallbacks. If `TOKENHARBOR_API_KEY` is unset, Tawseem reads `~/.secrets/tokenharbor-key`.

## 5. Try it: be the billing clerk, then let Tawseem help

**By hand (the problem).** ANMG Mail Portal → open a payer email and its PDF → find the patient in the HIMS (the
name is misspelt, there is no claim number) → open the claim → type the amount paid, *work out* the deduction,
type the reason, and decide yourself whether it is contractual or recoverable. Now imagine 300 of them a month.

**With Tawseem (the solution).** HIMS → **Claim Reconciliation** → *Import from billing mailbox* → Tawseem reads
every letter, fills in the register and shows each deduction's denial code, recoverability and estimated recovery →
press **Post** (a human approval) → open the **Operations Dashboard** to see the recovery across branches and the
audit trail.

![Tawseem walkthrough: ANMG Mail → Claim Reconciliation → Operations Dashboard](docs/media/demo-walkthrough.gif)

*60-second walkthrough of the synthetic demo — the payer letter in ANMG Mail → Tawseem reading and matching every
remittance in Claim Reconciliation → the cross-branch Operations Dashboard. Also available as a smaller
[MP4](docs/media/demo-walkthrough.mp4). No real patient data.*

Measure the AI solution yourself:

```bash
python evaluation/run_eval.py            # deterministic metrics on a synthetic Saudi dataset
python evaluation/run_eval.py --with-llm # + real extraction accuracy (needs a key)
python tests/run_tests.py                # the full test suite (or: pytest tests/ -v, if installed)
```

## 6. Measurable outcomes (synthetic, deterministic)

From the **synthetic evaluation dataset** (`evaluation/report.json`, 120 fictional Saudi claims). These are
reproducible checks of deterministic logic on synthetic data — **not** field results from a real hospital:

| Metric | Result |
|---|---|
| Matching accuracy (with deliberate name noise) | 100% |
| Denial classification accuracy | 100% |
| Contractual vs. recoverable accuracy | 100% |
| Financial correctness (`billed = paid + deduction`) | 100% |
| Recoverable-detection precision / recall | 1.00 / 1.00 |
| Human-review rate | ~54% of claims need a human decision |
| Processing time | ~1.6 ms per claim (deterministic pass) |

> The 100% figures are expected: the synthetic dataset and the rules share the same definition of "correct", so they
> prove the logic, not real-world field accuracy. See `docs/EVALUATION.md` for the methodology and its limitations.

On the **demo fleet** (30 claims, after one AI reconciliation + approval), the dashboard typically reports
~24–30 claims auto-reconciled, a few hundred thousand SAR deducted, and a six-figure SAR **estimated recovery** —
all clearly labelled as a synthetic demonstration, not a client result.

> These are results from a **synthetic dataset**; they do **not** describe any real hospital, patient or payer.
> Recovery probabilities and the appeal window are **demo heuristics**, not CHI regulations.

### Demo charts (one synthetic run, 30 claims)

```mermaid
pie showData
    title Claims by outcome (30 claims)
    "Paid in full" : 20
    "Contractual deduction" : 4
    "Recoverable deduction" : 6
```

```mermaid
pie showData
    title Estimated recovery by branch (SAR)
    "Riyadh Main" : 99540
    "Jeddah" : 32340
    "Dammam" : 11130
```

```mermaid
pie showData
    title Denial mix (claims with a deduction)
    "MEDICAL_NECESSITY" : 3
    "NON_COVERED" : 4
    "DOCUMENTATION" : 1
    "PRIOR_AUTH" : 1
    "ROOM_LIMIT" : 1
```

> Generated from the live Operations Dashboard (`GET /api/dashboard`) after one AI reconciliation + human approval.
> Values vary by run; they are a synthetic demonstration, not a client result.

### Operations dashboard (live capture)

<img src="docs/images/dashboard.png" alt="Tawseem operations dashboard showing 30 claims reconciled, SAR 283,200 deducted, SAR 143,010 estimated recovery, denial mix and per-branch recovery (synthetic demo data)." width="760">

## 7. What is simulated vs. genuinely implemented

| Simulated / synthetic (clearly labelled) | Genuinely implemented (runs for real) |
|---|---|
| ANMG, patients, payers as companies, claims, remittances | HTTP, SMTP + Maildir, SQLite, Flask, Pydantic-AI |
| NPHIES/CHI are **context only** — no integration exists | Real LLM structured extraction (DeepSeek V4.1 Flash via tokenharbor → OpenRouter/OpenAI fallback) |
| The Payer Desk (plays the payers) | Deterministic rules + denial engine + evaluation harness |
| Recovery probability / appeal window heuristics | Idempotent pipeline, audit trail, HITL approval |

## 8. Folders

```
legacy_system/        ANMG HIMS (before the FDE): the hospital's billing system
  backend/            app.py (pages, API, CSV exports) · db.py (SQLite, audit log)
  frontend/           patients · claims register · claim page
mail_portal/          ANMG Mail Portal: SMTP server, mailbox API, webmail
demo/                 demo only: Saudi Payer Desk, the 6 payers' letter formats, seed.py (reset)
integration/          the FDE solution
  backend/            app.py · reconcile.py (Tawseem tab) · dashboard.py (dashboard/denials/audit)
  tawseem/            ai.py · connectors.py · llm.py · pipeline.py · rules.py · denials.py
  frontend/           patients · claims · reconcile · dashboard
evaluation/           run_eval.py · report.json · dataset.json · llm_judge.py
docs/                 SCOPE · PROBLEM · ARCHITECTURE · GLOSSARY · SECURITY · EVALUATION · API · CASE_STUDY
database/             hms.db, created on first run (not in git)
```

New words? See **[docs/GLOSSARY.md](docs/GLOSSARY.md)**.

---

## 9. The FDE case study (short version)

See **[docs/CASE_STUDY.md](docs/CASE_STUDY.md)** for the full write-up: client problem, discovery, root cause,
solution, integration constraints, technical decisions, business impact, evaluation results and lessons learned.

## 10. CV project description

> **Tawseem — AI Insurance-Claims Reconciliation & Revenue Recovery**
> *Personal FDE portfolio project — fictional Saudi hospital network, synthetic data. Not a production system; not
> real client work.*
>
> Built an end-to-end prototype for a fictional three-branch Saudi hospital network struggling with manual
> insurance-claims reconciliation. Simulated the hospital's existing estate (HIMS, mail portal, payer desk) as three
> real services, then delivered **Tawseem**: a Pydantic-AI agent that reads multi-format payer remittances (PDF,
> email tables, Arabic/English) into a validated schema; a deterministic engine that fuzzy-matches claims (Saudi
> name variants, missing claim IDs), classifies each deduction as *contractual* or *recoverable*, assigns a
> CHI-style denial code, recommends the next action and estimates recovery; and a cross-branch Operations Dashboard
> with a human approval gate and an audit trail before any financial write. Validated with a synthetic Saudi
> evaluation harness (deterministic financial correctness, ~1.6 ms/claim) and an 8-module test suite.
>
> **Tech:** Python, Flask, SQLite, Pydantic AI (DeepSeek V4.1 Flash via tokenharbor), pandas, fpdf2, aiosmtpd,
> Maildir, HTML/CSS/JS.
>
> **Skills:** Forward Deployed Engineering · legacy-system integration · LLM structured output · healthcare
> revenue-cycle domain (CHI/NPHIES context, denial management) · evaluation, security & human-in-the-loop design.

## 11. LinkedIn / GitHub blurb

> **A self-initiated FDE portfolio project: AI insurance-claims reconciliation for a *fictional* Saudi hospital
> network (synthetic data).** I modelled a realistic revenue-cycle bottleneck — staff manually retyping six
> different payer remittances into a legacy billing system — and built **Tawseem** to address it: an LLM reads
> remittances in any format, deterministic code matches them to claims (misspelt Saudi names and all) and separates
> *contractual* deductions from *recoverable* ones, drafts the appeals, and surfaces recovery on an operations
> dashboard — with a human approving every financial change and a full audit trail. The data is synthetic and the
> client is fictional; the engineering (integration, deterministic logic, evaluation, HITL, tests) is real.
> #FDE #AppliedAI #Healthcare #Saudi #Python
