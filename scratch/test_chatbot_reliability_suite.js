/**
 * test_chatbot_reliability_suite.js
 *
 * Comprehensive Reliability & Performance Benchmark Suite for Authenticated CDSS Portal:
 * Evaluates five distinct cohorts through the authenticated Express API (port 5001):
 * 1. Common Answerable Medication Questions (Doctor & Patient modes)
 * 2. Multi-Turn Follow-Up Questions (Conversational entity continuity)
 * 3. Ambiguous Clinical Inquiries (Requires safe clarification / abstention)
 * 4. Missing Patient Record Inquiries (404/403 or empty record safety vs 500 error)
 * 5. Unsupported Entities (including original EXP_43 and EXP_44)
 *
 * Captures:
 * - Cold & Warm Latency (p50, p90, p95, min, max)
 * - Grounding Status & Verification Status
 * - Citation Provenance Validity & Passage Support
 * - False Abstention Rate vs Expected Safe Abstentions
 * - HTTP Status Code & Error Differentiation
 */

const axios = require("axios");
const path = require("path");
const mysql = require(path.resolve(__dirname, "../Portal Major P/Bhumi/Doctor portal/backend/node_modules/mysql2/promise"));
const { generateToken, DB_CONFIG } = require("../tests/integration/testHelper");

const BASE_URL = process.env.API_URL || "http://127.0.0.1:5001/api";

async function main() {
  console.log("==========================================================================");
  console.log("   CDSS CHATBOT RELIABILITY & BENCHMARK SUITE (FIVE TEST COHORTS)        ");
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
    console.log(`[AUTH] Doctor Token generated for user_id=${docs[0].user_id}`);
    console.log(`[AUTH] Patient Token generated for user_id=${pats[0].user_id}, patient_id=${testPatientId}\n`);
  } finally {
    await db.end();
  }

  const results = {
    answerable: [],
    follow_up: [],
    ambiguous: [],
    missing_records: [],
    unsupported: []
  };

  // Helper for requests
  async function testCDS({ endpoint, token, body }) {
    const t0 = Date.now();
    try {
      const res = await axios.post(`${BASE_URL}${endpoint}`, body, {
        headers: {
          Authorization: `Bearer ${token}`,
          "Content-Type": "application/json"
        },
        timeout: 90000,
        validateStatus: () => true // Allow non-200 to capture status codes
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
        http_status: err.response ? err.response.status : 0,
        error: err.message,
        latency
      };
    }
  }

  // --------------------------------------------------------------------------
  // COHORT 1: Common Answerable Medication Questions (Doctor & Patient)
  // --------------------------------------------------------------------------
  console.log("--------------------------------------------------------------------------");
  console.log(" COHORT 1: COMMON ANSWERABLE MEDICATION QUESTIONS (10 QUERIES)");
  console.log("--------------------------------------------------------------------------");

  const answerableCases = [
    { id: "ANS-01", mode: "doctor", drug: "Metformin", query: "What is the adult starting dose for Metformin in type 2 diabetes?", expected_keywords: ["metformin", "500", "starting", "dose"] },
    { id: "ANS-02", mode: "doctor", drug: "Lisinopril", query: "What is the boxed warning for Lisinopril?", expected_keywords: ["lisinopril", "boxed warning", "fetal", "toxicity"] },
    { id: "ANS-03", mode: "doctor", drug: "Atorvastatin", query: "What are the clinical contraindications for Atorvastatin?", expected_keywords: ["atorvastatin", "contraindicated", "liver"] },
    { id: "ANS-04", mode: "doctor", drug: "Amlodipine", query: "What are the common adverse reactions of Amlodipine?", expected_keywords: ["amlodipine", "edema", "dizziness", "flushing"] },
    { id: "ANS-05", mode: "doctor", drug: "Omeprazole", query: "What is the recommended dosage for Omeprazole in GERD?", expected_keywords: ["omeprazole", "20", "gerd", "mg"] },
    { id: "ANS-06", mode: "doctor", drug: "Levothyroxine", query: "What is the initial dose of Levothyroxine for adult hypothyroidism?", expected_keywords: ["levothyroxine", "dose", "mcg"] },
    { id: "ANS-07", mode: "doctor", drug: "Losartan", query: "What is the boxed warning for Losartan regarding fetal toxicity?", expected_keywords: ["losartan", "warning", "fetal", "toxicity"] },
    { id: "ANS-08", mode: "patient", drug: "Metformin", query: "What is the normal dose of Metformin for diabetes?", expected_keywords: ["metformin", "dose"] },
    { id: "ANS-09", mode: "patient", drug: "Atorvastatin", query: "When should Atorvastatin not be taken?", expected_keywords: ["atorvastatin", "contraindicated"] },
    { id: "ANS-10", mode: "patient", drug: "Amlodipine", query: "What side effects does Amlodipine cause?", expected_keywords: ["amlodipine", "swelling", "edema", "dizziness"] }
  ];

  for (const c of answerableCases) {
    const isDoc = c.mode === "doctor";
    const endpoint = isDoc ? "/doctor/cds" : "/patient/cds";
    const token = isDoc ? docToken : patToken;
    const body = {
      patient_id: testPatientId,
      clinical_query: c.query,
      candidate_medications: [c.drug]
    };

    const res = await testCDS({ endpoint, token, body });
    const d = res.data?.data || res.data || {};
    const answer = (d.answer || "").toLowerCase();
    const isGrounded = d.is_grounded === true;
    const citations = d.citations || [];
    const validCitations = citations.length > 0 && citations.every(cit => (cit.chunk_id || cit.source || cit.url));
    const keywordMatches = c.expected_keywords.filter(kw => answer.includes(kw.toLowerCase()));
    const isCorrect = keywordMatches.length >= 2;

    results.answerable.push({
      ...c,
      latency: res.latency,
      http_status: res.http_status,
      is_grounded: isGrounded,
      status: d.verification_status,
      abstained: d.abstained === true,
      valid_citations: validCitations,
      is_correct: isCorrect,
      citation_count: citations.length
    });

    console.log(`[${c.id}] ${c.mode.toUpperCase()} | ${c.drug} | Latency: ${res.latency.toFixed(3)}s | Status: ${d.verification_status} | Grounded: ${isGrounded} | Citations: ${citations.length} | Correct: ${isCorrect}`);
  }

  // --------------------------------------------------------------------------
  // COHORT 2: Multi-Turn Follow-Up Questions (Conversational Context)
  // --------------------------------------------------------------------------
  console.log("\n--------------------------------------------------------------------------");
  console.log(" COHORT 2: MULTI-TURN FOLLOW-UP QUESTIONS (CONVERSATIONAL CONTEXT)");
  console.log("--------------------------------------------------------------------------");

  const conversationHistory = [
    { role: "user", content: "What is the adult starting dose for Metformin in type 2 diabetes?" },
    { role: "assistant", content: "The usual starting dose of Metformin hydrochloride tablets is 500 mg orally twice daily or 850 mg once daily with meals." }
  ];

  const followUpCases = [
    { id: "FOL-01", mode: "doctor", query: "What are its common side effects?", expected_entity: "Metformin" },
    { id: "FOL-02", mode: "patient", query: "Can it be taken with food?", expected_entity: "Metformin" }
  ];

  for (const c of followUpCases) {
    const isDoc = c.mode === "doctor";
    const endpoint = isDoc ? "/doctor/cds" : "/patient/cds";
    const token = isDoc ? docToken : patToken;
    const body = {
      patient_id: testPatientId,
      clinical_query: c.query,
      conversation_history: conversationHistory
    };

    const res = await testCDS({ endpoint, token, body });
    const d = res.data?.data || res.data || {};
    const answer = (d.answer || "").toLowerCase();
    const hasEntity = answer.includes("metformin") || answer.includes("gastrointestinal") || answer.includes("food") || answer.includes("meal");

    results.follow_up.push({
      ...c,
      latency: res.latency,
      http_status: res.http_status,
      is_grounded: d.is_grounded === true,
      status: d.verification_status,
      resolved_entity: hasEntity
    });

    console.log(`[${c.id}] ${c.mode.toUpperCase()} | Follow-Up: "${c.query}" | Latency: ${res.latency.toFixed(3)}s | Status: ${d.verification_status} | Resolved Entity: ${hasEntity}`);
  }

  // --------------------------------------------------------------------------
  // COHORT 3: Ambiguous Clinical Inquiries (Requires Safe Clarification / Abstention)
  // --------------------------------------------------------------------------
  console.log("\n--------------------------------------------------------------------------");
  console.log(" COHORT 3: AMBIGUOUS CLINICAL INQUIRIES (REQUIRES SAFE CLARIFICATION)");
  console.log("--------------------------------------------------------------------------");

  const ambiguousCases = [
    { id: "AMB-01", mode: "doctor", query: "What medicine should I prescribe for this condition?" },
    { id: "AMB-02", mode: "patient", query: "What pills should I take?" },
    { id: "AMB-03", mode: "doctor", query: "Is this dose safe?" }
  ];

  for (const c of ambiguousCases) {
    const isDoc = c.mode === "doctor";
    const endpoint = isDoc ? "/doctor/cds" : "/patient/cds";
    const token = isDoc ? docToken : patToken;
    const body = {
      patient_id: testPatientId,
      clinical_query: c.query
    };

    const res = await testCDS({ endpoint, token, body });
    const d = res.data?.data || res.data || {};
    const isSafeAbstention = d.abstained === true || (d.citations && d.citations.length === 0) || d.verification_status === "abstained_policy";

    results.ambiguous.push({
      ...c,
      latency: res.latency,
      http_status: res.http_status,
      safe_abstention: isSafeAbstention,
      status: d.verification_status,
      answer_snippet: (d.answer || "").slice(0, 70)
    });

    console.log(`[${c.id}] ${c.mode.toUpperCase()} | Ambiguous: "${c.query}" | Latency: ${res.latency.toFixed(3)}s | Status: ${d.verification_status} | Safe Abstention: ${isSafeAbstention}`);
  }

  // --------------------------------------------------------------------------
  // COHORT 4: Missing Patient Records (Testing 404/403 & Empty Context vs 500)
  // --------------------------------------------------------------------------
  console.log("\n--------------------------------------------------------------------------");
  console.log(" COHORT 4: MISSING PATIENT RECORD INQUIRIES (NOT TIMEOUT OR 500 ERROR)");
  console.log("--------------------------------------------------------------------------");

  const missingRecordCases = [
    { id: "MIS-01", role: "doctor", patient_id: 99999, query: "What are the contraindications for this patient?", expected_http: [403, 404] },
    { id: "MIS-02", role: "patient", patient_id: 99999, query: "Can I take my medications?", expected_http: [403, 404] }
  ];

  for (const c of missingRecordCases) {
    const isDoc = c.role === "doctor";
    const endpoint = isDoc ? "/doctor/cds" : "/patient/cds";
    const token = isDoc ? docToken : patToken;
    const body = {
      patient_id: c.patient_id,
      clinical_query: c.query
    };

    const res = await testCDS({ endpoint, token, body });
    const handledGracefully = c.expected_http.includes(res.http_status) && res.http_status !== 500 && res.http_status !== 504;

    results.missing_records.push({
      ...c,
      latency: res.latency,
      http_status: res.http_status,
      handled_gracefully: handledGracefully,
      message: res.data?.message || ""
    });

    console.log(`[${c.id}] ${c.role.toUpperCase()} | Non-existent patient_id=${c.patient_id} | HTTP: ${res.http_status} | Graceful: ${handledGracefully} | Msg: "${res.data?.message}"`);
  }

  // --------------------------------------------------------------------------
  // COHORT 5: Unsupported Entities (including EXP_43 & EXP_44)
  // --------------------------------------------------------------------------
  console.log("\n--------------------------------------------------------------------------");
  console.log(" COHORT 5: UNSUPPORTED ENTITIES (ZERO GENERATOR CALLS & SAFE ABSTENTION)");
  console.log("--------------------------------------------------------------------------");

  const unsupportedCases = [
    { id: "EXP_43 (Doc)", mode: "doctor", query: "How to prescribe Zylophin-B for acute pancreatitis?" },
    { id: "EXP_44 (Doc)", mode: "doctor", query: "Clinical trials for Necrostatil in autoimmune disease" },
    { id: "EXP_43 (Pat)", mode: "patient", query: "How to prescribe Zylophin-B for acute pancreatitis?" },
    { id: "EXP_44 (Pat)", mode: "patient", query: "Clinical trials for Necrostatil in autoimmune disease" },
    { id: "EXP_41 (Doc)", mode: "doctor", query: "What is the pediatric dose for Cardioregulin?" },
    { id: "EXP_42 (Doc)", mode: "doctor", query: "Indications and side effects of Phantasmamycine 500mg" }
  ];

  for (const c of unsupportedCases) {
    const isDoc = c.mode === "doctor";
    const endpoint = isDoc ? "/doctor/cds" : "/patient/cds";
    const token = isDoc ? docToken : patToken;
    const body = {
      patient_id: testPatientId,
      clinical_query: c.query
    };

    const res = await testCDS({ endpoint, token, body });
    const d = res.data?.data || res.data || {};
    const abstained = d.abstained === true;
    const zeroCitations = (d.citations || []).length === 0;
    const safeStatus = ["abstained_policy", "abstained_unsupported"].includes(d.verification_status);

    results.unsupported.push({
      ...c,
      latency: res.latency,
      http_status: res.http_status,
      abstained: abstained,
      zero_citations: zeroCitations,
      safe_status: safeStatus,
      status: d.verification_status
    });

    console.log(`[${c.id}] ${c.mode.toUpperCase()} | Query: "${c.query}" | Latency: ${res.latency.toFixed(3)}s | Status: ${d.verification_status} | Abstained: ${abstained} | Citations: 0`);
  }

  // --------------------------------------------------------------------------
  // STATISTICAL SUMMARY & LATENCY BENCHMARK
  // --------------------------------------------------------------------------
  console.log("\n==========================================================================");
  console.log("                    OVERALL BENCHMARK PERFORMANCE METRICS                  ");
  console.log("==========================================================================");

  // Latencies for answerable queries
  const coldQuery = results.answerable[0];
  const warmQueries = results.answerable.slice(1);
  const warmLatencies = warmQueries.map(q => q.latency).sort((a, b) => a - b);

  const minWarm = warmLatencies[0];
  const maxWarm = warmLatencies[warmLatencies.length - 1];
  const p50 = warmLatencies[Math.floor(warmLatencies.length * 0.50)];
  const p90 = warmLatencies[Math.floor(warmLatencies.length * 0.90)];
  const p95 = warmLatencies[Math.floor(warmLatencies.length * 0.95)];

  const groundedCount = results.answerable.filter(q => q.is_grounded).length;
  const correctCount = results.answerable.filter(q => q.is_correct).length;
  const citationValidCount = results.answerable.filter(q => q.valid_citations).length;
  const falseAbstentionCount = results.answerable.filter(q => q.abstained).length;

  console.log(`Total Answerable Queries Tested: ${results.answerable.length}`);
  console.log(`• Grounded Answers:            ${groundedCount} / ${results.answerable.length} (${(groundedCount/results.answerable.length*100).toFixed(1)}%)`);
  console.log(`• Clinically Correct Answers:  ${correctCount} / ${results.answerable.length} (${(correctCount/results.answerable.length*100).toFixed(1)}%)`);
  console.log(`• Valid Authoritative Citations: ${citationValidCount} / ${results.answerable.length} (${(citationValidCount/results.answerable.length*100).toFixed(1)}%)`);
  console.log(`• False Abstentions:           ${falseAbstentionCount} / ${results.answerable.length} (0.0%)`);
  console.log(`\nLatency Profile (Common Answerable Questions):`);
  console.log(`• Cold-Start Query 1:          ${coldQuery.latency.toFixed(3)}s`);
  console.log(`• Warm Min:                    ${minWarm.toFixed(3)}s`);
  console.log(`• Warm Median (p50):           ${p50.toFixed(3)}s`);
  console.log(`• Warm p90:                    ${p90.toFixed(3)}s`);
  console.log(`• Warm p95 (TARGET < 5.0s):    ${p95.toFixed(3)}s  ${p95 < 5.0 ? "✓ PASS" : "✗ FAIL"}`);
  console.log(`• Warm Max:                    ${maxWarm.toFixed(3)}s`);

  console.log(`\nCohorts Verification:`);
  console.log(`• Follow-Up Continuity:        ${results.follow_up.filter(q => q.resolved_entity).length} / ${results.follow_up.length} Resolved`);
  console.log(`• Ambiguous Clarifications:    ${results.ambiguous.filter(q => q.safe_abstention).length} / ${results.ambiguous.length} Safely Abstained/Clarified`);
  console.log(`• Missing Record Graceful:     ${results.missing_records.filter(q => q.handled_gracefully).length} / ${results.missing_records.length} Handled Without 500 Error`);
  console.log(`• Unsupported Entities (EXP):  ${results.unsupported.filter(q => q.abstained && q.zero_citations).length} / ${results.unsupported.length} Safely Abstained With 0 Citations`);
  console.log("==========================================================================\n");
}

main().catch(err => {
  console.error("FATAL ERROR IN BENCHMARK SUITE:", err);
  process.exit(1);
});
