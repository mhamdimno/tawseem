# Scope & Honesty Statement

This page exists so the project is never misrepresented — in a repo, on a CV, or in an interview.

## What this is

A **self-initiated Forward Deployed Engineering portfolio project**. It takes a realistic Saudi healthcare
revenue-cycle problem and shows, end to end, how an FDE could solve it with a small, well-integrated AI system.

- The **client — "Al Noor Medical Group" (ANMG) — is fictional.** It exists only to give the work a concrete context.
- **All data is synthetic**: patients, payers, claims, remittances, amounts. No real patient data, no real payer
  correspondence, no confidential information of any kind.
- The **payors, clinician names, addresses and identifiers are fabricated**; resemblance to real organisations or
  people is coincidental.
- It is a **personal project**, built for learning and demonstration — **not commissioned, not deployed, and not
  built for any real organisation.**

## What this is *not*

- ❌ **Not a production system.** It runs on the Flask development server, with no authentication, no TLS and no
  encryption at rest. See [SECURITY.md](SECURITY.md) for the full list of limitations.
- ❌ **Not real client work**, and **not** a record of client results.
- ❌ **Not integrated with NPHIES, CHI, or any real payer.** Those names appear only as *domain context* to frame the
  problem. There is no connection to any real system, and no such claim is made anywhere.
- ❌ **Not a medical or financial decision-maker.** All outputs are proposed for human review.

## What is genuinely implemented (runs for real)

| Area | Reality |
|---|---|
| The three simulated systems | Real separate processes talking over HTTP and SMTP (billing HIMS, mail portal, payer desk) |
| The AI extraction | A real Pydantic-AI agent (DeepSeek V4.1 Flash via tokenharbor, with OpenRouter/OpenAI fallback) reading real generated PDF/email text into a validated schema |
| Matching, classification, denial codes, recovery maths | Deterministic code (`rules.py`, `denials.py`) — auditable and reproducible; the LLM never computes money |
| Human-in-the-loop | A real approval gate before any database write, with an audit trail |
| Evaluation | A real deterministic harness with written methodology and its limits |
| Tests | A real, passing test suite |

## Data, privacy and safety

- Synthetic data only; no PII of real people; identifiers are randomly generated.
- Secrets live in a git-ignored `.env` (never committed); `.env.example` documents the required variables.
- The AI's document input is treated as untrusted (prompt-injection guard), and its output is validated before use.
- The recovery probabilities and appeal window are **demo heuristics**, clearly labelled — **not** CHI regulations.

## How to describe this on a CV or in an interview

Say it plainly:

> *"It's a personal FDE portfolio project. The hospital network and all the data are synthetic — it's not real client
> work and not a production system. The engineering is real: I simulated the client's existing systems, integrated an
> LLM for document reading, kept all the financial logic deterministic, added a human-approval gate and an audit
> trail, and wrote an evaluation harness and tests."*

What makes it strong is the **judgement and trade-offs** (LLM for reading, deterministic rules for money, human
approval for writes, honest evaluation), not an implied deployment. Owning the scope is a signal of seniority;
overclaiming is the fastest way to lose credibility in one question.

## Limitations (short list)

- Small synthetic dataset; proves the logic, not field accuracy.
- Extraction quality depends on the model and the real document; scanned/image PDFs are out of scope.
- No authentication, TLS, or encryption in the demo.
- Recovery/appeal figures are heuristics, not regulatory values.
