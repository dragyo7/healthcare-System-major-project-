import re

with open('E:/Major Project Code/PROJECT_STATUS.md', 'r', encoding='utf-8') as f:
    content = f.read()

target = "| `node scratch/run_quality_engineering_benchmark.js` | Quality Engineering 55-Query Taxonomy Benchmark (Cat A-K) | **49 / 55 (89.1%)** | `0` | Baseline 36/55 (65.5%) -> Post-Repair 49/55 (89.1%), 22 grounded answers (+83.3%), 0.0% hallucination leakage (DEC-037) |\n"

replacement = target + """| `node scratch/test_priority1_post_discharge.js` | Priority 1: Post-Discharge Assistant Transport Fallback, Grounding, Absent Care Disclosure, Emergency Intercept, BOLA | **5 / 5** | `0` | 100% pass across verified grounded answers, absent wound-care disclosure, emergency intercept, and BOLA rejection |
| `node scratch/test_receptionist_direct_signup_e2e.js` | Priority 2: Direct Receptionist Walk-in Patient Registration Without Activation Tokens | **4 / 4** | `0` | Immediate active status, zero token/activation URL generated, immediate login |
| `node scratch/test_doctor_metrics_e2e.js` | Priority 3: Doctor Patient Access, Authorized Dossiers, Truthful Dashboard Aggregates, BOLA Denial | **5 / 5** | `0` | Live database metrics (48 active meds, 27 followups), no fake strings, 403 BOLA denial |
| `node scratch/test_appointment_lifecycle_e2e.js` | Priority 4: Complete Appointment Request, Receptionist Approval, Doctor/Patient Matching Schedule | **8 / 8** | `0` | Full persistent lifecycle: requested -> confirmed, 409 conflict detection, patient cancel |
"""

if target in content:
    content = content.replace(target, replacement)
    with open('E:/Major Project Code/PROJECT_STATUS.md', 'w', encoding='utf-8') as f:
        f.write(content)
    print("Successfully updated PROJECT_STATUS.md")
else:
    print("Target row not found")
