// The doctor's chat panel must list the same medicines the safety check receives (DEC-113).
// node tests/unit/test_recorded_medicines.mjs
import assert from "node:assert";
import { createRequire } from "node:module";
import { recordedMedicines } from "../../frontend/src/utils/formatters.js";
const { sanitizePatientContext } = createRequire(import.meta.url)("../../Portal Major P/Bhumi/Doctor portal/backend/src/services/cdsBridgeService.js");

// Newest first, as the API sends them. Warfarin is in the fifth prescription: the panel used to stop after three.
const rows = [["Lisinopril", "10mg"], ["Amlodipine", "5mg"], ["amlodipine", "10mg"], ["Atorvastatin", "20mg"], ["Warfarin", "5 mg"], ["Aspirin", "75 mg"]];
const shown = recordedMedicines([...rows.map(([medicine_name, dosage]) => ({ medicines: [{ medicine_name, dosage }] })), { medicines: [] }]);
const checked = sanitizePatientContext({ patient: {}, prescriptions: rows.map(([medicine_name, dosage]) => ({ medicine_name, dosage })) }).active_medications;

assert.deepEqual(shown.map((m) => `${m.medicine_name} ${m.dosage}`), checked);
assert.ok(checked.includes("Warfarin 5 mg"));
assert.deepEqual(recordedMedicines(undefined), []);
// Stopped once, then prescribed again: current. Stopped and not prescribed again: not listed (DEC-116)
assert.deepEqual(recordedMedicines([
  { medicines: [{ medicine_name: "Aspirin", dosage: "75 mg" }] },
  { medicines: [{ medicine_name: "aspirin", dosage: "150 mg", stopped_on: "2026-12-01" }, { medicine_name: "Warfarin", stopped_on: "2026-12-01" }] }
]).map((m) => m.dosage), ["75 mg"]);
console.log("recorded medicines checks pass");
