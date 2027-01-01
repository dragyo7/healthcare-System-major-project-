/** Reading typical Indian prescription lines (N11). Needs no database or server: node tests/test_prescription_line_reading.js */
const assert = require("assert");
const { extractCandidateFields } = require("../Portal Major P/Bhumi/Doctor portal/backend/src/services/prescriptionOcrService");

const FIELDS = ["medicine_name", "dosage", "frequency", "duration", "route", "instructions"];
const read = (text) => extractCandidateFields(text).map((c) => FIELDS.map((f) => c[f]));

const CASES = [
  // text, then one [name, dosage, frequency, duration, route, instructions] per medicine; "" = not written, left for the doctor
  ["1. Metformin 500 mg BD for 30 days after food", ["Metformin", "500 mg", "BD", "30 days", "", "after food"]],
  ["Tab. Crocin 650 1-0-1 x 5 days", ["Crocin 650", "", "1-0-1", "5 days", "Oral", ""]],
  ["Tab. Pan 40 1-0-0 before food", ["Pan 40", "", "1-0-0", "", "Oral", "before food"]],
  ["T. Glycomet GP1 SOS", ["Glycomet GP1", "", "SOS", "", "Oral", ""]],
  ["Inj. Ceftriaxone 1g IV BD", ["Ceftriaxone", "1g", "BD", "", "IV", ""]],
  ["Inj. Ceftriaxone 1g BD", ["Ceftriaxone", "1g", "BD", "", "", ""]],
  ["TAB TELMA H 1 - 0 - 0", ["TELMA H", "", "1-0-0", "", "Oral", ""]],
  ["Cap. Omez 20mg O.D. x 2 weeks", ["Omez", "20mg", "OD", "2 weeks", "Oral", ""]],
  ["Syp. Ascoril 5 ml T.D.S. x5 days", ["Ascoril", "5 ml", "TDS", "5 days", "Oral", ""]],
  ["2) Tab Augmentin 625 mg 1-O-l x 5 days", ["Augmentin", "625 mg", "1-0-1", "5 days", "Oral", ""]], // O and l are common misreads of 0 and 1
  ["Amoxicillin 500 mg + Clavulanic acid 125 mg BD", ["Amoxicillin + Clavulanic acid", "500 mg + 125 mg", "BD", "", "", ""]],
  ["Tab Methotrexate 7.5 mg once weekly", ["Methotrexate", "7.5 mg", "ONCE WEEKLY", "", "Oral", ""]],
  ["Vitamin D3 60000 IU once a week x 8 weeks", ["Vitamin D3", "60000 IU", "ONCE A WEEK", "8 weeks", "", ""]],
  ["Tab Alendronate 70 mg every 7 days", ["Alendronate", "70 mg", "EVERY 7 DAYS", "", "Oral", ""]],
  ["Tab Dolo 650 1-1-1 SOS", ["Dolo 650", "", "1-1-1 SOS", "", "Oral", ""]],
  ["Tab. Pantoprazole 40 mg\n1-0-0 x 10 days before food\nTab. Atorvastatin 10 mg\n0-0-1",
    ["Pantoprazole", "40 mg", "1-0-0", "10 days", "Oral", "before food"], ["Atorvastatin", "10 mg", "0-0-1", "", "Oral", ""]],
  // misreads seen on real images
  ["TAB FOLITRAX 7.5 MG ONCE WEEKLY", ["FOLITRAX", "7.5 MG", "ONCE WEEKLY", "", "Oral", ""]],
  ["TAB FOLITRAX 7 5 MG ONCE WEEKLY", ["FOLITRAX 7 5 MG", "", "ONCE WEEKLY", "", "Oral", ""]], // 7.5 or 5? Left for the doctor
  ["TAB FOLITRAX 7,5 MG ONCE WEEKLY", ["FOLITRAX 7,5 MG", "", "ONCE WEEKLY", "", "Oral", ""]],
  ["‘Tab. Ecosprin 75 mg 0-1-0", ["Ecosprin", "75 mg", "0-1-0", "", "Oral", ""]],
  ["I. Tab. Azithral 500 mg OD x 3 days", ["Azithral", "500 mg", "OD", "3 days", "Oral", ""]],
  ["Tab. Calpol. 650 mg BD", ["Calpol", "650 mg", "BD", "", "Oral", ""]],
  ["TAB THYRONORM 0 MCG OD", ["THYRONORM", "", "OD", "", "Oral", ""]], // a lost digit of 50
  ["BP 130/80 mmHg RBS 142 mg/d!"],
  // not medicines
  ["ST. MARY HOSPITAL\nPatient: Aarav Patel | ID: 1 | Date: 18-10-2026\nDate 1-1-2026\nWt 60 kg BP 120/80 mmHg\nCreatinine 1.2 mg/dl\nReview after 5 days\nDr. Bhumi Sharma, MD"],
  ["Allergic to Aspirin 75 mg\nStop Ibuprofen 400 mg"],
  [""],
];

let failed = 0;
for (const [text, ...expected] of CASES) {
  try {
    assert.deepStrictEqual(read(text), expected);
    console.log(`[PASS] ${JSON.stringify(text).slice(0, 70)}`);
  } catch {
    failed++;
    console.log(`[FAIL] ${JSON.stringify(text)}\n   expected ${JSON.stringify(expected)}\n   got      ${JSON.stringify(read(text))}`);
  }
}
// Typed by the doctor: every line is meant as a medicine, in any case, several on one line
const TYPED = [
  ["Methotrexate 7.5 mg once weekly", [["Methotrexate", "7.5 mg", "ONCE WEEKLY", "", "", ""]]],
  ["Rx: Metformin 500mg twice daily with meals for 30 days, Lisinopril 10mg once daily in the morning for 30 days",
    [["Metformin", "500mg", "TWICE DAILY", "30 days", "", "with meals"], ["Lisinopril", "10mg", "ONCE DAILY", "30 days", "", ""]]],
  ["take dolo 650 1-0-1; digoxin 0.25 mg od", [["dolo 650", "", "1-0-1", "", "", ""], ["digoxin", "0.25 mg", "OD", "", "", ""]]],
  ["warfarin", [["warfarin", "", "", "", "", ""]]]
];
for (const [text, expected] of TYPED) {
  const got = extractCandidateFields(text, { typed: true }).map((c) => FIELDS.map((f) => c[f]));
  if (JSON.stringify(got) !== JSON.stringify(expected)) { failed++; console.log(`[FAIL] typed ${JSON.stringify(text)}\n   got ${JSON.stringify(got)}`); }
}
const unsure = extractCandidateFields("Tab. Crocin 650 1-0-1 x 5 days")[0];
if (!unsure?.is_ambiguous) { failed++; console.log("[FAIL] a line without a written dose must be marked for checking"); }
console.log(`${CASES.length + TYPED.length + 1 - failed} of ${CASES.length + TYPED.length + 1} passed`);
process.exit(failed ? 1 : 0);
