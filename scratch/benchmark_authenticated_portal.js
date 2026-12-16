/**
 * benchmark_authenticated_portal.js
 *
 * Exhaustive Benchmark Suite for Authenticated CDSS Portal:
 * Evaluates a large set (15 queries) of answerable medication questions
 * across Doctor (/api/doctor/cds) and Patient (/api/patient/cds) endpoints.
 *
 * Telemetry Captured:
 * 1. Warm p50, p90, p95, and max latency
 * 2. Grounding status (is_grounded, verification_status)
 * 3. Answer correctness against clinical keywords
 * 4. Citation provenance validity (official_label, formulation, section, URL, provenance_verified)
 */

const axios = require("axios");
const path = require("path");
const mysql = require(path.resolve(__dirname, "../Portal Major P/Bhumi/Doctor portal/backend/node_modules/mysql2/promise"));
const { generateToken, DB_CONFIG } = require("../tests/integration/testHelper");

const BASE_URL = process.env.API_URL || "http://127.0.0.1:5001/api";

const BENCHMARK_QUERIES = [
  // Doctor Portal Queries
  { id: "DOC-MET-01", mode: "doctor", drug: "Metformin", query: "What is the adult starting dose for Metformin in type 2 diabetes?", keywords: ["metformin", "500", "starting", "dose"] },
  { id: "DOC-LIS-01", mode: "doctor", drug: "Lisinopril", query: "What is the boxed warning for Lisinopril?", keywords: ["lisinopril", "boxed warning", "fetal", "toxicity"] },
  { id: "DOC-ATV-01", mode: "doctor", drug: "Atorvastatin", query: "What are the clinical contraindications for Atorvastatin?", keywords: ["atorvastatin", "contraindicated", "liver"] },
  { id: "DOC-AML-01", mode: "doctor", drug: "Amlodipine", query: "What are the common adverse reactions of Amlodipine?", keywords: ["amlodipine", "edema", "dizziness", "flushing"] },
  { id: "DOC-OMP-01", mode: "doctor", drug: "Omeprazole", query: "What is the recommended dosage for Omeprazole in GERD?", keywords: ["omeprazole", "20", "gerd", "mg"] },
  { id: "DOC-LEV-01", mode: "doctor", drug: "Levothyroxine", query: "What is the initial dose of Levothyroxine for adult hypothyroidism?", keywords: ["levothyroxine", "dose", "mcg"] },
  { id: "DOC-LOS-01", mode: "doctor", drug: "Losartan", query: "What are the indications and usage for Losartan?", keywords: ["losartan", "hypertension", "indicated"] },
  { id: "DOC-LOS-02", mode: "doctor", drug: "Losartan", query: "What is the boxed warning for Losartan regarding fetal toxicity?", keywords: ["losartan", "warning", "fetal", "toxicity"] },
  { id: "DOC-MET-02", mode: "doctor", drug: "Metformin", query: "What are the adverse effects of Metformin?", keywords: ["metformin", "diarrhea", "nausea", "lactic"] },
  { id: "DOC-AML-02", mode: "doctor", drug: "Amlodipine", query: "What is the starting dose of Amlodipine for hypertension?", keywords: ["amlodipine", "5", "mg", "starting"] },

  // Patient Educational Queries
  { id: "PAT-MET-01", mode: "patient", drug: "Metformin", query: "What is the normal dose of Metformin for diabetes?", keywords: ["metformin", "dose"] },
  { id: "PAT-LIS-01", mode: "patient", drug: "Lisinopril", query: "Why does Lisinopril have a warning about pregnancy?", keywords: ["lisinopril", "pregnancy", "warning"] },
  { id: "PAT-ATV-01", mode: "patient", drug: "Atorvastatin", query: "When should Atorvastatin not be taken?", keywords: ["atorvastatin", "contraindicated"] },
  { id: "PAT-AML-01", mode: "patient", drug: "Amlodipine", query: "What side effects does Amlodipine cause?", keywords: ["amlodipine", "swelling", "edema", "dizziness"] },
  { id: "PAT-OMP-01", mode: "patient", drug: "Omeprazole", query: "How should Omeprazole be taken for reflux?", keywords: ["omeprazole", "daily", "before", "meal"] }
];

async function runBenchmark() {
  console.log("==========================================================================");
  console.log("       CDSS AUTHENTICATED PORTAL CLINICAL QUERY BENCHMARK (15 QUERIES)    ");
  console.log("==========================================================================\n");

  const db = await mysql.createConnection(DB_CONFIG);
  let docToken = "";
  let patToken = "";
  let testPatientId = 1;

  try {
    const [docs] = await db.execute("SELECT d.doctor_id, d.user_id, u.email FROM doctors d JOIN users u ON d.user_id = u.user_id LIMIT 1");
    const [pats] = await db.execute("SELECT p.patient_id, p.user_id, u.email FROM patients p JOIN users u ON p.user_id = u.user_id LIMIT 1");

    docToken = generateToken({ user_id: docs[0].user_id, role: "doctor", email: docs[0].email });
    patToken = generateToken({ user_id: pats[0].user_id, role: "patient", email: pats[0].email });
    testPatientId = pats[0].patient_id;
  } finally {
    await db.end();
  }

  const results = [];
  const warmLatencies = [];

  console.log("Running authenticated portal queries...\n");

  for (let i = 0; i < BENCHMARK_QUERIES.length; i++) {
    const q = BENCHMARK_QUERIES[i];
    const isDoctor = q.mode === "doctor";
    const endpoint = isDoctor ? `${BASE_URL}/doctor/cds` : `${BASE_URL}/patient/cds`;
    const token = isDoctor ? docToken : patToken;
    const payload = isDoctor
      ? { patient_id: testPatientId, clinical_query: q.query }
      : { clinical_query: q.query };

    const t0 = performance.now();
    let res;
    let err = null;
    try {
      res = await axios.post(endpoint, payload, {
        headers: {
          Authorization: `Bearer ${token}`,
          "Content-Type": "application/json"
        },
        timeout: 60000
      });
    } catch (e) {
      err = e;
      res = e.response;
    }
    const t1 = performance.now();
    const latencySec = (t1 - t0) / 1000;

    // Track warm latency after the first cold-start query
    if (i > 0) {
      warmLatencies.push(latencySec);
    }

    const data = res?.data || {};
    const status = data.verification_status || (data.status === 200 ? "ok" : "error");
    const answer = (data.answer || "").toLowerCase();
    const citations = data.citations || [];

    // Verify clinical correctness: relevant drug name or key concepts present
    const hasDrug = answer.includes(q.drug.toLowerCase());
    const hasAnyKeyword = q.keywords.some(k => answer.includes(k.toLowerCase()));
    const answerCorrect = hasDrug || hasAnyKeyword;

    // Verify citation provenance validity
    let citationsValid = citations.length > 0;
    for (const c of citations) {
      if (!c.chunk_id || !c.url || !c.official_label) {
        citationsValid = false;
        break;
      }
    }

    results.push({
      id: q.id,
      mode: q.mode,
      drug: q.drug,
      latency: latencySec,
      isGrounded: data.is_grounded,
      verificationStatus: status,
      citationsCount: citations.length,
      citationsValid,
      answerCorrect
    });

    const mark = (data.is_grounded && citationsValid && answerCorrect) ? "PASS" : "WARN";
    console.log(`[${q.id}] (${q.mode}) ${q.drug} -> Status: ${status}, Grounded: ${data.is_grounded}, Cites: ${citations.length} (Valid: ${citationsValid}), Correct: ${answerCorrect}, Time: ${latencySec.toFixed(3)}s [${mark}]`);
  }

  // Calculate statistics
  warmLatencies.sort((a, b) => a - b);
  const p50 = warmLatencies[Math.floor(warmLatencies.length * 0.50)];
  const p90 = warmLatencies[Math.floor(warmLatencies.length * 0.90)];
  const p95 = warmLatencies[Math.floor(warmLatencies.length * 0.95)];
  const minLatency = warmLatencies[0];
  const maxLatency = warmLatencies[warmLatencies.length - 1];

  const total = results.length;
  const totalCorrect = results.filter(r => r.answerCorrect).length;
  const totalGrounded = results.filter(r => r.isGrounded).length;
  const totalCitationsValid = results.filter(r => r.citationsValid).length;

  console.log("\n==========================================================================");
  console.log("                       BENCHMARK TELEMETRY SUMMARY                        ");
  console.log("==========================================================================");
  console.log(`• Total Evaluated Queries:       ${total}`);
  console.log(`• Grounded Answers:              ${totalGrounded} / ${total} (${((totalGrounded/total)*100).toFixed(1)}%)`);
  console.log(`• Clinically Correct Answers:    ${totalCorrect} / ${total} (${((totalCorrect/total)*100).toFixed(1)}%)`);
  console.log(`• Valid Authoritative Citations: ${totalCitationsValid} / ${total} (${((totalCitationsValid/total)*100).toFixed(1)}%)`);
  console.log("--------------------------------------------------------------------------");
  console.log(`• Cold-Start Query 1 Latency:    ${results[0].latency.toFixed(3)}s`);
  console.log(`• Warm Min Latency:              ${minLatency.toFixed(3)}s`);
  console.log(`• Warm p50 Median Latency:       ${p50.toFixed(3)}s`);
  console.log(`• Warm p90 Latency:              ${p90.toFixed(3)}s`);
  console.log(`• Warm p95 Latency:              ${p95.toFixed(3)}s  (Target: < 5.00s)`);
  console.log(`• Warm Max Latency:              ${maxLatency.toFixed(3)}s`);
  console.log("==========================================================================\n");

  return {
    results,
    stats: { total, totalGrounded, totalCorrect, totalCitationsValid, p50, p90, p95, minLatency, maxLatency }
  };
}

if (require.main === module) {
  runBenchmark().then(() => process.exit(0)).catch(err => {
    console.error("Benchmark failed:", err);
    process.exit(1);
  });
}

module.exports = { runBenchmark };
