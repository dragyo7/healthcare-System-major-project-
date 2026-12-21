content = """
### DEC-039: Strict Environment Isolation (Removal of Port-Hopping Fallback) and Mandatory Unique Patient Credentials at Receptionist Intake
- **Date**: October 25, 2026
- **Status**: Implemented & Verified Across Independent Audit
- **Context**:
  - Independent security and reliability audit revealed two critical integration risks in the initial repair:
    1. Automatic port-hopping in `frontend/src/api/client.js` (swapping `:5000` and `:5001` on connection failure) introduced a silent environment-switching vulnerability, where requests intended for the primary production database (`rag_healthcare`) could silently fall back to the test database (`rag_healthcare_test`), or vice versa.
    2. Administrative patient registration via `receptionistController.js:registerPatient` defaulted to a predictable shared password (`patient123`) when omitted from the request, and `Patients.jsx` lacked an explicit password input field.
- **Decision & Architecture**:
  1. **Strict Single-Environment Transport Invariant**:
     - Removed all port-swapping fallback logic in `frontend/src/api/client.js`.
     - Bound the HTTP client exclusively to the explicitly configured `VITE_API_BASE_URL` (or `http://127.0.0.1:5000/api` default).
     - When unreachable, the client throws a clean, classified `isNetworkError` with the exact failed endpoint URL, rendering a clear "Service Unavailable" alert without silent environment hopping.
  2. **Mandatory Unique Credentials at Receptionist Intake**:
     - Refactored `receptionistController.js:registerPatient` to strictly require `password` (string, $\\ge 8$ characters). Requests missing a secure password or providing $<8$ characters return HTTP 400 Bad Request (`field: "password"`).
     - Eliminated the predictable `"patient123"` fallback.
     - Updated `frontend/src/pages/Receptionist/Patients.jsx` to include an "Initial Password * (Min 8 chars)" input in the intake modal, with client-side validation.
     - Similarly hardened `registerDoctor` in `receptionistController.js` to require a secure password upfront and eliminated all activation tokens and URLs.
- **Verification Evidence**:
  - `scratch/test_patient_credential_security_audit.js`: **7 / 7 PASSED (100%)**
    * Missing password: HTTP 400 (`field: "password"`)
    * Weak password (<8 chars): HTTP 400
    * Valid unique password: HTTP 201 Created (zero activation tokens/URLs)
    * Duplicate registration: HTTP 409 Conflict
    * Immediate login with unique password: HTTP 200 OK (valid JWT)
    * Legacy shared default `"patient123"`: HTTP 401 Unauthorized
  - `scratch/test_multilingual_independent_audit.js`: **12 / 12 PASSED (100%)**
    * English, Hindi, Marathi, Gujarati verified across Medical, Emergency, and Post-Discharge instructions.
  - Browser Verification:
    * `unreachable_backend_honest_ui_1792871586357.png`: Proves true clinical safety abstention (`abstained_policy`) is rendered distinctly from transport errors.
    * `transport_failure_honest_badge_1792871453366.png`: Proves grounded post-discharge recovery directives.
  - Primary Database Safety:
    * `rag_healthcare`: 100% UNTOUCHED (176 users, 15 doctors confirmed).
"""

with open('E:/Major Project Code/DECISIONS.md', 'a', encoding='utf-8') as f:
    f.write(content)
print("Successfully appended DEC-039 to DECISIONS.md")
