# FDE Case Study — Al Noor Medical Group (Tawseem)

*This is a **portfolio case study for a fictional client**, using **synthetic data only**. It is **not real client
work** and **not a production deployment**. See [SCOPE.md](SCOPE.md) for the precise scope and
[SECURITY.md](SECURITY.md) for the demo's limitations. "ANMG", its patients and its payers are invented to give the
engineering a concrete context.*

---

## 1. The client problem

**Al Noor Medical Group (ANMG)** is a fictional multi-specialty network in Saudi Arabia with three branches
(Riyadh Main, Jeddah, Dammam). It treats insured patients on a direct-billing (cashless) basis and submits ~300
insurance claims a month through **NPHIES**. When payers settle, the **remittances** arrive *outside* NPHIES — as
PDFs, email tables and portal exports from six payers, each in its own format.

A billing clerk, per remittance: opens it, finds the patient in the legacy HIMS (the name is misspelt and the
claim number is often missing), retypes the paid amount, works out the deduction, types the reason, and *guesses*
whether the deduction is contractual or recoverable — then maybe files an appeal before the window closes.

**The pain:** ~5 working days of typing a month; ~60 of 300 claims actually checked; wrong matches from Arabic/
English name spelling; and recoverable money lost whenever a deduction is never noticed or appealed in time.

## 2. Discovery

Rather than "build a hospital system", the FDE watches the work and finds **the highest-value bottleneck**. The
discovery questions and what they found:

| Question | Finding |
|---|---|
| Where does the data already live? | The HIMS has the *billed* side and the itemised bill; the mail portal has the *remittances*. Both are readable — nothing needs to move. |
| What part is reading, and what part is deciding? | Reading messy multi-format documents is the expensive, error-prone work. Deciding fair/recoverable is a **rule**, not a judgement call. |
| What must never go wrong? | Never overwrite a settled claim; never let a machine move money alone; always be able to show *why*. |
| How do we prove value? | Days saved, % of claims reconciled, SAR of recoverable deductions found, and accuracy on a fixed dataset. |
| How will staff actually use it? | Inside the HIMS they already know — not yet another login. |

## 3. Root cause

The hospital's systems were **disconnected by a human**: the only link between the mailbox and the HIMS was the
clerk. Every remittance had to be re-keyed. The formats were unstandardised, the identifiers were unreliable, and
the fair/recoverable test lived only in people's heads. **The bottleneck was not the payer or the HIMS — it was the
manual bridge between them.**

## 4. The proposed solution

The smallest thing that removes the manual bridge while keeping the human in control — **Tawseem**:

1. **Read** each payer e-mail/PDF with a Pydantic-AI agent into a validated object (amounts, reason, category,
   confidence, the exact source quote).
2. **Match** it to the HIMS claim deterministically (claim number when present, else billed amount + a
   spelling-tolerant Saudi name match), flagging uncertain matches for review.
3. **Decide** contractual vs. recoverable with rules; assign a **CHI-style denial code**, a recommended action and
   an estimated recovery.
4. **Draft** the appeal letter for recoverable deductions.
5. **Show** it all in a cross-branch **Operations Dashboard**, and write to the HIMS only when a human approves —
   with a full audit trail.

## 5. Integration constraints

- **Don't replace anything.** Read the HIMS via its existing CSV export and the mailbox via its API; write back
  through the same settlement endpoint a clerk uses.
- **Keep the human gate.** No financial write without approval; the AI's output is always *proposed*.
- **Idempotency.** Re-running must never double-post or overwrite a settled claim (tracked via `processed.json`,
  claim `status`, and the results file).
- **Deterministic money.** The LLM never computes or changes an amount.
- **Bilingual reality.** Documents arrive in English, Arabic, or both, with initial-style and hyphenated names.
- **No fake integrations.** NPHIES/CHI are context; the payers are a demo tool; this is stated everywhere.

## 6. Technical decisions

| Decision | Why |
|---|---|
| Three separate processes (HIMS, mail, payer desk) over HTTP/SMTP | Mirrors the client's real, disconnected estate; forces genuine integration code |
| Pydantic-AI `NativeOutput(Email)` schema | The schema *is* the instruction; validated structured output instead of free text |
| Deterministic `rules.py` + `denials.py` for all money/decisions | Auditable, reproducible, testable; the LLM stays on reading/drafting |
| Tolerant name matching (punctuation/hyphen normalisation, initials) | Real Saudi names ("Al-Otaibi" / "Al Otaibi" / "N. Al-Otaibi") |
| Fuzzy match returns a **confidence**; low confidence is flagged | HITL: uncertain matches go to a person, not silently through |
| `audit_log` table + `entered_by` = `TAWSEEM` vs. clerk | Accountability and traceability |
| Prompt-injection guard around every document | Uploaded payer text is untrusted input |
| Evaluation split: deterministic assertions for money, LLM-judge for semantics only | Never let a model rule on financial correctness |

## 7. Business impact (synthetic demo)

On the demo fleet (30 claims, one AI reconciliation + a human approval), the Operations Dashboard reports, in the
same terms an operations manager uses:

- **~24 of 30 claims auto-reconciled** in one pass (~80% of the clerk's typing removed).
- **Hundreds of thousands of SAR** of deductions surfaced **with a reason and a recoverable/contractual verdict** —
  previously invisible unless someone read every letter.
- A **six-figure SAR estimated recovery** across the recoverable deductions, each with a recommended action and an
  appeal deadline.
- **Every write audited**, and the register never overwritten.

And on the **synthetic evaluation set** (120 claims): 100% matching, denial-classification and financial
correctness, at ~1.6 ms/claim for the deterministic logic.

> All figures are from synthetic data. They illustrate the *shape* of the value, not a measured client outcome.

## 8. Evaluation results

See **[EVALUATION.md](EVALUATION.md)** and `evaluation/report.json`. Headline: deterministic components are exact
(100%), recoverable-detection precision/recall 1.00/1.00, and the only model-scored metric (extraction accuracy) is
opt-in via `--with-llm`.

## 9. Lessons learned

- **The bottleneck is usually a person, not a system.** The integration was the product.
- **Read ≠ decide.** Splitting the LLM (unstructured reading) from deterministic code (money/business rules) made
  the system trustworthy, testable and explainable.
- **Data quality is the hard part.** Most of the engineering was name matching, missing identifiers and duplicate
  handling — not the AI call.
- **Show your work.** Confidence scores, the source quote per field, and the audit trail are what make staff willing
  to trust an automated pass.
- **Label the unknowns.** Appeal windows and recovery odds are heuristics here; pretending otherwise would be the
  fastest way to lose credibility.
- **Keep it small.** A focused, reliable module beats a large, impressive-looking system.
