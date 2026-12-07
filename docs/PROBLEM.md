# The Problem — فاتورة غير مدفوعة (The Unreconciled Invoice)

## 1. What is an FDE?

A **Forward Deployed Engineer (FDE)** is an engineer who works *at the client*, not far away in a product team.

| An FDE… | Instead of… |
|---|---|
| goes to the client and watches how the work is really done | guessing the problem from a meeting |
| finds the one problem that costs the most time or money | building a long list of features |
| builds the **smallest fix that works** | a big new system |
| fits it **inside the systems the client already has** | asking the client to replace their software |
| proves it with numbers (SAR, hours, accuracy) | "it looks good" |

In this project you play the FDE. The client is **Al Noor Medical Group (ANMG)**, a fictional multi-specialty hospital network in Saudi Arabia with three branches: Riyadh Main, Jeddah, and Dammam.

> **Important disclaimer:** This is an independent **portfolio project** for a **fictional organisation**, using
> **synthetic data only** — no real patient, payer or claim data is involved, and it is **not a production system**.
> All payer names evoke real Saudi insurers, but the workflows, letters and data are invented demonstrations. There
> is **no integration with NPHIES, CHI, or any real payer.** See [SCOPE.md](SCOPE.md) for the exact scope.

---

## 2. The client's world

Saudi Arabia's healthcare insurance system is regulated by the **Council of Health Insurance (CHI)**. Every private healthcare provider submits claims through **NPHIES (National Platform for Health Insurance and Exchange Services)** — the central eClaims gateway. However, the *settlement remittances* — what the payer actually sends back — arrive outside NPHIES: PDFs, portal exports, email tables, and manual letters. That gap is where the trouble lives.

```mermaid
flowchart LR
    H["🏥 ANMG hospital<br/>treats an insured patient"] -- "1 · claim via NPHIES<br/>+ itemised bill" --> I["🏢 Saudi Payer<br/>(Bupa, Tawuniya, …)"]
    I -- "2 · settlement remittance<br/>'we paid SAR X, cut SAR Y because…'<br/>by email / portal download / PDF" --> M["📧 ANMG Mail Portal"]
    M -- "3 · a clerk reads it" --> C["👩‍💼 Billing clerk"]
    C -- "4 · retypes by hand" --> HIM["💻 ANMG HIMS<br/>billing system"]
```

1. When an insured patient is treated, the hospital submits a **claim** with an **itemised bill** (room rent, doctor fees, tests, medicines, implants) through NPHIES.
2. The **Saudi payer** settles the claim — often **less than billed** — and sends a **remittance advice** via email, PDF, or a downloadable portal report.
3. A clerk opens each remittance, finds the patient in the HIMS, and types the amount paid, the deduction, and the reason by hand.
4. The clerk must also decide whether the deduction is **contractual** (policy-backed) or **recoverable** (worth an appeal) — from memory and experience.

---

## 3. The problem statement

> Saudi payers settle claims in six different remittance formats. ANMG's staff retype every settlement into the HIMS by hand, so reconciliation is slow, full of errors, and most recoverable deductions are never noticed or challenged.

**Why the remittances are hard to handle:** every Saudi payer sends settlements differently.

| Saudi Payer | How it sends a settlement | What makes it hard |
|---|---|---|
| **Bupa Arabia** | PDF letter with a details box | name written surname first: "AL-OTAIBI NOUF" |
| **Tawuniya** | PDF typed letter | **no claim number**, name often misspelt or missing diacritics |
| **Medgulf** | letter typed in the email body | no claim number, abbreviation: "N. Alotaibi" |
| **Walaa Cooperative** | PDF remittance note, one row per patient | several patients in one email (batch settlement) |
| **Arabian Shield** | table in the email body | several patients in one email |
| **Al Rajhi Takaful** | PDF statement with a small table per patient | several patients in one email |

**What it costs the hospital network:**

| Problem | Effect |
|---|---|
| **Slow** | about **5 working days of typing** every month across all three branches |
| **Error-prone** | misspelt Arabic/English names lead to wrong matches; amounts get mistyped |
| **Incomplete** | only about **60 of 300** claims a month get properly reconciled |
| **Money lost** | a recoverable deduction is only challenged if someone notices it; appeal windows are short and easily missed |

**Contractual or recoverable?** Some deductions are allowed by the cooperative insurance policy. Others are worth an appeal.
(The code uses the internal labels `FAIR_CUT` / `UNFAIR_CUT`; the UI shows them as *contractual* and *recoverable*.)

| Contractual deduction (policy allows it) | Recoverable deduction (worth an appeal) |
|---|---|
| Room rent above the policy's daily limit | Investigation charges / tests disallowed |
| Non-covered items (gloves, masks) | Implant cost not payable |
| Co-pay (the patient's share, e.g. 20%) | Treatment deemed "not medically justified" |
| Policy exclusion (pre-existing condition clause) | Charges above the CHI tariff; documents claimed "not submitted" |

### The running example: Nouf Al-Otaibi, claim ANM-1001, payer Bupa Arabia

Billed **SAR 311,600**, paid **SAR 233,200**: a deduction of **SAR 78,400** for *"Investigation charges not
justified"*. The email spells her name as *"NOUF ALOTAIBI"* and has no claim number — only the UHID. Her policy
covers diagnostic tests, so the deduction is **recoverable**, but only if someone finds the remittance, matches it
to the claim, and checks the policy in time.

---

## 4. Saudi-specific context

### CHI and the regulatory framework

- **Council of Health Insurance (CHI)** — the regulator that oversees all health insurance in the Kingdom.
- **NPHIES** — the national eClaims platform (managed by CHI and operated through a concession). All claims *must* pass through NPHIES, but settlement remittances are sent separately by each payer.
- **Cooperative insurance model** — Saudi insurers operate as *takaful* (cooperative) entities. Policy structures (room limits, copay percentages, exclusions for pre-existing conditions or maternity) are standardised by CHI but implemented differently by each payer.
- **ZATCA e-invoicing** — phase two requires integration with ZATCA's platform, but the hospital's billing system still exports itemised bills to insurers in its legacy format.
- **Appeal window** — under CHI regulations, a payer's remittance may be appealed within a fixed period (typically 30 days from the remittance date). Miss the window, and the deduction is permanent.

### Why this is particularly hard for ANMG

- **Three branches** (Riyadh Main, Jeddah, Dammam) each do their own reconciliation. There is no centralised view.
- **Mix of Arabic and English** — some remittances come in Arabic (especially from Al Rajhi Takaful and Arabian Shield), others in English or a mix. Clerks translate on the fly.
- **Patient name matching** — names like "Nouf Al-Otaibi" can be written Al-Otaibi, Al Otaibi, Alotaibi, or N. Al-Otaibi in English, or in Arabic script. The HIMS stores the patient's *Iqama* number and full name, but the remittance rarely includes both.
- **CHI-mandated claim lifecycle** — claims pass through distinct stages (Submitted, Under Review, Approved, Partially Paid, Rejected, Appeal). The HIMS only tracks "SUBMITTED" and "SETTLEMENT ENTERED" — a simplification of real NPHIES statuses.

---

## 5. See it for yourself

Run the systems (see the [README](../README.md)) and settle Nouf's claim by hand:

| Step | Where | What you do |
|---|---|---|
| 1 | **ANMG Mail Portal** | find the Bupa Arabia email about "NOUF ALOTAIBI" and open its PDF |
| 2 | **ANMG HIMS → Patients** | search for the patient: the name on the remittance is misspelt, and there is no claim number |
| 3 | **ANMG HIMS → Claims Register** | open her claim and compare the itemised bill with the remittance |
| 4 | the claim page | type the amount paid, work out the deduction yourself, type the reason |
| 5 | in your head | decide whether the deduction is contractual or recoverable: the HIMS doesn't tell you |

Now imagine doing that for 300 claims a month, in six formats, across three branches.

---

## 6. The AI solution: Tawseem (التسوية)

The FDE's solution to this problem is **Tawseem** — Arabic for "Reconciliation" — an AI-powered integration module that:

1. **Reads** remittance documents (PDFs, email tables, portal exports) using a Pydantic AI agent.
2. **Matches** each remittance to the correct claim in the HIMS (even with misspelt names and missing claim numbers).
3. **Classifies** each deduction as *contractual* or *recoverable* based on policy rules.
4. **Assesses recovery** — a CHI-style denial code, a recommended next action, an estimated recoverable amount, and the appeal deadline (the window is a **demo heuristic**, typically ~30 days).
5. **Drafts** appeal letters for recoverable deductions.
6. **Surfaces** results through an **Operations Dashboard** — a central view across all three branches — with a full **audit trail**.

Tawseem runs inside the systems ANMG already has — it reads from the HIMS export and the Mail Portal API, and writes back to the HIMS settlement table **only after a human approves**. No new system for the staff to learn, and no financial decision is ever made by the AI alone.

---

## 7. Questions an FDE asks next

| Question | Why it matters |
|---|---|
| Which part of this work is reading, and which part is deciding? | reading messy letters and making money decisions need different tools |
| Where does the data already live? | the HIMS has the billed amounts; the Mail Portal has the remittances. Can we read both without changing them? |
| What must never go wrong? | a settled claim must never be overwritten; staff must stay in control |
| How will we prove it works? | on the 30 sample claims: how many are right, how many SAR of recoverable deductions are found |
| How do staff use it every day? | inside the HIMS they already know, not in yet another tool |

Next: **[ARCHITECTURE.md](ARCHITECTURE.md)** shows every component of ANMG's systems.
