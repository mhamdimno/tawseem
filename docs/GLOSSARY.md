# Glossary

Every term in this project, in plain language, with where you see it.

---

## The role

| Term | Meaning | Where |
|---|---|---|
| **FDE (Forward Deployed Engineer)** | An engineer who goes to the client, finds the real problem, and builds the smallest fix inside the setup they already have. | The role students play |
| **Client** | The organisation we help: Al Noor Medical Group (fictional). | The mentor plays it |
| **Discovery** | Asking questions and looking at real files *before* writing code. | The first step of every FDE project |
| **Legacy system** | The client's existing software. We build on top of it instead of replacing it. | `legacy_system/` (ANMG HIMS) |
| **POC (Proof of Concept)** | A small working version that proves the idea before investing more. | presented in this repository |
| **Integration** | Putting the solution inside the client's routine: here, a new tab in their HIMS. | `integration/` (fde-solution branch) |

---

## Hospital and insurance (Saudi context)

| Term | Meaning | Example |
|---|---|---|
| **Claim** | A bill the hospital sends to a Saudi payer for a patient's treatment. | ANM-1011, SAR 311,600 |
| **Payer / Insurer** | The insurance company or cooperative entity that pays the claim. | Bupa Arabia, Tawuniya, Medgulf, Walaa, Arabian Shield, Al Rajhi Takaful |
| **Cooperative Insurance** | The Saudi model where insurers operate as mutual/cooperative (*takaful*) entities, regulated by CHI. | All six payers in this project |
| **Takaful** | Islamic insurance based on mutual cooperation; the model used by Saudi health insurers. | Al Rajhi Takaful |
| **CHI** | Council of Health Insurance — the Saudi regulator for all health insurance in the Kingdom. | Regulations, appeal windows, policy standards |
| **NPHIES** | National Platform for Health Insurance and Exchange Services — the central Saudi eClaims gateway. Claims are submitted through it, but settlement remittances arrive separately. | Backdrop to the problem |
| **TPA (Third Party Administrator)** | A company that handles claims processing on a payer's behalf. In Saudi Arabia, TPAs are licensed by CHI and manage the operational workflow between hospitals and payers. | Some payers use TPAs for settlement processing |
| **UHID** | The hospital's unique ID for each patient (Unique Health ID). | ANM260110 |
| **Iqama** | The Saudi residence permit / identity number for expatriate residents. Used as a patient identifier alongside National ID. | Patient registration in HIMS |
| **National ID** | The Saudi national identity number for Saudi citizens. | Patient registration in HIMS |
| **Cashless claim** | The patient doesn't pay the hospital up front: the hospital bills the payer directly via NPHIES. | Every insured patient here |
| **Self-pay** | A patient with no insurance, who pays the hospital themselves. So there is no claim. | Choose "Self-pay" when registering a patient |
| **Remittance advice** | The payer's notice saying how much it is paying and for which patients, sent after NPHIES processing. | Each payer's PDF, email table, or letter |
| **Settlement remittance** | The payer's letter/notice: what it paid for a claim, and why it deducted anything. | Email attachments in ANMG Mail Portal |
| **Bank transfer (SAR)** | Saudi Arabian Riyal bank transfer. Remittance letters say the payment will be transferred by bank transfer. | Payer letters |
| **Deduction (cut)** | Billed minus paid. | SAR 78,400 |
| **Fair deduction** | A deduction the policy allows: room above the policy limit, items never covered (gloves, masks), co-pay. Shown as **contractual**; no action. | "Room rent above policy limit" |
| **Unfair deduction** | A deduction the policy doesn't support. Shown as **recoverable**; worth an appeal. | "Investigation charges not justified" |
| **Denial code** | The CHI-style reason code the Denial Intelligence engine assigns from the payer's written reason. | `MEDICAL_NECESSITY`, `TARIFF`, `DOCUMENTATION`, `PRIOR_AUTH`, `CODING`, `IMPLANT`, `ROOM_LIMIT`, `NON_COVERED`, `PATIENT_SHARE`, `ELIGIBILITY`, `OTHER` |
| **Recoverability** | Whether a deduction is worth chasing: `recoverable`, `partial`, `possible`, `review` or `contractual`. | Denial worklist |
| **Expected recovery** | The estimated SAR an action may recover (deduction × a demo probability). A heuristic, not a guarantee. | Dashboard, denial worklist |
| **Appeal deadline** | Remittance date + the demo appeal window (~30 days). Labelled a heuristic, not a CHI regulation. | Denial worklist |
| **Audit trail** | The record of every financial change: who, what, which claim, when. | `audit_log` table, `/api/audit` |
| **Co-pay** | A share of the bill the patient pays, as written in the policy. CHI sets standard co-pay limits. | "Co-pay 10% as per policy" |
| **Appeal / I'tiradh (اعتراض)** | The hospital's formal request to the payer to reverse a deduction, filed within the CHI-mandated window. | Drafted by the Tawseem Appeal Engine |
| **HIMS** | Hospital Information Management System: the hospital network's billing and patient software. | ANMG HIMS |
| **SAR** | Saudi Arabian Riyal, the currency of Saudi Arabia. All amounts in this project. | SAR 311,600 |

---

## The POC (Tawseem)

| Term | Meaning | Where |
|---|---|---|
| **Tawseem (التسوية)** | Arabic for "Reconciliation". The AI-powered integration module that reads remittances, matches them to claims, and classifies deductions. | The solution (fde-solution branch) |
| **Matching** | Finding which claim a remittance is about: by claim number, UHID, or by billed amount + a similar name. | `rules.find_claim` |
| **Tolerance** | Deductions up to SAR 100 count as rounding, not real deductions. | `rules.TOLERANCE` |
| **Result** | Paid in full, Contractual deduction, Recoverable deduction, or No letter read. | Tawseem table |
| **False alarm** | An appeal for a deduction that was actually contractual. | `decide()` in `rules.py` |

### Arabic/English glossary (Tawseem terms)

| English | Arabic (العربية) | Meaning |
|---|---|---|
| Reconciliation | التسوية (Al-Tawseem) | Matching remittances to claims |
| Deduction / Cut | الخصم (Al-Khasm) | Amount deducted by the payer |
| Appeal | اعتراض (I'tiradh) | Formal objection to a deduction |
| Fair deduction | خصم عادل (Khasm 'Adil) | Policy-backed reduction |
| Unfair deduction | خصم غير عادل (Khasm Ghayr 'Adil) | Reduction worth challenging |
| Remittance advice | إشعار التسوية (Ish'ar Al-Tawseya) | Payer's settlement notification |
| Claim | مطالبة (Mutalaba) | Bill submitted to the payer |
| Payer | الدافع (Al-Dafi') | Insurance company / Takaful entity |
| Settlement | تسوية (Taswiya) | Final amount paid by the payer |
| Co-pay | المشاركة في الدفع (Al-Musharaka fi Al-Daf') | Patient's share of the bill |

---

## AI and tech

| Term | Meaning | Where |
|---|---|---|
| **AI / LLM** | A model that reads and writes text. Here it reads remittance documents and drafts appeals, running **DeepSeek V4.1 Flash via tokenharbor** (with OpenRouter/OpenAI fallback). | `integration/tawseem/ai.py` |
| **tokenharbor / OpenRouter / OpenAI** | Our model providers: tokenharbor (primary) then OpenRouter/OpenAI fallbacks. | `integration/tawseem/llm.py` |
| **AI agent (Pydantic AI)** | An AI model + instructions + the shape its answer must have. Our reader agent returns a `SettlementRemittance` object. | `agent("reader")` in `ai.py` |
| **Prompt** | The plain-English instruction we give the AI. | `system_prompt` in `ai.py` |
| **Schema / pydantic** | The fixed shape the AI's answer must follow, written as a Python class with pydantic. | `SettlementRemittance`, `RemittanceEmail` in `ai.py` |
| **Structured output** | Asking the AI to answer in a schema, so code gets clean numbers instead of free text. | `Agent(..., output_type=SettlementRemittance)` |
| **API key** | A secret password that lets our code use an AI service. | `OPENROUTER_API_KEY` |
| **PDF** | The file format most payer remittances come in (others write in the email body). | Email attachments in ANMG Mail Portal |
| **Itemised bill** | The bill split into heads (room rent, doctor fees, investigations, implants, medicines). Sent to the payer with the claim; the payer cuts lines from it. | HIMS claim page, `bill_items` table |
| **Room-rent limit** | The most per day a policy pays for the room, as defined by CHI guidelines. Above it, the excess is a contractual deduction. | `demo/insurers/policy.py` |
| **Batch remittance** | One payer email that settles several patients' claims at once. | Walaa, Arabian Shield, Al Rajhi Takaful |
| **CSV** | A simple table file that Excel and HIMS can open. | `/export/claims.csv` |
| **Flask** | A small Python web framework. Runs the HIMS, ANMG Mail Portal's webmail and the Saudi Payer Desk. | `mail_portal/backend/server.py`, `*/backend/app.py` |
| **SQLite / database** | A database in a single file. HIMS keeps patients, claims and settlements in it. | `database/hims.db` |
| **SMTP** | The protocol mail servers use to send and receive email. Payers send remittance letters to ours on port 2525. | `mail_portal/backend/server.py` |
| **Maildir** | A standard way mail servers store email: one file per message. | `mail_portal/storage/maildir/` |
| **Mailbox API** | A web API to list emails and download attachments (like the Gmail API or Microsoft Graph). | `/api/messages` on :8025 |
| **Export** | A read-only copy of data a system lets others take (HIMS's claims CSV). | `/export/claims.csv` on :8061 |
| **JSON** | A simple text format for data that programs send to each other. | Every `/api/...` answer |
| **API link (GET / POST)** | A web address a program calls. GET asks for data; POST sends data to be saved. | `@app.get(...)`, `@app.post(...)` |
| **.env file** | A private file with your secret keys. It is never committed to git. | `.env` in the project folder |
| **python-dotenv** | A small library that loads the `.env` file into the environment. | `integration/tawseem/llm.py`, the notebook |
| **Seed (reseed)** | Reset the demo to a known starting state: fixed patients, claims and emails. | `python demo/seed.py` |
| **Connector** | The code that reads from the client's systems, read-only. | `integration/tawseem/connectors.py` |
| **Service** | A program running on its own port that others call over HTTP. | `start_legacy.py` · `start_integration.py` |
| **Operations Dashboard** | Cross-branch view showing reconciliation status for Riyadh Main, Jeddah, and Dammam. | `integration/tawseem/dashboard/` |
