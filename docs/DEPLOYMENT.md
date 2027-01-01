# DEPLOYMENT SPECIFICATION & RELEASE GATES

> **Update (2026-12-31, DEC-106).** The app no longer uses the 2,204-passage template index described in this document. All retrieval runs on the real passages in `data/corpus_real` (40,490: DailyMed 36,745, MedlinePlus 3,577, CDC 46, Government of India 122). The old index stays on disk only to reproduce earlier measurements.

> **Environment Separation, Network Topology, Supabase Google OAuth & Staging Runbook**  
> **Project**: Modular AI-Powered Multilingual Clinical Decision Support System (CDSS)  
> **Scope**: Local Synthetic Demo vs. Private Synthetic Staging vs. Cloud Production vs. Real Clinical Use  

---

## 1. Deployment Topology & Boundaries

```text
               [PUBLIC / PRIVATE STAGING CLIENT INGRESS]
                                   │
                                   ▼
              TLS REVERSE PROXY (Port 443 / HTTPS + HSTS)
           [Caddy / Nginx — deploy/Caddyfile.staging.example]
                                   │
                                   ▼ (Loopback HTTP + X-Forwarded-Proto)
                 EXPRESS EHR / CDS GATEWAY (127.0.0.1:5000)
          • Serves production frontend/dist (SERVE_FRONTEND_DIST=true)
          • Security Headers, HSTS, Trust Proxy & Strict CORS
          • Bounded Request Limits (2MB) & Auth Rate Limiting
          • Server-Side Supabase OAuth Verification & Audited MySQL Linking
          • Server-Side RBAC, BOLA Guards & PII Stripping Boundary
                                   │
       ┌───────────────────────────┴───────────────────────────┐
       │ (Private Loopback TCP)                                │ (Private Loopback HTTP)
       ▼                                                       ▼
MySQL DATABASE (127.0.0.1:3306)                     FASTAPI CDS ENGINE (127.0.0.1:8000)
• Staging DB: rag_healthcare_staging                • Strictly unreachable from public ingress
• Least-privilege user: cdss_staging_app            • Frozen RAG V2.10 Core (Default)
• Separate migrator: cdss_staging_migrator          • Opt-in Candidate Bundle (x-cds-corpus-target)
• Clinical EHR + supabase_identity_links            • Fail-closed grounding verifier
```

---

## 2. Environment Comparison Matrix

| Security / Operational Control | Local Synthetic Demo | Private Synthetic Staging | Public Cloud Production |
| :--- | :---: | :---: | :---: |
| **Express Gateway (`5000`/`5001`)** | Bound to `127.0.0.1` | Bound to `127.0.0.1:5000` behind TLS proxy | Behind Cloud Load Balancer / WAF |
| **FastAPI CDS (`8000`)** | Bound to `127.0.0.1` | Strictly private loopback (`127.0.0.1:8000`) | Private VPC / Service Mesh |
| **MySQL Database (`3306`)** | `rag_healthcare_test` | Isolated `rag_healthcare_staging` (`127.0.0.1`) | Managed Cloud SQL (Private IP, SSL) |
| **Transport Layer Security** | HTTP (localhost) | HTTPS / HSTS (`deploy/Caddyfile.staging.example`) | Managed ACM / Cloud TLS 1.3 |
| **Frontend Demo Shortcuts** | Visible in `import.meta.env.DEV` only | Stripped from Vite `dist/` production build | Stripped from Vite `dist/` build |
| **Patient Activation / Reset Links** | Dev echo allowed when `ENABLE_DEV_LOCAL_ACTIVATION_LINKS=true` | Out-of-band only (`ENABLE_DEV_LOCAL_ACTIVATION_LINKS=false`) | Verified Transactional Provider (SES/SMTP) |
| **Database Credentials** | Local test user | Least-privilege DML user (`cdss_staging_app`); separate migrator | Rotated IAM / Secrets Manager user |
| **Google OAuth (Supabase)** | Optional PKCE via `/auth/callback` | Patient-only explicit link or single-use invite | Patient-only explicit link + verified domain |
| **Telehealth Call / Video** | Paused without LiveKit credentials | Explicitly paused (`ENABLE_TELEHEALTH=false`) | Dedicated LiveKit deployment |

---

## 3. Supabase Project & Google OAuth (PKCE) Configuration

### 3.1 Verified Supabase Project State
- **Project Name**: Healthcare AI Platform
- **Project Ref**: `gwxguynsouufxyervdgh`
- **Project URL**: `https://gwxguynsouufxyervdgh.supabase.co`
- **Region**: `ap-south-1`
- **Verified Status**: `ACTIVE_HEALTHY` (Postgres 17.6.1.147); HTTPS `/auth/v1/settings` responds over TLS.
- **Provider State**: `external.google` is currently `false` (disabled) until Google Cloud OAuth credentials are entered in the Supabase Dashboard.

### 3.2 Exact Redirect & Callback Allow-List (PKCE)
Supabase Auth uses PKCE (`flowType: "pkce"`, `detectSessionInUrl: true`) with exact origin matching (note: `localhost` and `127.0.0.1` are distinct browser origins and must not be mixed during a single OAuth flow).

Configure under **Supabase Dashboard → Authentication → URL Configuration**:
- **Site URL**: `https://<STAGING_HOSTNAME>` (or `http://localhost:5173` during local-only testing)
- **Additional Redirect URLs**:
  - `http://localhost:5173/auth/callback`
  - `http://127.0.0.1:5173/auth/callback`
  - `https://<STAGING_HOSTNAME>/auth/callback`

Configure under **Google Cloud Console → Google Auth Platform → Clients (Web application)**:
- **Authorized JavaScript origins**:
  - `http://localhost:5173`
  - `http://127.0.0.1:5173`
  - `https://<STAGING_HOSTNAME>`
- **Authorized redirect URIs**:
  - `https://gwxguynsouufxyervdgh.supabase.co/auth/v1/callback`

### 3.3 Security & Identity Linking Invariants
1. **Server-Side Session Verification**: Express verifies the Supabase access token against `${SUPABASE_URL}/auth/v1/user` using the public `SUPABASE_PUBLISHABLE_KEY` / `SUPABASE_ANON_KEY`. No `service_role` key or Google client secret is stored in the frontend, backend, repo, or logs.
2. **Explicit Audited Linking Only**: `supabase_identity_links` and `supabase_identity_audit_log` (Migration `013`) bind a verified `supabase_user_id` to an eligible MySQL `users` row strictly via:
   - Authenticated patient linking (`POST /api/auth/supabase/link`), or
   - Single-use hospital activation invitation (`POST /api/auth/patient/activate-google`).
3. **Zero Auto-Link / Zero Staff Escalation**: Matching email alone never links an account. Google claims (`user_metadata`, `app_metadata.role`) never grant Doctor or Receptionist access.
4. **Raw Token Hygiene**: Single-use activation invitation tokens remain in client `sessionStorage` across the OAuth redirect and are never placed in OAuth `redirectTo` query parameters or logs.
5. **Session & Disablement Semantics**: Unlinking (`DELETE /api/auth/supabase/link`) blocks future Google sign-ins immediately without retroactively revoking already-issued Express JWTs. Disabling a patient account (`users.account_status = 'disabled'`) is checked in real time by both login/exchange handlers and `authenticatePatient` middleware.

---

## 4. Environment Variables & Secrets Registry (Names Only)

Never commit populated `.env` files, Google Client Secrets, Supabase `service_role` keys, or passwords to Git. Inject all secrets from the host secret store at runtime.

### 4.1 Express EHR Gateway (`deploy/.env.staging.backend.example`)
- **Server / Proxy**: `NODE_ENV`, `HOST`, `PORT`, `TRUST_PROXY`, `SERVE_FRONTEND_DIST`, `PUBLIC_APP_URL`, `ALLOWED_ORIGINS`
- **Database (Runtime Least-Privilege)**: `DB_HOST`, `DB_PORT`, `DB_NAME` (`rag_healthcare_staging`), `DB_USER` (`cdss_staging_app`), `DB_PASSWORD` *(secret)*
- **Database (Separate Migration Account)**: `MIGRATION_DB_USER` (`cdss_staging_migrator`), `MIGRATION_DB_PASSWORD` *(secret)*, `ALLOW_STAGING_MIGRATIONS`
- **Auth & Signing**: `JWT_SECRET` *(secret, min 32 chars, non-default)*
- **Supabase Verification**: `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY` (or `SUPABASE_ANON_KEY`)
- **Out-of-Band Link Delivery**: `ENABLE_DEV_LOCAL_ACTIVATION_LINKS` (`false` in staging), `OUT_OF_BAND_DELIVERY_WEBHOOK_URL`, `OUT_OF_BAND_DELIVERY_TOKEN` *(secret)*
- **Paused Telehealth**: `ENABLE_TELEHEALTH` (`false` in staging)
- **Private CDS Bridge & RAG**: `FASTAPI_CDS_URL` (`http://127.0.0.1:8000`), `RAG_USE_CANDIDATE_INDEX` (`0`), `INGESTION_AUDIT_SECRET` *(secret)*

### 4.2 Unified Frontend Build (`deploy/.env.staging.frontend.example`)
- `VITE_API_URL`, `VITE_API_BASE_URL` (staging HTTPS origin)
- `VITE_SUPABASE_URL`, `VITE_SUPABASE_PUBLISHABLE_KEY` (or `VITE_SUPABASE_ANON_KEY`)
- `VITE_CDS_CORPUS_TARGET` (`baseline`)
- `VITE_ENABLE_TELEHEALTH` (`false`)

---

## 5. Staging Provisioning & Startup Procedure

1. **Provision Isolated Staging MySQL Database & Least-Privilege User**:
   - Execute [deploy/mysql_staging_setup.sql](file:///e:/Major%20Project%20Code/deploy/mysql_staging_setup.sql) with administrative MySQL credentials after substituting strong passwords from your secret store.
   - Apply schema migrations (`000`–`015`) using the separate migration account:
     ```powershell
     $env:ALLOW_STAGING_MIGRATIONS = "true"
     $env:DB_NAME = "rag_healthcare_staging"
     $env:MIGRATION_DB_USER = "cdss_staging_migrator"
     $env:MIGRATION_DB_PASSWORD = "<FROM_SECRET_STORE>"
     node scripts/run_staging_migrations.js
     ```
2. **Build Production Frontend Bundle (Demo Shortcuts Stripped)**:
   ```powershell
   npm --prefix frontend run build
   ```
3. **Start Private FastAPI CDS Engine (`127.0.0.1:8000`, Frozen V2.10 Default)**:
   ```powershell
   python -m uvicorn rag_module.api:app --host 127.0.0.1 --port 8000
   ```
4. **Start Express Gateway (`127.0.0.1:5000`, Serving `frontend/dist` & `/api`)**:
   - Load staging runtime variables (`NODE_ENV=production`, `SERVE_FRONTEND_DIST=true`, `ENABLE_DEV_LOCAL_ACTIVATION_LINKS=false`, `ENABLE_TELEHEALTH=false`, `DB_USER=cdss_staging_app`, `DB_NAME=rag_healthcare_staging`) and run:
   ```powershell
   node "Portal Major P/Bhumi/Doctor portal/backend/server.js"
   ```
5. **Start TLS Reverse Proxy (`:443` $\to$ `127.0.0.1:5000`)**:
   - Use [deploy/Caddyfile.staging.example](file:///e:/Major%20Project%20Code/deploy/Caddyfile.staging.example) or [deploy/nginx.staging.conf.example](file:///e:/Major%20Project%20Code/deploy/nginx.staging.conf.example) configured for your staging hostname and TLS certificate.

---

## 6. Health Checks & Verification Probes

Run after starting staging services (never expose FastAPI `8000` or MySQL `3306` externally):

1. **Private FastAPI Readiness (loopback only)**:
   - `GET http://127.0.0.1:8000/health` $\to$ HTTP `200`, `"status": "healthy"`, `"index_ready": true`
   - `GET http://127.0.0.1:8000/ready` $\to$ HTTP `200`, `"corpus_mode": "baseline"` (2,204 chunks)
2. **Express Gateway Health (behind HTTPS)**:
   - `GET https://<STAGING_HOSTNAME>/api/health` $\to$ HTTP `200`, `"status": "healthy"`, `"services.database": "connected"` (note: `database_name` is suppressed when `NODE_ENV=production`)
   - `GET https://<STAGING_HOSTNAME>/ready` $\to$ HTTP `200`
3. **Security & Isolation Checks**:
   - Confirm `frontend/dist/assets/*.js` contains zero occurrences of `Quick Demo Accounts`, `doctor123`, `patient123`, `receptionist123`, `service_role`, or `JWT_SECRET`.
   - Confirm `POST /api/patient/appointments/:id/consultation/token` returns `code: "TELEHEALTH_PAUSED"`.
   - Confirm unlinked Google sign-in returns HTTP `403` (`GOOGLE_ACCOUNT_NOT_LINKED`).

---

## 7. Rollback Procedures

### 7.1 RAG Baseline Rollback (Zero-Downtime)
- Primary system default is **HARD FROZEN at Commit `497a547`** (2,204 chunks, `data/faiss_index/index_v2.bin`).
- Candidate bundle (`candidate-v2.12.4-batch2-amox-suspension-548`) is strictly opt-in via `x-cds-corpus-target: candidate` or `RAG_USE_CANDIDATE_INDEX=1`.
- To revert to frozen baseline immediately: ensure `RAG_USE_CANDIDATE_INDEX=0` and omit `x-cds-corpus-target: candidate`. Verify via `node scratch/test_baseline_rollback.js`.

### 7.2 Auth / Staging Rollback
1. **Disable Google OAuth Login Immediately**: Unset `SUPABASE_URL` / `SUPABASE_PUBLISHABLE_KEY` on Express (or disable Google provider in Supabase Dashboard). Password login and single-use token activation continue functioning unaffected.
2. **Revert Migration `013` (if required on staging DB)**:
   - Execute [migrations/013_rollback.sql](file:///e:/Major%20Project%20Code/migrations/013_rollback.sql) using `MIGRATION_DB_USER`, remove `013_add_supabase_identity_links.sql` from `schema_migrations`, and redeploy prior Express/Frontend build artifact.
3. **Restore Prior Frontend/Backend Release**: Re-point reverse proxy or redeploy previous tagged build without modifying `rag_healthcare` or `rag_healthcare_test`.

---

## 8. Remaining Dashboard / Hosting Actions (When Provisioning Live Target)
1. **Google Cloud Auth Platform**: Create Web OAuth Client ID/Secret with Authorized JavaScript Origins and `https://gwxguynsouufxyervdgh.supabase.co/auth/v1/callback`.
2. **Supabase Dashboard (`gwxguynsouufxyervdgh`)**: Enable Google provider with the Google Client ID/Secret, and add local + staging `/auth/callback` URLs under **Authentication → URL Configuration**.
3. **Private Staging Host**: Provision private HTTPS hostname/TLS certificate, inject staging runtime secrets into host secret manager, run `deploy/mysql_staging_setup.sql` + `scripts/run_staging_migrations.js`, and configure an email/SMS webhook for `OUT_OF_BAND_DELIVERY_WEBHOOK_URL` when ready to replace `unverified_no_provider`.
