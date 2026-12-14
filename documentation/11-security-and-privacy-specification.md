# 11 — Security, Privacy, Safety & Regulatory Specification

- **Project:** PharmaGuard AI
- **Document ID:** PG-DOC-11
- **Version:** 1.0
- **Status:** Phase 0 Baseline
- **Last Updated:** 2026-12-14

---

## 1. Security Baseline (§13.1)

| Control Area | Baseline Requirement |
| :--- | :--- |
| **Password Hashing** | **Argon2id** (`argon2-cffi` / `pwdlib`) with strong work factors; plaintext passwords never logged or stored. |
| **Authentication & Sessions** | Signed HTTP-only secure session cookies or short-lived JWT access tokens + revocable refresh tokens; explicit logout revocation. |
| **Authorization (RBAC)** | Server-side RBAC dependency on every API endpoint following **least privilege** (`Administrator`, `Researcher`, `Analyst`, `Viewer`). |
| **Injection Prevention** | Strict Pydantic input validation/sanitization; SQLAlchemy **parameterized queries only** (no string-interpolated SQL). |
| **Rate Limiting & Abuse** | Request rate limiting on `/auth/login`, `/rag/query`, and compute-heavy endpoints; bounded page sizes (`max 100`). |
| **Secret Management** | Zero secrets in Git; `.env.example` contains placeholders only; rotate any exposed keys immediately. |
| **Transport & Storage Encryption** | TLS enforced in staging/production; encryption at rest for sensitive deployment databases/object storage. |
| **File Upload Security** | Allowlist extensions & MIME types (`.pdf`, `.txt`, `.md`), verify magic bytes, enforce max size (25 MB), store outside web root, sanitize filenames, scan uploads in higher-risk deployments. |
| **Audit Logging** | Immutable `audit_logs` records for login success/failure, role changes, user creation/deactivation, pipeline triggers, document uploads/deletions, and exports. |
| **Supply Chain & Recovery** | Dependency vulnerability scanning (`pip-audit`, `npm audit` in CI) + tested backup/restore drills. |

---

## 2. Privacy Principles (§13.2)

1. **Public / Explicitly Authorized Data First:** Release 1 uses public datasets (`openFDA`, `FAERS`, `RxNorm`, `SIDER`, `PubMed`, `PMC OA`, `ClinicalTrials.gov`) and explicitly authorized user documents.
2. **No Direct Patient Identifiers:** Do not ingest or collect patient names, contact details, national IDs, or identifiable medical records in Release 1.
3. **Document Isolation:** Private documents uploaded to the RAG Assistant are scoped strictly by `owner_user_id` unless explicitly shared via approved visibility controls.
4. **Data Minimization & Retention:** Store only fields needed for analytics and provenance; support deletion of private user uploads and associated chunks/vectors.
5. **Regulatory Readiness Gate:** Before any future deployment involving personal or sensitive health data, conduct a formal privacy impact assessment and review applicable Indian data protection requirements (e.g., DPDP Act) and institutional approvals.

---

## 3. Safety & Regulatory Positioning (§13.3 & §13.4)

- **Classification:** PharmaGuard AI is a **research and analytics prototype**, **not** a validated regulatory pharmacovigilance system, medical device (SaMD), or clinical decision-support system.
- **Guideline Awareness:** While the project studies ICH (e.g., E2B/E2D) and Indian PvPI guidance for terminology and domain literacy, referencing a guideline does **not** constitute regulatory compliance or validation.

### Mandatory Medical-Output Safeguards
Every API response, UI screen, export, and RAG output must enforce:
1. Never provide patient-specific diagnosis or treatment recommendations.
2. Never advise starting, stopping, or changing any medication.
3. Never equate spontaneous report counts with incidence, prevalence, or absolute risk.
4. Never label a statistical disproportionality signal (`PRR`, `ROR`) as confirmed causality.
5. Always surface uncertainty, missingness, bias, and source limitations.
6. Route clinically consequential questions to qualified healthcare professionals and authoritative primary references.
