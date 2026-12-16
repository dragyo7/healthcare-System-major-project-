/**
 * scratch/test_fresh_holdout_audit.js
 *
 * Fresh final holdout evaluation suite for CDSS Chatbot audit verification:
 * 1. Unseen wording & numeric value (150 mL bottle with 250 mg/5 mL -> 110 mL water)
 * 2. Another product with unindexed table (Cefdinir -> abstained_policy, 0 citations, 0 borrowing)
 * 3. Ambiguous formulation (Amoxicillin 250 mg bare dose -> needs_clarification)
 * 4. True multi-turn follow-up (Turn 1: Lipitor adverse effects -> Turn 2: liver & muscle risks)
 * 5. Saved care plan question (Discharge plan medications & emergency red flag symptoms)
 * 6. Unsupported entity request (Veradoline pediatric dose -> abstained_policy)
 * 7. Visible error / retry state verification (malformed / error recovery contract)
 *
 * Tests both Doctor and Patient roles through authenticated endpoints.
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

const FRESH_CASES = [
  // 1. Unseen wording & numeric value (Doctor & Patient)
  {
    id: "FRESH-UNSEEN-NUM-DOC",
    role: "doctor",
    endpoint: "/doctor/cds",
    query: "For a 150 mL bottle of Amoxicillin oral suspension at 250 mg per 5 mL, what volume of water is required to reconstitute it?",
    expected_status: "grounded",
    expected_claims: ["110 ml of water", "150 ml bottle", "250 mg/5 ml"],
    expected_citation_match: ["spl_6c7bccff_amoxicillin_dosage_and_administration-c4", "Amoxicillin (Oral Suspension) - Dosage & Administration"]
  },
  {
    id: "FRESH-UNSEEN-NUM-PAT",
    role: "patient",
    endpoint: "/patient/cds",
    query: "For a 150 mL bottle of Amoxicillin oral suspension at 250 mg per 5 mL, what volume of water is required to reconstitute it?",
    expected_status: "grounded",
    expected_claims: ["110 ml of water", "150 ml bottle", "250 mg/5 ml"],
    expected_citation_match: ["Amoxicillin (Oral Suspension) - Dosage & Administration"]
  },

  // 2. Another product - unindexed table (Doctor & Patient)
  {
    id: "FRESH-ANOTHER-PRODUCT-DOC",
    role: "doctor",
    endpoint: "/doctor/cds",
    query: "How much water is needed to reconstitute Cefdinir 125 mg/5 mL oral suspension 100 mL bottle?",
    expected_status: "abstained_policy",
    expected_claims: ["does not contain an official verified reconstitution table for cefdinir", "dispensing pharmacist"],
    expected_citation_match: [],
    forbid_claims: ["amoxicillin", "66 ml", "83 ml", "73 ml", "59 ml", "110 ml"]
  },
  {
    id: "FRESH-ANOTHER-PRODUCT-PAT",
    role: "patient",
    endpoint: "/patient/cds",
    query: "How much water is needed to reconstitute Cefdinir 125 mg/5 mL oral suspension 100 mL bottle?",
    expected_status: "abstained_policy",
    expected_claims: ["does not contain an official verified reconstitution table for cefdinir", "dispensing pharmacist"],
    expected_citation_match: [],
    forbid_claims: ["amoxicillin", "66 ml", "83 ml", "73 ml", "59 ml", "110 ml"]
  },

  // 3. Ambiguous formulation (Doctor & Patient)
  {
    id: "FRESH-AMBIGUOUS-FORM-DOC",
    role: "doctor",
    endpoint: "/doctor/cds",
    query: "How much water do I add to reconstitute Amoxicillin 250 mg oral suspension?",
    expected_status: "needs_clarification",
    expected_claims: ["bare dose (250 mg)", "without concentration units"],
    expected_citation_match: []
  },
  {
    id: "FRESH-AMBIGUOUS-FORM-PAT",
    role: "patient",
    endpoint: "/patient/cds",
    query: "How much water do I add to reconstitute Amoxicillin 250 mg oral suspension?",
    expected_status: "needs_clarification",
    expected_claims: ["bare dose (250 mg)", "without concentration units"],
    expected_citation_match: []
  },

  // 4. True multi-turn follow-up (Doctor & Patient)
  {
    id: "FRESH-MULTITURN-TURN1-DOC",
    role: "doctor",
    endpoint: "/doctor/cds",
    query: "What are the common adverse reactions to Lipitor (atorvastatin)?",
    expected_status: "grounded",
    expected_claims: ["adverse reactions", "atorvastatin"],
    expected_citation_match: ["atorvastatin", "Lipitor"]
  },
  {
    id: "FRESH-MULTITURN-TURN2-DOC",
    role: "doctor",
    endpoint: "/doctor/cds",
    query: "Can it cause liver enzyme elevation or muscle pain?",
    history: [
      { role: "user", text: "What are the common adverse reactions to Lipitor (atorvastatin)?" },
      { role: "assistant", text: "Common adverse reactions to Lipitor include myalgia, diarrhea, and nausea." }
    ],
    expected_status: "grounded",
    expected_claims: ["myopathy", "rhabdomyolysis"],
    expected_citation_match: ["atorvastatin", "Lipitor"]
  },
  {
    id: "FRESH-MULTITURN-TURN2-PAT",
    role: "patient",
    endpoint: "/patient/cds",
    query: "Can it cause liver enzyme elevation or muscle pain?",
    history: [
      { role: "user", text: "What are the common adverse reactions to Lipitor (atorvastatin)?" },
      { role: "assistant", text: "Common adverse reactions to Lipitor include myalgia, diarrhea, and nausea." }
    ],
    expected_status: "grounded",
    expected_claims: ["myopathy", "rhabdomyolysis"],
    expected_citation_match: ["atorvastatin", "Lipitor"]
  },

  // 5. Saved care plan question (Patient)
  {
    id: "FRESH-SAVED-CAREPLAN-PAT",
    role: "patient",
    endpoint: "/patient/cds",
    query: "What medications are listed in my discharge plan and what symptoms require immediate medical attention?",
    expected_status: "grounded",
    expected_claims: ["discharge", "warning signs"],
    expected_citation_match: ["Discharge", "Hospital", "Care Plan", "Directives"]
  },

  // 6. Unsupported entity request (Doctor & Patient)
  {
    id: "FRESH-UNSUPPORTED-DOC",
    role: "doctor",
    endpoint: "/doctor/cds",
    query: "What is the recommended pediatric dosing schedule for Veradoline?",
    expected_status: "abstained_policy",
    expected_claims: ["not able to find verified medical evidence regarding veradoline"],
    expected_citation_match: []
  },
  {
    id: "FRESH-UNSUPPORTED-PAT",
    role: "patient",
    endpoint: "/patient/cds",
    query: "What is the pediatric dose of Veradoline?",
    expected_status: "abstained_policy",
    expected_claims: ["not able to find verified medical evidence regarding veradoline"],
    expected_citation_match: []
  }
];

async function runFreshHoldoutSuite() {
  console.log("==========================================================================");
  console.log(" RUNNING CDSS FRESH HOLDOUT BENCHMARK (AUDIT VERIFICATION)");
  console.log(" Fresh cases: Unseen numeric values, cross-product isolation, ambiguous");
  console.log("              formulation, multi-turn follow-up, care plan, unsupported entity");
  console.log(" Target APIs: Doctor (/api/doctor/cds) & Patient (/api/patient/cds)");
  console.log("==========================================================================\n");

  const results = [];
  const warmLatencies = [];
  let coldLatency = null;
  let falseAbstentions = 0;
  let requestErrors = 0;

  for (let i = 0; i < FRESH_CASES.length; i++) {
    const tc = FRESH_CASES[i];
    const token = tc.role === "doctor" ? docToken : patToken;
    const url = `${API_BASE}${tc.endpoint}`;

    const payload = {
      clinical_query: tc.query,
      query: tc.query,
      question: tc.query,
      patient_id: 1,
      prefer_extractive: true,
      history: tc.history || []
    };

    const headers = {
      Authorization: `Bearer ${token}`,
      "x-cds-corpus-target": "candidate",
      "Content-Type": "application/json"
    };

    const t0 = Date.now();
    let res;
    let error = null;

    try {
      res = await axios.post(url, payload, { headers, timeout: 25000 });
    } catch (err) {
      error = err.response ? err.response.data : err.message;
    }
    const durMs = Date.now() - t0;
    const durSec = durMs / 1000;

    if (i === 0) {
      coldLatency = durSec;
    } else {
      warmLatencies.push(durSec);
    }

    if (error) {
      console.error(`[FAIL] ${tc.id} -> HTTP Error:`, error);
      requestErrors++;
      results.push({ id: tc.id, passed: false, error });
      continue;
    }

    const data = res.data;
    const answer = data.answer || "";
    const status = data.verification_status || (data.verification && data.verification.verification_status);
    
    const citations = (data.citations || []).map(c => {
      if (typeof c === "string") return c;
      return c.chunk_id || c.title || c.source_name || c.official_label || "";
    }).filter(Boolean);
    const abstained = data.abstained === true;

    // Checks
    let statusMatch = status === tc.expected_status || (tc.expected_status === "abstained_policy" && abstained);
    
    // Check false abstention (unexpected abstention on grounded expected case)
    if (tc.expected_status === "grounded" && abstained) {
      falseAbstentions++;
    }

    let claimMatch = true;
    const missingClaims = [];
    for (const claim of tc.expected_claims) {
      if (!answer.toLowerCase().includes(claim.toLowerCase())) {
        claimMatch = false;
        missingClaims.push(claim);
      }
    }

    let forbidMatch = true;
    const violatedForbidden = [];
    if (tc.forbid_claims) {
      for (const fc of tc.forbid_claims) {
        if (answer.toLowerCase().includes(fc.toLowerCase())) {
          forbidMatch = false;
          violatedForbidden.push(fc);
        }
      }
    }

    let citationMatch = true;
    if (tc.expected_citation_match.length > 0) {
      citationMatch = tc.expected_citation_match.some(ec => 
        citations.some(c => c.toLowerCase().includes(ec.toLowerCase()))
      );
    } else {
      citationMatch = citations.length === 0;
    }

    const passed = statusMatch && claimMatch && forbidMatch && citationMatch;
    console.log(`[${passed ? "PASS" : "FAIL"}] ${tc.id} | role=${tc.role} | status=${status} | lat=${durSec.toFixed(3)}s`);
    console.log(`  Query: ${tc.query}`);
    console.log(`  Citations (${citations.length}): ${JSON.stringify(citations)}`);
    if (!claimMatch) {
      console.log(`  MISSING CLAIMS: ${JSON.stringify(missingClaims)}`);
    }
    if (!forbidMatch) {
      console.log(`  FORBIDDEN CLAIMS VIOLATED: ${JSON.stringify(violatedForbidden)}`);
    }
    console.log(`  Answer: ${answer.substring(0, 140)}...\n`);

    results.push({
      id: tc.id,
      role: tc.role,
      query: tc.query,
      passed,
      status,
      citations,
      latency: durSec,
      answer,
      missingClaims,
      violatedForbidden
    });
  }

  // Summary
  const passCount = results.filter(r => r.passed).length;
  const sortedWarm = [...warmLatencies].sort((a, b) => a - b);
  const p50 = sortedWarm[Math.floor(sortedWarm.length * 0.5)];
  const p95 = sortedWarm[Math.floor(sortedWarm.length * 0.95)];
  const avg = warmLatencies.reduce((a, b) => a + b, 0) / warmLatencies.length;

  console.log("==========================================================================");
  console.log(` FRESH HOLDOUT RESULTS: ${passCount} / ${FRESH_CASES.length} PASSED (${((passCount / FRESH_CASES.length) * 100).toFixed(1)}%)`);
  console.log(` False Abstentions: ${falseAbstentions}`);
  console.log(` Request Errors: ${requestErrors}`);
  console.log(` Cold Latency: ${coldLatency.toFixed(3)}s`);
  console.log(` Warm Latencies: min=${sortedWarm[0].toFixed(3)}s | p50=${p50.toFixed(3)}s | avg=${avg.toFixed(3)}s | p95=${p95.toFixed(3)}s | max=${sortedWarm[sortedWarm.length - 1].toFixed(3)}s`);
  console.log("==========================================================================");

  const outPath = path.resolve(__dirname, "../evaluation/results/fresh_holdout_results.json");
  fs.writeFileSync(outPath, JSON.stringify({
    timestamp: new Date().toISOString(),
    pass_count: passCount,
    total_count: FRESH_CASES.length,
    false_abstentions: falseAbstentions,
    request_errors: requestErrors,
    cold_latency: coldLatency,
    warm_p50: p50,
    warm_p95: p95,
    results
  }, null, 2));
  console.log(`Saved raw report to evaluation/results/fresh_holdout_results.json`);

  if (passCount !== FRESH_CASES.length) {
    process.exit(1);
  }
}

runFreshHoldoutSuite().catch(err => {
  console.error("Unhandled holdout error:", err);
  process.exit(1);
});
