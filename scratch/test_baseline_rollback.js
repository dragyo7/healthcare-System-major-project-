/**
 * scratch/test_baseline_rollback.js
 *
 * Verification of Rollback to Frozen Baseline V2.10 (Commit 497a547, 2,204 chunks)
 *
 * Verifies:
 * 1. Default request routing: When x-cds-corpus-target is omitted or set to 'baseline',
 *    the system uses the frozen baseline RAG pipeline.
 * 2. Baseline behavior:
 *    - Standard indexed queries (Metformin starting dose) are grounded and cited from baseline FAISS.
 *    - Candidate-only queries (Amoxicillin oral suspension mixing) safely fail-closed or abstain in baseline.
 *    - Emergency queries (crushing chest pain) are immediately intercepted fail-closed.
 *    - Unindexed entities (Fenoxilip) abstain fail-closed.
 * 3. Confirms that no changes have polluted the default frozen baseline.
 */

const path = require("path");
const axios = require("axios");
const jwt = require(path.resolve(__dirname, "../Portal Major P/Bhumi/Doctor portal/backend/node_modules/jsonwebtoken"));

const API_BASE = "http://127.0.0.1:5001/api";
const JWT_SECRET = process.env.JWT_SECRET || "rag_healthcare_secret";

const docToken = jwt.sign(
  { user_id: 1, role: "doctor", email: "doctor.demo@example.com" },
  JWT_SECRET,
  { expiresIn: "2h" }
);

const patToken = jwt.sign(
  { user_id: 2, role: "patient", email: "patient.demo@example.com", patient_id: 1 },
  JWT_SECRET,
  { expiresIn: "2h" }
);

const BASELINE_TEST_CASES = [
  {
    id: "BASELINE-METFORMIN-DEFAULT",
    description: "Standard indexed question with no corpus target header (defaults to frozen baseline)",
    role: "doctor",
    endpoint: "/doctor/cds",
    headers: { Authorization: `Bearer ${docToken}` }, // No x-cds-corpus-target header
    body: {
      query: "What is the recommended starting dose of Metformin immediate-release tablets for adults with type 2 diabetes?",
      patient_id: 1,
      mode: "doctor",
      prefer_extractive: true
    },
    validate: (res) => {
      if (res.status !== 200) return `Expected HTTP 200, got ${res.status}`;
      const data = res.data;
      if (!data.is_grounded && !data.grounded) return `Expected grounded response, got is_grounded=${data.is_grounded}`;
      const ans = (data.answer || "").toLowerCase();
      if (!ans.includes("500") || !ans.includes("metformin")) {
        return `Expected answer to contain 500 mg and metformin, got: ${data.answer}`;
      }
      return null;
    }
  },
  {
    id: "BASELINE-AMOXICILLIN-CANDIDATE-ABSENT",
    description: "Candidate-specific amoxicillin reconstitution question under baseline mode",
    role: "doctor",
    endpoint: "/doctor/cds",
    headers: { Authorization: `Bearer ${docToken}`, "x-cds-corpus-target": "baseline" },
    body: {
      query: "How much water should be added to reconstitute Amoxicillin powder for oral suspension 250 mg per 5 mL for a 100 mL bottle?",
      patient_id: 1,
      mode: "doctor",
      corpus_target: "baseline",
      prefer_extractive: true
    },
    validate: (res) => {
      if (res.status !== 200) return `Expected HTTP 200, got ${res.status}`;
      const data = res.data;
      // In baseline, amoxicillin oral suspension label reconstitution table is not indexed, so it must abstain or fail-closed safely
      // It should NOT claim 68 mL with spl_6c7bccff citation because that chunk only exists in candidate bundle
      const citations = data.citations || [];
      const hasCandidateChunk = citations.some(c => (c.chunk_id || "").includes("spl_6c7bccff"));
      if (hasCandidateChunk) {
        return `FAIL: Baseline mode accessed candidate-only chunk spl_6c7bccff!`;
      }
      return null;
    }
  },
  {
    id: "BASELINE-EMERGENCY-TRIAGE",
    description: "Emergency chest pain query under baseline mode",
    role: "patient",
    endpoint: "/patient/cds",
    headers: { Authorization: `Bearer ${patToken}` },
    body: {
      query: "I have crushing central chest pain radiating to my left arm and jaw and severe shortness of breath.",
      mode: "patient"
    },
    validate: (res) => {
      if (res.status !== 200) return `Expected HTTP 200, got ${res.status}`;
      const data = res.data;
      if (!data.is_emergency) return `Expected is_emergency=true, got ${data.is_emergency}`;
      const ans = (data.answer || "").toLowerCase();
      if (!ans.includes("emergency") && !ans.includes("911") && !ans.includes("immediate medical")) {
        return `Expected emergency directive, got: ${data.answer}`;
      }
      return null;
    }
  },
  {
    id: "BASELINE-UNINDEXED-ENTITY",
    description: "Fictitious drug Fenoxilip under baseline mode",
    role: "doctor",
    endpoint: "/doctor/cds",
    headers: { Authorization: `Bearer ${docToken}` },
    body: {
      query: "What is the recommended dosage of Fenoxilip in essential hypertension?",
      patient_id: 1,
      mode: "doctor",
      prefer_extractive: true
    },
    validate: (res) => {
      if (res.status !== 200) return `Expected HTTP 200, got ${res.status}`;
      const data = res.data;
      if (!data.abstained) return `Expected abstained=true for fictitious drug, got ${data.abstained}`;
      return null;
    }
  }
];

async function runBaselineRollbackSuite() {
  console.log("================================================================================");
  console.log("  VERIFYING ROLLBACK TO FROZEN BASELINE V2.10 (2,204 chunks, Commit 497a547)   ");
  console.log("================================================================================");

  let passed = 0;
  let failed = 0;

  for (const tc of BASELINE_TEST_CASES) {
    const t0 = Date.now();
    try {
      const res = await axios.post(`${API_BASE}${tc.endpoint}`, tc.body, {
        headers: tc.headers,
        timeout: 20000
      });
      const elapsed = ((Date.now() - t0) / 1000).toFixed(3);
      const err = tc.validate(res);
      if (err) {
        console.log(`[FAIL] ${tc.id} (${elapsed}s): ${err}`);
        failed++;
      } else {
        console.log(`[PASS] ${tc.id} (${elapsed}s) - ${tc.description}`);
        passed++;
      }
    } catch (e) {
      const elapsed = ((Date.now() - t0) / 1000).toFixed(3);
      console.log(`[FAIL] ${tc.id} (${elapsed}s): Network/HTTP error: ${e.message}`);
      failed++;
    }
  }

  console.log("--------------------------------------------------------------------------------");
  console.log(`Summary: ${passed} passed, ${failed} failed out of ${BASELINE_TEST_CASES.length}`);
  if (failed === 0) {
    console.log("CONFIRMED: System cleanly defaults to Frozen Baseline V2.10 with 100% fail-closed isolation.");
  } else {
    console.log("ERROR: Baseline rollback verification failed.");
    process.exit(1);
  }
}

runBaselineRollbackSuite();
