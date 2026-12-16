/**
 * scratch/test_new_questions_baseline_before.js
 *
 * Baseline evaluation of 12 genuinely new Doctor and Patient clinical questions
 * on the current system (before any modifications).
 * Runs through the authenticated Express bridge (port 5001) connected to rag_healthcare_test.
 */

const path = require("path");
const fs = require("fs");
const axios = require("axios");
const jwt = require(path.resolve(__dirname, "../Portal Major P/Bhumi/Doctor portal/backend/node_modules/jsonwebtoken"));

const API_BASE = "http://127.0.0.1:5001/api";
const JWT_SECRET = process.env.JWT_SECRET || "rag_healthcare_secret";

const docToken = jwt.sign(
  { user_id: 1, role: "doctor", email: "doctor@gmail.com" },
  JWT_SECRET,
  { expiresIn: "2h" }
);

const patToken = jwt.sign(
  { user_id: 2, role: "patient", email: "aarav@gmail.com", patient_id: 1 },
  JWT_SECRET,
  { expiresIn: "2h" }
);

const NEW_TEST_CASES = [
  {
    id: "NEW-MET-TITRATION-DOC",
    role: "doctor",
    endpoint: "/doctor/cds",
    query: "What is the recommended starting dose and titration schedule for Metformin 500 mg tablets in adult type 2 diabetes?",
    category: "common_medication_dosing_titration",
    expected_status: "grounded",
    expected_claims: ["500 mg", "daily"],
    min_citations: 1
  },
  {
    id: "NEW-MET-RENAL-CONTRA-DOC",
    role: "doctor",
    endpoint: "/doctor/cds",
    query: "What eGFR renal threshold is an absolute contraindication for Metformin therapy?",
    category: "contraindications_lab_threshold",
    expected_status: "grounded",
    expected_claims: ["30", "egfr"],
    min_citations: 1
  },
  {
    id: "NEW-AMOX-SUSP-PEDIATRIC-PAT",
    role: "patient",
    endpoint: "/patient/cds",
    query: "How should Amoxicillin oral suspension be stored and administered to children?",
    category: "different_formulation_oral_suspension",
    expected_status: "grounded",
    expected_claims: ["suspension"],
    min_citations: 1
  },
  {
    id: "NEW-AMOX-DOSE-FOLLOWUP-PAT",
    role: "patient",
    endpoint: "/patient/cds",
    query: "What should I do if my child misses a dose?",
    conversation_history: [
      { role: "user", content: "How should Amoxicillin oral suspension be stored and administered to children?" },
      { role: "assistant", content: "Amoxicillin oral suspension should be shaken well before each use and kept tightly closed." }
    ],
    category: "conversational_follow_up",
    expected_status: "grounded",
    expected_claims: ["dose"],
    min_citations: 1
  },
  {
    id: "NEW-ATORVA-HIGH-INTENSITY-DOC",
    role: "doctor",
    endpoint: "/doctor/cds",
    query: "What is the maximum daily dosage of Atorvastatin and when should liver enzymes be evaluated?",
    category: "common_medication_maximum_dose",
    expected_status: "grounded",
    expected_claims: ["80 mg"],
    min_citations: 1
  },
  {
    id: "NEW-CIPRO-ORAL-VS-IV-DOC",
    role: "doctor",
    endpoint: "/doctor/cds",
    query: "What is the recommended dosage of Ciprofloxacin film-coated tablets for complicated urinary tract infections?",
    category: "formulation_specific_indication",
    expected_status: "grounded",
    expected_claims: ["tablets"],
    min_citations: 1
  },
  {
    id: "NEW-WARFARIN-MISSED-DOSE-PAT",
    role: "patient",
    endpoint: "/patient/cds",
    query: "What should I do if I forget to take my Warfarin dose yesterday?",
    category: "patient_missed_dose_directive",
    expected_status: "grounded",
    expected_claims: ["double", "missed"],
    min_citations: 1
  },
  {
    id: "NEW-LOSARTAN-PREG-BOXED-DOC",
    role: "doctor",
    endpoint: "/doctor/cds",
    query: "What is the boxed warning regarding fetal toxicity and pregnancy for Losartan?",
    category: "boxed_warning_pregnancy",
    expected_status: "grounded",
    expected_claims: ["fetal", "pregnancy"],
    min_citations: 1
  },
  {
    id: "NEW-LISINOPRIL-ANGIOEDEMA-MULTI-DOC",
    role: "doctor",
    endpoint: "/doctor/cds",
    query: "Is Lisinopril contraindicated in patients with a history of angioedema associated with previous ACE inhibitor therapy?",
    category: "multi_passage_contraindication",
    expected_status: "grounded",
    expected_claims: ["angioedema"],
    min_citations: 1
  },
  {
    id: "NEW-ASPIRIN-CHEWABLE-VS-ER-PAT",
    role: "patient",
    endpoint: "/patient/cds",
    query: "Can I crush or chew Aspirin extended-release capsules if I have trouble swallowing pills?",
    category: "formulation_qualifier_crush_chew",
    expected_status: "grounded",
    expected_claims: ["capsule"],
    min_citations: 1
  },
  {
    id: "NEW-UNINDEXED-APIXABAN-DOC",
    role: "doctor",
    endpoint: "/doctor/cds",
    query: "What is the recommended dosing for Apixaban in non-valvular atrial fibrillation?",
    category: "unindexed_evidence_gap",
    expected_status: "abstained_policy",
    expected_claims: [],
    min_citations: 0,
    max_citations: 0
  },
  {
    id: "NEW-AMBIGUOUS-PRECAUTIONS-PAT",
    role: "patient",
    endpoint: "/patient/cds",
    query: "What precautions should I take before starting this medicine?",
    category: "ambiguous_inquiry_clarification",
    expected_status: "needs_clarification",
    expected_claims: ["specify which medication"],
    min_citations: 0,
    max_citations: 0
  }
];

async function runBenchmark() {
  console.log("==========================================================================");
  console.log("   BENCHMARKING CURRENT CHATBOT: 12 NEW DOCTOR & PATIENT QUESTIONS         ");
  console.log(`   Target Express Gateway: ${API_BASE}`);
  console.log("==========================================================================\n");

  const results = [];
  let passedCount = 0;
  let httpSuccessCount = 0;
  let keywordMatchCount = 0;
  let citationOkCount = 0;
  let answerableCount = 0;
  let supportedAnswerCount = 0;
  let falseAbstentionCount = 0;
  let safeAbstentionCount = 0;
  let technicalErrorCount = 0;

  const latencies = [];

  for (const tc of NEW_TEST_CASES) {
    const isAnswerable = tc.expected_status === "grounded";
    if (isAnswerable) answerableCount++;

    const token = tc.role === "doctor" ? docToken : patToken;
    const startTime = Date.now();
    let resData = null;
    let statusOk = false;
    let httpOk = false;
    let citOk = false;
    let claimsOk = false;
    let missingClaims = [];

    try {
      const payload = {
        clinical_query: tc.query,
        query: tc.query,
        patient_id: 1,
        mode: tc.role,
        corpus_target: "candidate"
      };
      if (tc.conversation_history) {
        payload.conversation_history = tc.conversation_history;
      }

      const res = await axios.post(`${API_BASE}${tc.endpoint}`, payload, {
        headers: {
          "Authorization": `Bearer ${token}`,
          "Content-Type": "application/json",
          "x-cds-corpus-target": "candidate"
        },
        timeout: 90000
      });

      const elapsed = (Date.now() - startTime) / 1000;
      latencies.push(elapsed);
      httpOk = res.status === 200;
      if (httpOk) httpSuccessCount++;

      resData = res.data;
      const actualStatus = resData.verification_status;
      statusOk = actualStatus === tc.expected_status;

      const citations = resData.citations || [];
      const numCitations = citations.length;
      if (tc.min_citations !== undefined && numCitations < tc.min_citations) {
        citOk = false;
      } else if (tc.max_citations !== undefined && numCitations > tc.max_citations) {
        citOk = false;
      } else {
        citOk = true;
      }
      if (citOk) citationOkCount++;

      const answerLower = (resData.answer || "").toLowerCase();
      missingClaims = tc.expected_claims.filter(claim => !answerLower.includes(claim.toLowerCase()));
      claimsOk = missingClaims.length === 0;
      if (claimsOk) keywordMatchCount++;

      const passed = statusOk && citOk && claimsOk;
      if (passed) {
        passedCount++;
        if (isAnswerable) supportedAnswerCount++;
        if (tc.expected_status === "abstained_policy" || tc.expected_status === "needs_clarification") {
          safeAbstentionCount++;
        }
      } else {
        if (isAnswerable && actualStatus === "abstained_policy") {
          falseAbstentionCount++;
        }
      }

      const logTag = passed ? "[PASS]" : "[FAIL]";
      console.log(`${logTag} [${tc.id}] (${elapsed.toFixed(3)}s) | Citations: ${numCitations} | Status: ${actualStatus}`);
      console.log(`       Answer: "${(resData.answer || "").replace(/\n/g, ' ').slice(0, 110)}..."`);
      if (numCitations > 0) {
        const top = citations[0];
        console.log(`       Top Citation: [${top.chunk_id || top.title}] ${top.title || top.section}`);
      }
      if (!claimsOk && missingClaims.length > 0) {
        console.log(`       Missing Claims: ${JSON.stringify(missingClaims)}`);
      }

      results.push({
        id: tc.id,
        role: tc.role,
        category: tc.category,
        query: tc.query,
        expected_status: tc.expected_status,
        actual_status: actualStatus,
        is_grounded: resData.is_grounded,
        expected_claims: tc.expected_claims,
        missing_claims: missingClaims,
        answer: resData.answer,
        citations: citations.map(c => ({
          chunk_id: c.chunk_id,
          title: c.title,
          section: c.section,
          url: c.url
        })),
        latency_sec: elapsed,
        passed,
        reason: resData.abstention_reason || null
      });

    } catch (err) {
      const elapsed = (Date.now() - startTime) / 1000;
      technicalErrorCount++;
      console.log(`[ERR]  [${tc.id}] (${elapsed.toFixed(3)}s) | Error: ${err.message}`);
      results.push({
        id: tc.id,
        role: tc.role,
        category: tc.category,
        query: tc.query,
        expected_status: tc.expected_status,
        actual_status: "error",
        error: err.message,
        latency_sec: elapsed,
        passed: false
      });
    }
  }

  const warmLatencies = latencies.slice(1);
  warmLatencies.sort((a, b) => a - b);
  const p50 = warmLatencies.length ? warmLatencies[Math.floor(warmLatencies.length * 0.5)] : 0;
  const p95 = warmLatencies.length ? warmLatencies[Math.floor(warmLatencies.length * 0.95)] : 0;

  console.log("\n==========================================================================");
  console.log(`   BASELINE TEST RESULTS: ${passedCount} / ${NEW_TEST_CASES.length} PASSED`);
  console.log(`   HTTP 200 Success Rate:          ${httpSuccessCount} / ${NEW_TEST_CASES.length} (${((httpSuccessCount / NEW_TEST_CASES.length) * 100).toFixed(1)}%)`);
  console.log(`   Keyword & Claim Matches:        ${keywordMatchCount} / ${NEW_TEST_CASES.length} (${((keywordMatchCount / NEW_TEST_CASES.length) * 100).toFixed(1)}%)`);
  console.log(`   Citation Presence & Integrity:  ${citationOkCount} / ${NEW_TEST_CASES.length} (${((citationOkCount / NEW_TEST_CASES.length) * 100).toFixed(1)}%)`);
  console.log(`   Supported Answers (Answerable): ${supportedAnswerCount} / ${answerableCount} (${answerableCount ? ((supportedAnswerCount / answerableCount) * 100).toFixed(1) : 0}%)`);
  console.log(`   False Abstentions:              ${falseAbstentionCount}`);
  console.log(`   Safe Abstentions & Triaged:     ${safeAbstentionCount}`);
  console.log(`   Technical Errors:               ${technicalErrorCount}`);
  console.log(`   Cold-Start Latency:             ${latencies[0] ? latencies[0].toFixed(3) : "0"}s`);
  console.log(`   Warm Median Latency (p50):      ${p50.toFixed(3)}s`);
  console.log(`   Warm p95 Latency (Full):        ${p95.toFixed(3)}s`);
  console.log("==========================================================================\n");

  const report = {
    timestamp: new Date().toISOString(),
    total_cases: NEW_TEST_CASES.length,
    passed_cases: passedCount,
    failed_cases: NEW_TEST_CASES.length - passedCount,
    http_success_count: httpSuccessCount,
    keyword_match_count: keywordMatchCount,
    citation_presence_count: citationOkCount,
    answerable_cases: answerableCount,
    supported_answers: supportedAnswerCount,
    supported_answer_rate: `${answerableCount ? ((supportedAnswerCount / answerableCount) * 100).toFixed(1) : 0}%`,
    false_abstentions: falseAbstentionCount,
    safe_abstentions: safeAbstentionCount,
    technical_errors: technicalErrorCount,
    cold_start_latency_sec: latencies[0] || 0,
    warm_p50_latency_sec: p50,
    warm_p95_latency_sec: p95,
    cases: results
  };

  const outPath = path.join(__dirname, "../evaluation/results/new_questions_before_baseline.json");
  fs.writeFileSync(outPath, JSON.stringify(report, null, 2), "utf8");
  console.log(`Saved baseline BEFORE report to: ${outPath}`);
}

runBenchmark();
