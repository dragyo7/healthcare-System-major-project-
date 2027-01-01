/**
 * Saving a prescription: real controller + real Python screening, with only the database faked (DEC-073).
 * Needs no MySQL and starts its own screening service.   node tests/test_prescription_save_safety.js
 */
const { spawn } = require("child_process");
const path = require("path");
const assert = require("assert");

const root = path.resolve(__dirname, "..");
const src = path.join(root, "Portal Major P/Bhumi/Doctor portal/backend/src");
const port = process.env.TEST_SCREEN_PORT || "8017";
process.env.CDS_SERVICE_URL = `http://127.0.0.1:${port}`;

let patient = { allergies: "", active: [] };
let saved = null;
const execute = async (sql, args = []) => {
  if (sql.includes("GET_LOCK")) return [[{ acquired: 1 }]];
  if (sql.includes("SELECT allergies")) return [[{ gender: null, pregnancy_status: null, egfr: null, ...patient }]];
  if (sql.includes("MAX(pr.prescription_date)")) return [patient.active.map((medicine_name) => ({ medicine_name }))];
  if (sql.includes("UPDATE patients")) { saved = { sql, args }; return [{ affectedRows: 1 }]; }
  if (sql.includes("INSERT INTO prescriptions")) { saved = { notes: args[3], reason: args[4] }; return [{ insertId: 1 }]; }
  if (/^\s*INSERT|RELEASE_LOCK/.test(sql)) return [{ affectedRows: 1 }];
  if (sql.includes("FROM prescriptions") || sql.includes("medical_history")) return [[]];
  throw new Error(`Unexpected SQL: ${sql}`);
};
const nothing = async () => {};
const stub = (file, exports) => {
  const id = require.resolve(path.join(src, file));
  require.cache[id] = { id, filename: id, loaded: true, exports };
};
stub("config/db", { execute, getConnection: async () => ({ execute, beginTransaction: nothing, commit: nothing, rollback: nothing, release() {} }) });
stub("services/doctorAuthorizationService", { getDoctorByUserId: async () => ({ doctor_id: 1 }), isDoctorAuthorizedForPatient: async () => true });
const controller = require(process.env.TEST_CONTROLLER || path.join(src, "controllers/doctorController"));

const call = (handler, body) => new Promise((resolve, reject) => {
  const res = { status(c) { this.code = c; return this; }, json(data) { resolve({ status: this.code, data }); } };
  handler({ user: { user_id: 1 }, headers: {}, body }, res).catch(reject);
});
const save = (name, p, reason, dose = { dosage: "1 tablet", frequency: "Once daily" }) => {
  patient = { allergies: "", active: [], ...p };
  saved = null;
  return call(controller.createPrescription, {
    patient_id: 1, medicines: [{ medicine_name: name, ...dose }], safety_override: Boolean(reason), safety_override_reason: reason
  });
};

const tests = {
  "confirmed allergy blocks and a reason cannot override it": async () => {
    const r = await save("Amoxicillin 500mg", { allergies: "Penicillin allergy" }, "patient insists on it");
    assert.deepStrictEqual([r.status, r.data.cannot_override, saved], [422, true, null]);
  },
  "members only the old Node list knew still block": async () => {
    for (const [drug, allergies] of [["Cloxacillin", "penicillin"], ["Ecosprin", "NSAID"], ["Meloxicam", "aspirin"], ["Simvastatin", "statin"], ["Keflex", "cephalexin"]]) {
      const r = await save(drug, { allergies });
      assert.strictEqual(r.data.cannot_override, true, `${drug} with ${allergies}: ${JSON.stringify(r)}`);
    }
  },
  "misspelt allergy needs a written reason, which is recorded": async () => {
    const r = await save("Amoxicillin", { allergies: "Penicilin" });
    assert.deepStrictEqual([r.status, r.data.rule_id, r.data.safety_override_required, saved], [422, "ALLERGY_REVIEW_RULE", true, null]);
    const again = await save("Amoxicillin", { allergies: "Penicilin" }, "Confirmed: no penicillin allergy");
    assert.strictEqual(again.status, 201);
    assert.ok(saved.reason.includes("Confirmed: no penicillin allergy"));
    assert.ok(!String(saved.notes).includes("Confirmed"), "the reason must stay out of the notes patients can read (DEC-096)");
  },
  "medicine we cannot fully check, with a recorded allergy, needs a reason": async () => {
    const r = await save("Zerodol-P", { allergies: "NSAIDs" });
    assert.deepStrictEqual([r.status, r.data.rule_id, saved], [422, "ALLERGY_REVIEW_RULE", null]);
    const again = await save("Zerodol-P", { allergies: "NSAIDs" }, "Checked with the pharmacist");
    assert.strictEqual(again.status, 201);
  },
  "major interaction is caught under Indian brand names": async () => {
    for (const name of ["Combiflam", "Ecosprin 75", "Aspirin"]) {
      const r = await save(name, { active: ["Warfarin 5mg"] });
      assert.deepStrictEqual([r.status, r.data.safety_override_required, saved], [422, true, null], `${name}: ${JSON.stringify(r)}`);
    }
  },
  "unchecked pair does not block saving": async () => {
    assert.strictEqual((await save("Clarithromycin", { active: ["Warfarin"] })).status, 201);
  },
  "pair the label says not to combine needs a written reason": async () => {
    for (const [name, active] of [["Sildenafil 50mg", "Nitroglycerin"], ["Clarithromycin", "Simvastatin"], ["Rizatriptan", "Selegiline"]]) {
      const r = await save(name, { active: [active] });
      assert.deepStrictEqual([r.status, r.data.rule_id, r.data.safety_override_required, saved], [422, "LABEL_WARNING_RULE", true, null], `${name}: ${JSON.stringify(r)}`);
      assert.ok(r.data.label_warnings[0].label_quote);
      const again = await save(name, { active: [active] }, "Cardiologist advised, monitoring");
      assert.strictEqual(again.status, 201);
      assert.ok(saved.reason.includes("Cardiologist advised"));
    }
  },
  "a label warning about this patient needs a written reason": async () => {
    for (const [name, p, dose] of [["Warfarin", { gender: "female", pregnancy_status: "pregnant" }], ["Metformin", { egfr: "22.0" }], ["Metformin", {}, { dosage: "1000 mg", frequency: "TDS" }]]) {
      const r = await save(name, p, undefined, dose);
      assert.deepStrictEqual([r.status, r.data.rule_id, r.data.safety_override_required, saved], [422, "PATIENT_LABEL_RULE", true, null], `${name}: ${JSON.stringify(r)}`);
      assert.ok(r.data.message.includes(r.data.patient_warnings[0].label_quote));
      assert.strictEqual((await save(name, p, "Specialist advised, monitoring", dose)).status, 201);
    }
  },
  "screening uses the recorded facts and the dose on the form": async () => {
    patient = { allergies: "", active: ["Sildenafil"], gender: "female", egfr: "45.0" };
    const { data } = await call(controller.screenPrescriptionSafety, {
      patient_id: 1, candidate_medications: ["Metformin", "Tadalafil"], medicines: [{ medicine_name: "Metformin", dosage: "1000 mg", frequency: "TDS" }]
    });
    assert.deepStrictEqual(data.patient_notes.filter((n) => n.medication === "Metformin").map((n) => [n.check, n.needs_reason]), [["kidney", false], ["dose", true]]);
    assert.deepStrictEqual(data.same_class[0].involved_medications, ["Tadalafil", "Sildenafil"]);
    assert.ok(data.not_checked.some((n) => n.startsWith("Pregnancy") && n.includes("not recorded")));
  },
  "screening adds up the same medicine written on two rows, as saving does": async () => {
    patient = { allergies: "", active: [] };
    const medicines = [{ medicine_name: "Metformin", dosage: "500 mg", frequency: "OD" }, { medicine_name: "Metformin", dosage: "1000 mg", frequency: "TDS" }];
    for (const rows of [medicines, [...medicines].reverse()]) {
      const { data } = await call(controller.screenPrescriptionSafety, { patient_id: 1, candidate_medications: ["Metformin", "Metformin"], medicines: rows });
      assert.deepStrictEqual(data.patient_notes.map((n) => [n.check, n.needs_reason]), [["dose", true]], JSON.stringify(data.patient_notes));
      const r = await call(controller.createPrescription, { patient_id: 1, medicines: rows });
      assert.deepStrictEqual([r.status, r.data.rule_id], [422, "PATIENT_LABEL_RULE"]);
    }
  },
  "pregnancy and eGFR are validated, and a field left out is not touched": async () => {
    const put = (body) => { saved = null; return new Promise((resolve) => {
      const res = { status(c) { this.code = c; return this; }, json(data) { resolve({ status: this.code, data }); } };
      controller.updatePatientClinicalStatus({ user: { user_id: 1 }, params: { patientId: "1" }, body }, res);
    }); };
    for (const bad of [{}, { pregnancy_status: "maybe" }, { egfr: 0 }, { egfr: 0.04 }, { egfr: "40" }, { egfr: 900 }]) {
      assert.deepStrictEqual([(await put(bad)).status, saved], [400, null], JSON.stringify(bad));
    }
    assert.strictEqual((await put({ egfr: 41.5 })).status, 200);
    assert.deepStrictEqual([saved.args, /pregnancy/.test(saved.sql)], [[41.5, "1"], false]);
    assert.strictEqual((await put({ pregnancy_status: null })).status, 200);
    assert.ok(/pregnancy_recorded_at = NULL/.test(saved.sql));
  },
  "no known allergies saves": async () => {
    assert.strictEqual((await save("Amoxicillin", { allergies: "No known drug allergies" })).status, 201);
  },
  "interaction between two old medicines does not block a new one": async () => {
    assert.strictEqual((await save("Metformin", { active: ["Warfarin", "Aspirin"] })).status, 201);
  },
  "screening endpoint forwards the new fields": async () => {
    patient = { allergies: "Penicilin", active: ["Clarithromycin"] };
    const { data } = await call(controller.screenPrescriptionSafety, { patient_id: 1, candidate_medications: ["Warfarin"] });
    assert.strictEqual(data.screen_status, "needs_review");
    assert.strictEqual(data.allergy_reviews.length, 1);
    assert.ok(data.unchecked_pairs[0].label_quote);
    assert.ok(data.not_checked.some((n) => /dose/i.test(n)));
  },
  "a medicine without dose or frequency is refused": async () => {
    patient = { allergies: "", active: [] };
    saved = null;
    const r = await call(controller.createPrescription, { patient_id: 1, medicines: [{ medicine_name: "Metformin" }] });
    assert.deepStrictEqual([r.status, saved], [400, null]);
  },
  "allergies never recorded are reported as such": async () => {
    patient = { allergies: null, active: [] };
    const { data } = await call(controller.screenPrescriptionSafety, { patient_id: 1, candidate_medications: ["Amoxicillin"] });
    assert.strictEqual(data.allergy_status, "not_recorded");
  },
  "nothing is saved when screening is down": async () => {
    service.kill();
    await new Promise((r) => setTimeout(r, 1500));
    const r = await save("Amoxicillin", {}, "long enough reason");
    assert.deepStrictEqual([r.status, saved], [503, null]);
  }
};

const service = spawn("python", ["-c", [
  "import uvicorn", "from fastapi import FastAPI", "from cds_module.router import router",
  "app = FastAPI()", "app.include_router(router)", `uvicorn.run(app, host='127.0.0.1', port=${port}, log_level='error')`
].join("\n")], { cwd: root, stdio: ["ignore", "ignore", "inherit"] });

(async () => {
  let failed = 0;
  for (let i = 0; i < 120; i++) {
    try { await fetch(`${process.env.CDS_SERVICE_URL}/openapi.json`); break; } catch { await new Promise((r) => setTimeout(r, 1000)); }
  }
  for (const [name, run] of Object.entries(tests)) {
    try { await run(); console.log(`PASS ${name}`); } catch (e) { failed++; console.log(`FAIL ${name}\n     ${e.message.split("\n").slice(0, 12).join("\n     ")}`); }
  }
  service.kill();
  console.log(`${Object.keys(tests).length - failed} passed, ${failed} failed`);
  process.exit(failed ? 1 : 0);
})();
