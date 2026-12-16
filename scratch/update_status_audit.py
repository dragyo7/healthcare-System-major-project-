with open('E:/Major Project Code/PROJECT_STATUS.md', 'r', encoding='utf-8') as f:
    content = f.read()

target = "| `node scratch/test_appointment_lifecycle_e2e.js` | Priority 4: Complete Appointment Request, Receptionist Approval, Doctor/Patient Matching Schedule | **8 / 8** | `0` | Full persistent lifecycle: requested -> confirmed, 409 conflict detection, patient cancel |\n"

replacement = target + """| `node scratch/test_patient_credential_security_audit.js` | Independent Audit: Mandatory Unique Password Enforcement & Total Token Removal | **7 / 7** | `0` | Rejects missing/short passwords, enforces unique password hashing, immediate login, rejects legacy default |
| `node scratch/test_multilingual_independent_audit.js` | Independent Audit: 4-Language Matrix Across Medical, Emergency & Discharge Flows | **12 / 12** | `0` | 100% pass across English, Hindi, Marathi, Gujarati with real localized text, citations, and emergency triage |
"""

if target in content:
    content = content.replace(target, replacement)
    with open('E:/Major Project Code/PROJECT_STATUS.md', 'w', encoding='utf-8') as f:
        f.write(content)
    print("Successfully updated PROJECT_STATUS.md")
else:
    print("Target row not found")
