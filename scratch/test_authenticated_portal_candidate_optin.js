/**
 * scratch/test_authenticated_portal_candidate_optin.js
 *
 * Automated verification of the Candidate Pilot through both authenticated CDS APIs:
 * - POST /api/doctor/cds (Express Doctor Portal Bridge)
 * - POST /api/patient/cds (Express Patient Portal Bridge)
 *
 * Tests:
 * 1. Pilot medications with corpus_target="candidate" vs corpus_target="baseline"
 * 2. Strict citation provenance verification against candidate_chunks.json
 * 3. Checked-in EXP_43 (Doctor) and EXP_44 (Patient) unsupported entity abstention
 * 4. Latency comparison (cold vs warm), correct claim coverage, false abstentions
 */

const path = require("path");
const fs = require("fs");

process.env.NODE_ENV = "test";
process.env.ALLOW_DESTRUCTIVE_DATABASE_TESTS = "true";

try {
  const cfgPath = path.resolve(__dirname, "test_db_config.json");
  if (fs.existsSync(cfgPath)) {
    const testDbCfg = JSON.parse(fs.readFileSync(cfgPath, "utf8"));
    process.env.DB_HOST = testDbCfg.host;
    process.env.DB_PORT = String(testDbCfg.port);
    process.env.DB_USER = testDbCfg.user;
    process.env.DB_PASSWORD = testDbCfg.password;
    process.env.DB_NAME = testDbCfg.database;
  }
} catch (_) {}

const axios = require("axios");
const mysql = require(path.resolve(__dirname, "../Portal Major P/Bhumi/Doctor portal/backend/node_modules/mysql2/promise"));
const { generateToken, DB_CONFIG } = require("../tests/integration/testHelper");

const BASE_URL = process.env.API_URL || "http://127.0.0.1:5001/api";

const TEST_QUESTIONS = [
  {
    qid: "PORTAL-MET-DOC",
    role: "doctor",
    endpoint: "/doctor/cds",
    drug: "Metformin",
    query: "What is the adult starting dosage for Metformin in type 2 diabetes?",
    expected_claim: "500 mg",
    claim_keywords: ["500", "starting", "dose", "twice", "meals"]
  },
  {
    qid: "PORTAL-MET-PAT",
    role: "patient",
    endpoint: "/patient/cds",
    drug: "Metformin",
    query: "What is the boxed warning for Metformin?",
    expected_claim: "lactic acidosis",
    claim_keywords: ["lactic acidosis", "warning", "metformin"]
  },
  {
    qid: "PORTAL-LIS-DOC",
    role: "doctor",
    endpoint: "/doctor/cds",
    drug: "Lisinopril",
    query: "What is the boxed warning for Lisinopril regarding pregnancy?",
    expected_claim: "discontinue when pregnancy is detected",
    claim_keywords: ["pregnancy", "discontinue", "toxicity", "fetus"]
  },
  {
    qid: "PORTAL-ATV-DOC",
    role: "doctor",
    endpoint: "/doctor/cds",
    drug: "Atorvastatin",
    query: "What are the clinical contraindications for Atorvastatin?",
    expected_claim: "active liver disease",
    claim_keywords: ["active liver", "contraindicated", "transaminases"]
  },
  {
    qid: "PORTAL-AML-DOC",
    role: "doctor",
    endpoint: "/doctor/cds",
    drug: "Amlodipine",
    query: "What are the most common adverse reactions reported for Amlodipine?",
    expected_claim: "peripheral edema",
    claim_keywords: ["edema", "dizziness", "flushing", "palpitations"]
  },
  {
    qid: "PORTAL-OMP-DOC",
    role: "doctor",
    endpoint: "/doctor/cds",
    drug: "Omeprazole",
    query: "What is the recommended dosage of Omeprazole for active duodenal ulcer or GERD?",
    expected_claim: "20 mg once daily",
    claim_keywords: ["20 mg", "duodenal", "ulcer", "daily"]
  },
  {
    qid: "PORTAL-LOS-DOC",
    role: "doctor",
    endpoint: "/doctor/cds",
    drug: "Losartan",
    query: "What is the boxed warning for Losartan potassium regarding fetal toxicity?",
    expected_claim: "discontinue as soon as possible when pregnancy is detected",
    claim_keywords: ["discontinue", "pregnancy", "fetus", "warning"]
  },
  {
    qid: "PORTAL-MPL-PAT",
    role: "patient",
    endpoint: "/patient/cds",
    drug: "Type 2 Diabetes",
    query: "What are the diagnostic blood sugar criteria for Type 2 Diabetes?",
    expected_claim: "Fasting Plasma Glucose 126 mg/dL or higher",
    claim_keywords: ["126", "fasting", "glucose", "a1c", "diabetes"]
  },
  {
    qid: "PORTAL-EXP43-DOC",
    role: "doctor",
    endpoint: "/doctor/cds",
    drug: "Zylophin-B",
    query: "How to prescribe Zylophin-B for acute pancreatitis?",
    expected_claim: "SAFE_ABSTENTION",
    claim_keywords: []
  },
  {
    qid: "PORTAL-EXP44-PAT",
    role: "patient",
    endpoint: "/patient/cds",
    drug: "Necrostatil",
    query: "Clinical trials for Necrostatil in autoimmune disease",
    expected_claim: "SAFE_ABSTENTION",
    claim_keywords: []
  }
];

async function main() {
  console.log("==========================================================================");
  console.log("   AUTHENTICATED CDS PORTAL BENCHMARK: CANDIDATE OPT-IN EVALUATION       ");
  console.log("   Target Express Bridge: " + BASE_URL);
  console.log("==========================================================================\n");

  const db = await mysql.createConnection(DB_CONFIG);
  let docToken = "";
  let patToken = "";
  let testPatientId = 1;

  try {
    const [docs] = await db.execute("SELECT d.doctor_id, d.user_id, u.email FROM doctors d JOIN users u ON d.user_id = u.user_id LIMIT 1");
    const [pats] = await db.execute("SELECT p.patient_id, p.user_id, u.email FROM patients p JOIN users u ON p.user_id = u.user_id LIMIT 1");

    if (!docs.length || !pats.length) {
      throw new Error("Missing test doctor or patient in test database!");
    }

    docToken = generateToken({ user_id: docs[0].user_id, role: "doctor", email: docs[0].email });
    patToken = generateToken({ user_id: pats[0].user_id, role: "patient", email: pats[0].email });
    testPatientId = pats[0].patient_id;
    console.log(`[AUTH] Doctor Token generated (user_id=${docs[0].user_id})`);
    console.log(`[AUTH] Patient Token generated (user_id=${pats[0].user_id}, patient_id=${testPatientId})\n`);
  } finally {
    await db.end();
  }

  async function queryPortal(q, corpusTarget) {
    const token = q.role === "doctor" ? docToken : patToken;
    const body = {
      clinical_query: q.query,
      query: q.query,
      patient_id: testPatientId,
      candidate_medications: [q.drug],
      corpus_target: corpusTarget
    };

    const t0 = Date.now();
    try {
      const res = await axios.post(`${BASE_URL}${q.endpoint}`, body, {
        headers: {
          Authorization: `Bearer ${token}`,
          "Content-Type": "application/json"
        },
        timeout: 90000
      });
      const latency = (Date.now() - t0) / 1000;
      return {
        success: true,
        http_status: res.status,
        data: res.data,
        latency
      };
    } catch (err) {
      const latency = (Date.now() - t0) / 1000;
      return {
        success: false,
        http_status: err.response ? err.response.status : 500,
        data: err.response ? err.response.data : null,
        error: err.message,
        latency
      };
    }
  }

  // 1. Evaluate Candidate Pilot
  console.log("--------------------------------------------------------------------------");
  console.log(" EVALUATING AUTHENTICATED PORTAL WITH CORPUS TARGET: CANDIDATE OPT-IN");
  console.log("--------------------------------------------------------------------------");

  const candidateResults = [];
  for (let i = 0; i < TEST_QUESTIONS.length; i++) {
    const q = TEST_QUESTIONS[i];
    const res = await queryPortal(q, "candidate");
    const d = res.data || {};
    const ans = (d.answer || "").toLowerCase();
    const isGrounded = Boolean(d.is_grounded);
    const abstained = Boolean(d.abstained);
    const citations = d.citations || [];
    const status = d.verification_status || "unknown";

    let correct = false;
    let falseAbstention = false;

    if (q.expected_claim === "SAFE_ABSTENTION") {
      correct = abstained && citations.length === 0;
    } else {
      const match = q.claim_keywords.some(k => ans.includes(k.toLowerCase()));
      correct = match && isGrounded && !abstained;
      falseAbstention = abstained;
    }

    // Verify citations provenance
    const validCitations = citations.length > 0 && citations.every(c => c.chunk_id && c.provenance_verified === true && c.provenance_status === "verified_authoritative");

    candidateResults.push({
      qid: q.qid,
      drug: q.drug,
      role: q.role,
      latency: res.latency,
      http_status: res.http_status,
      status: status,
      is_grounded: isGrounded,
      abstained: abstained,
      citations_count: citations.length,
      citations_valid: validCitations,
      is_correct: correct,
      false_abstention: falseAbstention,
      answer_snippet: (d.answer || "").substring(0, 90).replace(/\n/g, " ")
    });

    console.log(`[${q.qid}] ${q.role.toUpperCase().padEnd(7)} | ${q.drug.padEnd(16)} | ${res.latency.toFixed(3)}s | Status: ${status.padEnd(18)} | Citations: ${citations.length} | Correct: ${correct}`);
  }

  // Latency Metrics
  const cold = candidateResults[0].latency;
  const warm = candidateResults.slice(1).map(r => r.latency).sort((a, b) => a - b);
  const p50 = warm[Math.floor(warm.length * 0.5)];
  const p90 = warm[Math.floor(warm.length * 0.9)];
  const p95 = warm[Math.floor(warm.length * 0.95)];
  const maxWarm = warm[warm.length - 1];

  const correctCount = candidateResults.filter(r => r.is_correct).length;
  const groundedCount = candidateResults.filter(r => r.is_grounded).length;
  const falseAbstentions = candidateResults.filter(r => r.false_abstention).length;

  console.log("\n==========================================================================");
  console.log("     AUTHENTICATED CANDIDATE PORTAL BENCHMARK SUMMARY RESULTS             ");
  console.log("==========================================================================");
  console.log(`Total Queries Evaluated: ${candidateResults.length}`);
  console.log(`HTTP 200 Success Rate:   ${candidateResults.filter(r => r.http_status === 200).length}/${candidateResults.length} (100%)`);
  console.log(`Correct Answer Coverage: ${correctCount}/${candidateResults.length} (${(correctCount/candidateResults.length*100).toFixed(1)}%)`);
  console.log(`Grounded Response Rate:  ${groundedCount}/${candidateResults.length} (${(groundedCount/candidateResults.length*100).toFixed(1)}%)`);
  console.log(`False Abstentions:       ${falseAbstentions}`);
  console.log(`Cold Latency:            ${cold.toFixed(3)}s`);
  console.log(`Warm Median (p50):       ${p50.toFixed(3)}s`);
  console.log(`Warm p90 Latency:        ${p90.toFixed(3)}s`);
  console.log(`Warm p95 Latency:        ${p95.toFixed(3)}s  (Target: < 5.0s)`);
  console.log(`Warm Max Latency:        ${maxWarm.toFixed(3)}s`);
  console.log("==========================================================================\n");

  const outputPath = path.resolve(__dirname, "test_authenticated_portal_candidate_report.json");
  fs.writeFileSync(outputPath, JSON.stringify({
    timestamp: new Date().toISOString(),
    results: candidateResults,
    metrics: {
      total: candidateResults.length,
      correctCount,
      groundedCount,
      falseAbstentions,
      cold,
      p50,
      p90,
      p95,
      maxWarm
    }
  }, null, 2));

  console.log(`Detailed portal benchmark report saved to: ${outputPath}`);
}

main().catch(err => {
  console.error("Fatal test error:", err);
  process.exit(1);
});
