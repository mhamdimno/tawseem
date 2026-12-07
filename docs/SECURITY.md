# Security Architecture - Tawseem

## Overview

Tawseem is a portfolio/demo project, not a production healthcare system. This document describes the security architecture implemented in the demo and its known limitations.

## Implemented Security Measures

### 1. Synthetic Data Only
- All patient data is synthetic. No real patient information, PII, or health records are used.
- All claims data is generated programmatically with fictional identifiers.
- All insurer/payer data uses fictional organizations.
- All iqama/National ID numbers in seed data are randomly generated and do not correspond to real individuals.

### 2. PII Masking
- Patient names are synthetic Saudi and expatriate names.
- Phone numbers use randomly generated format numbers (05X XXX XXXX).
- Policy numbers use a fictional format: `POL/XXXXXXXX`.
- No real addresses, email addresses, or contact information.

### 3. Role-Based Access Control

The demo implements a simple RBAC model:

| Role | Access |
|------|--------|
| Billing Clerk (SAH-002) | Full HIMS access: patients, claims, reconciliation, dashboard |
| Insurer (via Saudi Payer Desk) | Read-only access to their own claims, can send settlement emails |
| Unauthenticated | No system access |

### 4. Audit Logging
- All settlement entries record `entered_by` (clerk ID `SAH-002` or `TAWSEEM` for automated)
- All settlements record `entered_at` timestamp
- Every financial change is appended to the `audit_log` table (who, action, claim, detail, timestamp) and is
  visible at `GET /api/audit` / on the Operations Dashboard
- The reconciliation process logs every match attempt
- Processed email IDs are tracked in `processed.json`

### 5. Secure Secrets Management
- API keys are stored in `.env` file (not committed to git)
- `.env` is in `.gitignore`
- Keys are loaded at runtime using `python-dotenv`
- No hardcoded credentials in source code

### 6. Human Approval for Financial Operations
- AI extracts and matches insurance settlement data
- AI classifies deductions as contractual/recoverable
- AI drafts appeal letters
- **Humans must approve all financial updates** via the "Post to Claims Register" button
- Claims already settled (by hand or earlier runs) are never overwritten

### 7. Prompt Injection Protection
- AI agents process pre-extracted PDF text and email bodies as **untrusted data**: the reader wraps each document in
  `<<<DOCUMENT … DOCUMENT>>>` markers and the system prompt instructs the model to treat it as data only, ignore any
  instructions inside it, and never reveal prompts/keys or move money
- Output is validated through Pydantic models (structured output); out-of-range values (e.g. a confidence of `95`
  or `1e6`) are normalised deterministically
- Financial calculations use deterministic rule-based code, not AI

### 8. Output Validation
- AI extracted amounts are validated against deterministic rules
- Deduction calculations are verified: `billed = paid + deduction`
- Claim matching uses similarity thresholds (minimum 0.8 score)
- Tolerance threshold prevents false alarms on minor (< SAR 100) differences

### 9. Read-Only Connectors
- Connectors to the HIMS and mailbox are read-only
- The AI pipeline never writes directly to the database
- Writing happens only through the human-approved "Post" action

### 10. No Automatic Financial Decisions
- The AI never independently modifies financial records
- All AI outputs are proposed values requiring human review
- Appeal letters are drafts requiring human review before sending

## Known Security Limitations (Demo)

| Limitation | Impact | Mitigation |
|-----------|--------|------------|
| No authentication on API endpoints | Anyone can read/write data in the running demo | Demo only; production would use OAuth2 + JWT |
| No HTTPS | Data in transit is unencrypted | Demo only; production requires TLS |
| SQL injection prevention via parameterized queries | Adequate for SQLite | All queries use `?` parameter binding |
| No encryption at rest | SQLite file is unencrypted | Contains only synthetic data |
| No rate limiting | API can be called repeatedly | Demo only |
| Simple session management | Flask's default signed cookie | Demo only |
| No input sanitization on HTML pages | Uses `esc()` helper for output encoding | Adequate for demo |
| No CORS configuration | Not needed for same-origin demo | Restrict in production |

## Data Flow Security

```
Insurer Email (external SMTP)
    ↓
Mail Portal (local SMTP server)
    ↓
Tawseem reads email text + PDF (read-only connector)
    ↓
AI extracts settlement data (Pydantic-validated output)
    ↓
Rules engine matches + classifies (deterministic, no AI)
    ↓
Results presented in HIMS for human review
    ↓
Human approves → results posted to database (audited)
    ↓
Appeal letters drafted as drafts (human reviews before sending)
```

## Recommendation for Production

For a real production deployment, the following security controls should be added:

1. **Authentication**: OAuth2/OIDC with SAML for Saudi healthcare (NAFIS compliance)
2. **Authorization**: RBAC with NPHIES integration for user roles
3. **Encryption in transit**: TLS 1.3 for all HTTP and SMTP connections
4. **Encryption at rest**: AES-256 for database and file storage
5. **Audit**: Full audit trail to SIEM with NPHIES-compatible logging format
6. **Data residency**: All data stored within KSA (Saudi Arabia) borders
7. **PDPL compliance**: Saudi Personal Data Protection Law compliance

## Disclaimer

This is a portfolio demonstration project. It is not intended for production use with real patient data. Security measures are implemented for educational purposes and do not constitute a complete security architecture for healthcare systems.
