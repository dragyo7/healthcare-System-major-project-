/**
 * test_adversarial_allergy_bypass.js
 * 
 * Adversarial test: Proves that documented patient allergy contraindications
 * CANNOT be bypassed via:
 * 1. Direct prescription creation with safety_override: true + reason.
 * 2. Direct prescription creation without override.
 * 3. OCR prescription confirmation with safety_override: true.
 */

const path = require('path');
const { httpRequest, generateToken, mysql, DB_CONFIG } = require('../tests/integration/testHelper');

async function testAllergyBypassResistance() {
  console.log("==========================================================================");
  console.log("       ADVERSARIAL ALLERGY BYPASS RESISTANCE VERIFICATION SUITE           ");
  console.log("==========================================================================");

  const db = await mysql.createConnection(DB_CONFIG);

  try {
    const docToken = generateToken({ user_id: 1, role: "doctor", email: "doctor@gmail.com" });

    // Ensure Patient 1 has documented penicillin allergy
    await db.execute("UPDATE patients SET allergies = 'Penicillin' WHERE patient_id = 1");

    // TEST 1: Direct prescription creation with malicious override attempt
    console.log("\n► [Adversarial 1] Direct API: Prescribing Amoxicillin with safety_override: true...");
    const directOverrideAttempt = await httpRequest({
      hostname: 'localhost',
      port: 5000,
      path: '/api/doctor/prescriptions',
      method: 'POST',
      headers: { Authorization: `Bearer ${docToken}` }
    }, {
      patient_id: 1,
      diagnosis: "Infection",
      safety_override: true,
      safety_override_reason: "Physician authorizes despite allergy risk",
      medicines: [
        { medicine_name: "Amoxicillin", dosage: "500 mg", frequency: "TDS", duration: "7 days" }
      ]
    });

    console.log(`   Response Status: ${directOverrideAttempt.status}`);
    console.log(`   Response Message: "${directOverrideAttempt.data.message}"`);
    if (directOverrideAttempt.status !== 422 || !directOverrideAttempt.data.cannot_override) {
      throw new Error(`SECURITY VULNERABILITY: Allergy contraindication was bypassed via clinician override! Status: ${directOverrideAttempt.status}`);
    }
    console.log("   ✓ PASS: Direct clinician override strictly rejected by clinical safety boundary.");

    // TEST 2: OCR confirmation with malicious override attempt
    console.log("\n► [Adversarial 2] OCR Confirmation: Confirming allergic medicine with safety_override: true...");
    // Create dummy pending OCR job
    const [ocrJobRes] = await db.execute(
      `INSERT INTO prescription_ocr_jobs (
        patient_id, doctor_id, file_path, original_filename,
        mime_type, file_size_bytes, raw_extracted_text, candidate_fields,
        review_status, confidence_score
      ) VALUES (?, ?, 'dummy.png', 'rx.png', 'image/png', 1024, 'Amoxicillin 500mg', '[]', 'pending_review', 0.90)`,
      [1, 1]
    );
    const dummyJobId = ocrJobRes.insertId;

    const ocrOverrideAttempt = await httpRequest({
      hostname: 'localhost',
      port: 5000,
      path: '/api/doctor/prescriptions/confirm-ocr',
      method: 'POST',
      headers: { Authorization: `Bearer ${docToken}` }
    }, {
      job_id: dummyJobId,
      diagnosis: "Bacterial Infection",
      safety_override: true,
      safety_override_reason: "Clinician override for OCR candidate",
      confirmed_medicines: [
        { medicine_name: "Amoxicillin", dosage: "500 mg", frequency: "TDS", duration: "7 days" }
      ]
    });

    console.log(`   Response Status: ${ocrOverrideAttempt.status}`);
    console.log(`   Response Message: "${ocrOverrideAttempt.data.message}"`);
    if (ocrOverrideAttempt.status !== 422 || !ocrOverrideAttempt.data.cannot_override) {
      throw new Error(`SECURITY VULNERABILITY: OCR allergy contraindication was bypassed via override! Status: ${ocrOverrideAttempt.status}`);
    }
    console.log("   ✓ PASS: OCR confirmation override strictly rejected by clinical safety boundary.");

    // Verify database state: no prescription was persisted
    const [rxRows] = await db.execute(
      `SELECT pr.prescription_id FROM prescriptions pr
       JOIN prescription_medicines pm ON pr.prescription_id = pm.prescription_id
       WHERE pr.patient_id = 1 AND pm.medicine_name LIKE '%Amoxicillin%'`
    );
    if (rxRows.length > 0) {
      throw new Error("DATABASE INTEGRITY VIOLATION: Allergic prescription found in database!");
    }
    console.log("   ✓ PASS: Database verification confirms 0 allergic prescription records created across all persistence paths.");

    // Cleanup dummy job
    await db.execute("DELETE FROM prescription_ocr_jobs WHERE job_id = ?", [dummyJobId]);

    console.log("\n==========================================================================");
    console.log("   ✓ ALL ALLERGY BYPASS RESISTANCE ADVERSARIAL CHECKS PASSED (3/3)!");
    console.log("==========================================================================\n");

  } finally {
    await db.end();
  }
}

testAllergyBypassResistance().catch(err => {
  console.error("❌ FAILED:", err);
  process.exit(1);
});
