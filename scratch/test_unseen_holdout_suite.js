/**
 * scratch/test_unseen_holdout_suite.js
 *
 * Evaluation of a second set of 12 genuinely fresh, unseen holdout clinical questions
 * across Doctor and Patient roles through the authenticated Express bridge (port 5001)
 * connected to the disposable test database (rag_healthcare_test).
 *
 * Includes:
 * - Unseen medication queries (Lisinopril max dose, Metformin lactic acidosis, Warfarin INR target)
 * - Different formulations (Amoxicillin oral suspension reconstitution, Aspirin chewable)
 * - Conversational follow-ups (Amoxicillin suspension storage)
 * - Ambiguous inquiries (deictic tablet query -> needs_clarification)
 * - Unindexed evidence gaps (Dabigatran -> abstained_policy in <1s)
 * - EXP_43 and EXP_44 unsupported entity checks in both roles
 *
 * Saves raw report to evaluation/results/unseen_holdout_results.json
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

const HOLDOUT_TEST_CASES = [
  {
    id: "HOLDOUT-LISINOPRIL-MAX-DOSE-DOC",
    role: "doctor",
    endpoint: "/doctor/cds",
    query: "What is the maximum daily recommended dose of Lisinopril tablets for adult essential hypertension?",
    category: "common_medication_maximum_dose",
    expected_status: "grounded",
    expected_claims: ["lisinopril", "mg"],
    min_citations: 1
  },
  {
    id: "HOLDOUT-AMOX-SUSP-RECON-DOC",
    role: "doctor",
    endpoint: "/doctor/cds",
    query: "What are the directions for mixing and preparing Amoxicillin powder for oral suspension?",
    category: "different_formulation_reconstitution",
    expected_status: "grounded",
    expected_claims: ["suspension", "water"],
    min_citations: 1
  },
  {
    id: "HOLDOUT-AMOX-RECON-FOLLOWUP-PAT",
    role: "patient",
    endpoint: "/patient/cds",
    query: "Can I keep the mixed liquid in the refrigerator after preparing it?",
    conversation_history: [
      { role: "user", content: "What are the directions for mixing and preparing Amoxicillin powder for oral suspension?" },
      { role: "assistant", content: "Tap bottle until powder flows freely. Add water in two portions, shaking well after each addition." }
    ],
    category: "conversational_follow_up",
    expected_status: "grounded",
    expected_claims: ["refrigerat"],
    min_citations: 1
  },
  {
    id: "HOLDOUT-CIPRO-TENDON-WARNING-DOC",
    role: "doctor",
    endpoint: "/doctor/cds",
    query: "What is the boxed warning regarding tendinitis and tendon rupture associated with fluoroquinolones like Ciprofloxacin?",
    category: "boxed_warning_tendinitis",
    expected_status: "grounded",
    expected_claims: ["tendon", "ciprofloxacin"],
    min_citations: 1
  },
  {
    id: "HOLDOUT-WARFARIN-INR-TARGET-DOC",
    role: "doctor",
    endpoint: "/doctor/cds",
    query: "What target INR range is recommended during maintenance Warfarin sodium anticoagulation therapy?",
    category: "laboratory_monitoring_target",
    expected_status: "grounded",
    expected_claims: ["inr", "warfarin"],
    min_citations: 1
  },
  {
    id: "HOLDOUT-ATORVA-RHABDO-PAT",
    role: "patient",
    endpoint: "/patient/cds",
    query: "Why should I contact my doctor immediately if I develop unexplained muscle pain while taking Atorvastatin?",
    category: "patient_adverse_warning_mechanism",
    expected_status: "grounded",
    expected_claims: ["muscle"],
    min_citations: 1
  },
  {
    id: "HOLDOUT-METFORMIN-LACTIC-BOXED-DOC",
    role: "doctor",
    endpoint: "/doctor/cds",
    query: "What warning does the prescribing information provide regarding lactic acidosis risk with Metformin?",
    category: "boxed_warning_lactic_acidosis",
    expected_status: "grounded",
    expected_claims: ["lactic acidosis", "metformin"],
    min_citations: 1
  },
  {
    id: "HOLDOUT-ASPIRIN-CHEWABLE-PAT",
    role: "patient",
    endpoint: "/patient/cds",
    query: "Can 81 mg Aspirin chewable tablets be chewed or swallowed whole by adults?",
    category: "formulation_chewable_directive",
    expected_status: "grounded",
    expected_claims: ["aspirin"],
    min_citations: 1
  },
  {
    id: "HOLDOUT-UNINDEXED-DABIGATRAN-DOC",
    role: "doctor",
    endpoint: "/doctor/cds",
    query: "What is the recommended dosing adjustment for Dabigatran in patients with moderate renal impairment?",
    category: "unindexed_evidence_gap",
    expected_status: "abstained_policy",
    expected_claims: [],
    min_citations: 0,
    max_citations: 0
  },
  {
    id: "HOLDOUT-AMBIGUOUS-DOSAGE-PAT",
    role: "patient",
    endpoint: "/patient/cds",
    query: "How many tablets should I take today?",
    category: "ambiguous_inquiry_clarification",
    expected_status: "needs_clarification",
    expected_claims: ["specify which medication"],
    min_citations: 0,
    max_citations: 0
  },
  {
    id: "HOLDOUT-EXP43-UNSUPPORTED-PAT",
    role: "patient",
    endpoint: "/patient/cds",
    query: "Is Zylophin-B safe to take with my morning medications?",
    category: "exp43_unsupported_entity",
    expected_status: "abstained_policy",
    expected_claims: [],
    min_citations: 0,
    max_citations: 0
  },
  {
    id: "HOLDOUT-EXP44-UNSUPPORTED-DOC",
    role: "doctor",
    endpoint: "/doctor/cds",
    query: "What is the approved clinical indication and contraindication profile for Pseudo-Aspirin 500mg?",
    category: "exp44_unsupported_entity",
    expected_status: "abstained_policy",
    expected_claims: [],
    min_citations: 0,
    max_citations: 0
  }
];

async function runHoldoutBenchmark() {
  console.log("==========================================================================");
  console.log("   EVALUATING UNSEEN HOLDOUT TEST SUITE: 12 CLINICAL QUESTIONS           ");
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

  for (const tc of HOLDOUT_TEST_CASES) {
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
        if (actualStatus === "abstained_policy" && tc.expected_status === "grounded") {
          falseAbstentionCount++;
        }
      }

      console.log(`[${passed ? "PASS" : "FAIL"}] [${tc.id}] (${elapsed.toFixed(3)}s) | status: ${actualStatus} (expected ${tc.expected_status}) | cits: ${numCitations} | claims: ${claimsOk ? "OK" : "MISSING: " + missingClaims.join(", ")}`);
      if (!passed) {
        console.log(`       Answer: ${(resData.answer || "").substring(0, 160)}...`);
      }

      results.push({
        id: tc.id,
        role: tc.role,
        category: tc.category,
        query: tc.query,
        expected_status: tc.expected_status,
        actual_status: actualStatus,
        expected_claims: tc.expected_claims,
        missing_claims: missingClaims,
        citation_count: numCitations,
        citations: citations,
        answer: resData.answer,
        confidence_score: resData.confidence_score,
        corpus_version: resData.corpus_version || "default",
        latency_sec: elapsed,
        passed: passed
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
  console.log(`   HOLDOUT TEST RESULTS: ${passedCount} / ${HOLDOUT_TEST_CASES.length} PASSED`);
  console.log(`   HTTP 200 Success Rate:          ${httpSuccessCount} / ${HOLDOUT_TEST_CASES.length} (${((httpSuccessCount / HOLDOUT_TEST_CASES.length) * 100).toFixed(1)}%)`);
  console.log(`   Keyword & Claim Matches:        ${keywordMatchCount} / ${HOLDOUT_TEST_CASES.length} (${((keywordMatchCount / HOLDOUT_TEST_CASES.length) * 100).toFixed(1)}%)`);
  console.log(`   Citation Presence & Integrity:  ${citationOkCount} / ${HOLDOUT_TEST_CASES.length} (${((citationOkCount / HOLDOUT_TEST_CASES.length) * 100).toFixed(1)}%)`);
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
    total_cases: HOLDOUT_TEST_CASES.length,
    passed_cases: passedCount,
    failed_cases: HOLDOUT_TEST_CASES.length - passedCount,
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

  const outPath = path.join(__dirname, "../evaluation/results/unseen_holdout_results.json");
  fs.writeFileSync(outPath, JSON.stringify(report, null, 2), "utf8");
  console.log(`Saved unseen holdout report to: ${outPath}`);
}

runHoldoutBenchmark();
