const path = require("path");
const fs = require("fs");
const { performOcr, extractCandidateFields } = require("../Portal Major P/Bhumi/Doctor portal/backend/src/services/prescriptionOcrService");

const GROUND_TRUTH = [
  {
    medicine_name: "metformin",
    dosage: "500 mg",
    frequency: "BD",
    duration: "30 days",
    route: "Oral",
    instructions: "after food"
  },
  {
    medicine_name: "amlodipine",
    dosage: "5 mg",
    frequency: "OD",
    duration: "15 days",
    route: "Oral",
    instructions: "As directed" // 'oral' in text maps to route: oral, instructions defaults to 'As directed'
  },
  {
    medicine_name: "paracetamol",
    dosage: "650 mg",
    frequency: "TDS",
    duration: "5 days",
    route: "Oral",
    instructions: "with water"
  }
];

const TEST_FILES = [
  { name: "clean_prescription.png", desc: "Clean High-Contrast PNG (0°)" },
  { name: "clean_prescription.jpg", desc: "Clean JPEG (0°)" },
  { name: "rotated_90_prescription.png", desc: "Rotated 90° Clockwise" },
  { name: "rotated_180_prescription.png", desc: "Inverted 180°" },
  { name: "rotated_270_prescription.png", desc: "Rotated 270° Clockwise" },
  { name: "noisy_prescription.png", desc: "Noisy Background / Low Contrast" }
];

async function measureOcrAccuracy() {
  console.log("==========================================================================");
  console.log("    OBJECTIVE OCR FIELD-LEVEL ACCURACY VS SYNTHETIC GROUND TRUTH          ");
  console.log("==========================================================================\n");

  const fields = ["medicine_name", "dosage", "frequency", "duration", "route", "instructions"];
  const totalStats = {
    total_expected_fields: 0,
    total_matched_fields: 0,
    by_field: {
      medicine_name: { expected: 0, matched: 0 },
      dosage: { expected: 0, matched: 0 },
      frequency: { expected: 0, matched: 0 },
      duration: { expected: 0, matched: 0 },
      route: { expected: 0, matched: 0 },
      instructions: { expected: 0, matched: 0 }
    }
  };

  const fileResults = [];

  for (const t of TEST_FILES) {
    const filePath = path.resolve(__dirname, "ocr_test_assets", t.name);
    if (!fs.existsSync(filePath)) {
      console.warn(`File missing: ${filePath}`);
      continue;
    }

    const ocrRes = await performOcr(filePath);
    const candidates = extractCandidateFields(ocrRes.raw_text);

    let fileMatched = 0;
    let fileExpected = GROUND_TRUTH.length * fields.length;

    console.log(`► Evaluating: ${t.name} (${t.desc})`);
    console.log(`  Raw Tesseract Confidence: ${(ocrRes.ocr_confidence * 100).toFixed(1)}%`);
    console.log(`  Orientation Detected: ${ocrRes.detected_orientation}° (Corrected: ${ocrRes.orientation_corrected})`);
    console.log(`  Extracted Candidates Count: ${candidates.length} (Expected: ${GROUND_TRUTH.length})`);

    // Match each ground truth medicine to candidate
    for (const gt of GROUND_TRUTH) {
      const cand = candidates.find(c => c.medicine_name.toLowerCase() === gt.medicine_name.toLowerCase());
      if (!cand) {
        console.log(`  ✗ Missing medicine: ${gt.medicine_name}`);
        for (const f of fields) {
          totalStats.total_expected_fields++;
          totalStats.by_field[f].expected++;
        }
        continue;
      }

      for (const f of fields) {
        totalStats.total_expected_fields++;
        totalStats.by_field[f].expected++;

        const candVal = (cand[f] || "").trim().toLowerCase();
        const gtVal = (gt[f] || "").trim().toLowerCase();

        if (candVal === gtVal) {
          fileMatched++;
          totalStats.total_matched_fields++;
          totalStats.by_field[f].matched++;
        } else {
          console.log(`    - Field Mismatch [${gt.medicine_name}.${f}]: Expected "${gtVal}", Got "${candVal}"`);
        }
      }
    }

    const fileAccuracy = (fileMatched / fileExpected) * 100;
    console.log(`  => File Field-Level Accuracy: ${fileAccuracy.toFixed(1)}% (${fileMatched}/${fileExpected} fields matched)\n`);
    fileResults.push({
      file: t.name,
      confidence: ocrRes.ocr_confidence,
      accuracy: fileAccuracy
    });
  }

  console.log("--------------------------------------------------------------------------");
  console.log("               FIELD-BY-FIELD ACCURACY SUMMARY                            ");
  console.log("--------------------------------------------------------------------------");
  for (const f of fields) {
    const s = totalStats.by_field[f];
    const pct = s.expected > 0 ? ((s.matched / s.expected) * 100).toFixed(1) : 0;
    console.log(`  • ${f.padEnd(16)}: ${pct}% (${s.matched}/${s.expected} matched)`);
  }

  const overallAccuracy = (totalStats.total_matched_fields / totalStats.total_expected_fields) * 100;
  console.log("--------------------------------------------------------------------------");
  console.log(`OVERALL FIELD-LEVEL ACCURACY: ${overallAccuracy.toFixed(1)}% (${totalStats.total_matched_fields}/${totalStats.total_expected_fields})`);
  console.log("==========================================================================\n");
}

measureOcrAccuracy().catch(err => {
  console.error("Accuracy measurement failed:", err);
  process.exit(1);
});
