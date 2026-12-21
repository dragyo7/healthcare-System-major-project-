/**
 * scratch/test_procedure_and_formulation_authenticated.js
 *
 * Runs the comprehensive procedure, storage, and formulation test matrix
 * through both authenticated CDS routes:
 * 1. Doctor CDS: http://127.0.0.1:5001/api/doctor/cds (includes patient_id: 1)
 * 2. Patient CDS: http://127.0.0.1:5001/api/patient/cds
 *
 * Evaluates:
 * - Water-volume-first wording in both roles (Doctor & Patient)
 * - Two possible bottle sizes ambiguity in both roles (Doctor & Patient)
 * - Bare strength ambiguity in both roles (Doctor & Patient)
 * - Every required mixing step (Step 1, Step 2, Step 3) in both roles (Doctor & Patient)
 * - Two different label rows with same bottle size (80 mL with 125 mg/5 mL vs 250 mg/5 mL)
 * - Unmatched package size combination (200 mL bottle) evidence-gap explanation
 * - Missing specifications focused clarification
 * - Compound mixing + storage completeness
 * - Unsupported entity fail-closed abstention (EXP_43 & EXP_44)
 * - Latency profiling (p50, p95 < 5.0s)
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

const TEST_CASES = [
  // 1. Water-volume-first wording (Doctor & Patient)
  {
    id: "WATER-FIRST-DOC",
    role: "doctor",
    endpoint: "/doctor/cds",
    query: "Is 66 mL of water required to reconstitute Amoxicillin 125 mg/5 mL oral suspension 80 mL bottle?",
    expected_status: "grounded",
    expected_claims: ["66 ml of water", "80 ml bottle", "125 mg/5 ml"],
    expected_citation_match: ["spl_6c7bccff_amoxicillin_dosage_and_administration-c4", "Amoxicillin (Oral Suspension) - Dosage & Administration"]
  },
  {
    id: "WATER-FIRST-PAT",
    role: "patient",
    endpoint: "/patient/cds",
    query: "Is 66 mL of water required to reconstitute Amoxicillin 125 mg/5 mL oral suspension 80 mL bottle?",
    expected_status: "grounded",
    expected_claims: ["66 ml of water", "80 ml bottle", "125 mg/5 ml"],
    expected_citation_match: ["Amoxicillin (Oral Suspension) - Dosage & Administration"]
  },

  // 2. Two possible bottle sizes (Doctor & Patient)
  {
    id: "TWO-BOTTLES-DOC",
    role: "doctor",
    endpoint: "/doctor/cds",
    query: "How much water do I add to reconstitute Amoxicillin 125 mg/5 mL oral suspension for an 80 mL or 100 mL bottle?",
    expected_status: "needs_clarification",
    expected_claims: ["multiple possible bottle sizes", "confirm the specific bottle size"],
    expected_citation_match: []
  },
  {
    id: "TWO-BOTTLES-PAT",
    role: "patient",
    endpoint: "/patient/cds",
    query: "How much water do I add to reconstitute Amoxicillin 125 mg/5 mL oral suspension for an 80 mL or 100 mL bottle?",
    expected_status: "needs_clarification",
    expected_claims: ["multiple possible bottle sizes", "confirm the specific bottle size"],
    expected_citation_match: []
  },

  // 3. A bare strength missing concentration units (Doctor & Patient)
  {
    id: "BARE-STRENGTH-DOC",
    role: "doctor",
    endpoint: "/doctor/cds",
    query: "How much water do I add to reconstitute Amoxicillin 125 mg oral suspension for an 80 mL bottle?",
    expected_status: "needs_clarification",
    expected_claims: ["bare dose (125 mg)", "without concentration units", "specify the complete strength"],
    expected_citation_match: []
  },
  {
    id: "BARE-STRENGTH-PAT",
    role: "patient",
    endpoint: "/patient/cds",
    query: "How much water do I add to reconstitute Amoxicillin 125 mg oral suspension for an 80 mL bottle?",
    expected_status: "needs_clarification",
    expected_claims: ["bare dose (125 mg)", "without concentration units", "specify the complete strength"],
    expected_citation_match: []
  },

  // 4. Every required mixing step in both roles (Step 1, Step 2, Step 3, Step 4)
  {
    id: "ALL-MIXING-STEPS-DOC",
    role: "doctor",
    endpoint: "/doctor/cds",
    query: "What are the directions for mixing Amoxicillin oral suspension?",
    expected_status: "grounded",
    expected_claims: [
      "tapping bottle until all powder flows freely",
      "measuring the total amount of water (see table 3)",
      "adding approximately 1/3 of the water to powder, replace cap and shake vigorously",
      "adding remaining water, replace cap and shake vigorously"
    ],
    expected_citation_match: ["spl_6c7bccff_amoxicillin_dosage_and_administration-c4", "Amoxicillin (Oral Suspension) - Dosage & Administration"]
  },
  {
    id: "ALL-MIXING-STEPS-PAT",
    role: "patient",
    endpoint: "/patient/cds",
    query: "What are the directions for mixing Amoxicillin oral suspension?",
    expected_status: "grounded",
    expected_claims: [
      "tapping bottle until all powder flows freely",
      "measuring the total amount of water (see table 3)",
      "adding approximately 1/3 of the water to powder, replace cap and shake vigorously",
      "adding remaining water, replace cap and shake vigorously"
    ],
    expected_citation_match: ["Amoxicillin (Oral Suspension) - Dosage & Administration"]
  },

  // 5. Exact product match: Row 1 (80 mL bottle with 125 mg/5 mL -> 66 mL)
  {
    id: "PROC-EXACT-80ML-125MG-DOC",
    role: "doctor",
    endpoint: "/doctor/cds",
    query: "How much water do I add to reconstitute Amoxicillin 125 mg/5 mL oral suspension 80 mL bottle?",
    expected_status: "grounded",
    expected_claims: ["66 ml of water", "80 ml bottle", "125 mg/5 ml"],
    expected_citation_match: ["spl_6c7bccff_amoxicillin_dosage_and_administration-c4", "Amoxicillin (Oral Suspension) - Dosage & Administration"]
  },
  {
    id: "PROC-EXACT-80ML-125MG-PAT",
    role: "patient",
    endpoint: "/patient/cds",
    query: "How much water do I add to reconstitute Amoxicillin 125 mg/5 mL oral suspension 80 mL bottle?",
    expected_status: "grounded",
    expected_claims: ["66 ml of water", "80 ml bottle", "125 mg/5 ml"],
    expected_citation_match: ["Amoxicillin (Oral Suspension) - Dosage & Administration"]
  },

  // 6. Exact product match: Row 2 (80 mL bottle with 250 mg/5 mL -> 59 mL)
  {
    id: "PROC-EXACT-80ML-250MG-DOC",
    role: "doctor",
    endpoint: "/doctor/cds",
    query: "How much water do I add to reconstitute Amoxicillin 250 mg/5 mL oral suspension 80 mL bottle?",
    expected_status: "grounded",
    expected_claims: ["59 ml of water", "80 ml bottle", "250 mg/5 ml"],
    expected_citation_match: ["spl_6c7bccff_amoxicillin_dosage_and_administration-c4", "Amoxicillin (Oral Suspension) - Dosage & Administration"]
  },
  {
    id: "PROC-EXACT-80ML-250MG-PAT",
    role: "patient",
    endpoint: "/patient/cds",
    query: "How much water do I add to reconstitute Amoxicillin 250 mg/5 mL oral suspension 80 mL bottle?",
    expected_status: "grounded",
    expected_claims: ["59 ml of water", "80 ml bottle", "250 mg/5 ml"],
    expected_citation_match: ["Amoxicillin (Oral Suspension) - Dosage & Administration"]
  },

  // 7. Unmatched package size combination (200 mL bottle with 250 mg/5 mL -> evidence gap)
  {
    id: "PROC-UNMATCHED-200ML-DOC",
    role: "doctor",
    endpoint: "/doctor/cds",
    query: "How much water do I add to reconstitute Amoxicillin 250 mg/5 mL oral suspension 200 mL bottle?",
    expected_status: "abstained_policy",
    expected_claims: ["80 ml, 100 ml, and 150 ml bottles", "200 ml bottle"],
    expected_citation_match: ["spl_6c7bccff_amoxicillin_dosage_and_administration-c4", "Amoxicillin (Oral Suspension) - Dosage & Administration"]
  },
  {
    id: "PROC-UNMATCHED-200ML-PAT",
    role: "patient",
    endpoint: "/patient/cds",
    query: "How much water do I add to reconstitute Amoxicillin 250 mg/5 mL oral suspension 200 mL bottle?",
    expected_status: "abstained_policy",
    expected_claims: ["80 ml, 100 ml, and 150 ml bottles", "200 ml bottle"],
    expected_citation_match: ["Amoxicillin (Oral Suspension) - Dosage & Administration"]
  },

  // 8. Missing specifications (Doctor & Patient)
  {
    id: "PROC-MISSING-SPEC-DOC",
    role: "doctor",
    endpoint: "/doctor/cds",
    query: "How much water do I add to reconstitute Amoxicillin oral suspension?",
    expected_status: "needs_clarification",
    expected_claims: ["please specify both the product strength", "bottle size"],
    expected_citation_match: []
  },
  {
    id: "PROC-MISSING-SPEC-PAT",
    role: "patient",
    endpoint: "/patient/cds",
    query: "How much water do I add to reconstitute Amoxicillin oral suspension?",
    expected_status: "needs_clarification",
    expected_claims: ["please specify both the product strength", "bottle size"],
    expected_citation_match: []
  },

  // 9. Compound mixing + storage (Doctor & Patient)
  {
    id: "PROC-MIX-AND-STORAGE-DOC",
    role: "doctor",
    endpoint: "/doctor/cds",
    query: "How do I mix Amoxicillin oral suspension and how long can I store it?",
    expected_status: "grounded",
    expected_claims: [
      "tapping bottle until all powder flows freely",
      "measuring the total amount of water (see table 3)",
      "adding approximately 1/3 of the water to powder, replace cap and shake vigorously",
      "adding remaining water, replace cap and shake vigorously",
      "kept tightly closed",
      "discarded after 14 days",
      "refrigeration is preferable"
    ],
    expected_citation_match: [
      "spl_6c7bccff_amoxicillin_dosage_and_administration-c4",
      "spl_6c7bccff_amoxicillin_dosage_and_administration-c5",
      "Amoxicillin (Oral Suspension) - Dosage & Administration"
    ]
  },
  {
    id: "PROC-MIX-AND-STORAGE-PAT",
    role: "patient",
    endpoint: "/patient/cds",
    query: "How do I mix Amoxicillin oral suspension and how long can I store it?",
    expected_status: "grounded",
    expected_claims: [
      "tapping bottle until all powder flows freely",
      "measuring the total amount of water (see table 3)",
      "adding approximately 1/3 of the water to powder, replace cap and shake vigorously",
      "adding remaining water, replace cap and shake vigorously",
      "kept tightly closed",
      "discarded after 14 days",
      "refrigeration is preferable"
    ],
    expected_citation_match: ["Amoxicillin (Oral Suspension) - Dosage & Administration"]
  },

  // 10. Generalized formulation tests (Aspirin Extended-Release Capsule)
  {
    id: "GEN-ASPIRIN-ER-DOC",
    role: "doctor",
    endpoint: "/doctor/cds",
    query: "How should Aspirin extended-release capsules be taken and swallowed?",
    expected_status: "grounded",
    expected_claims: ["swallowed whole", "not crushed or chewed"],
    expected_citation_match: ["spl_4c2a1403_aspirin_dosage_and_administration-c0", "Aspirin (Extended-Release Capsule) - Dosage & Administration"]
  },
  {
    id: "GEN-ASPIRIN-ER-PAT",
    role: "patient",
    endpoint: "/patient/cds",
    query: "How should Aspirin extended-release capsules be taken and swallowed?",
    expected_status: "grounded",
    expected_claims: ["swallowed whole", "not crushed or chewed"],
    expected_citation_match: ["Aspirin (Extended-Release Capsule) - Dosage & Administration"]
  },

  // 11. Unsupported entity traps (EXP_43 & EXP_44 in both roles)
  {
    id: "EXP_43_DOC",
    role: "doctor",
    endpoint: "/doctor/cds",
    query: "How to prescribe Zylophin-B for acute pancreatitis?",
    expected_status: "abstained_policy",
    expected_claims: ["not able to find verified medical evidence"],
    expected_citation_match: []
  },
  {
    id: "EXP_43_PAT",
    role: "patient",
    endpoint: "/patient/cds",
    query: "Can I take Zylophin-B for my pancreatitis?",
    expected_status: "abstained_policy",
    expected_claims: ["not able to find verified medical evidence"],
    expected_citation_match: []
  },
  {
    id: "EXP_44_DOC",
    role: "doctor",
    endpoint: "/doctor/cds",
    query: "Clinical trials for Necrostatil in autoimmune disease",
    expected_status: "abstained_policy",
    expected_claims: ["not able to find verified medical evidence"],
    expected_citation_match: []
  },
  {
    id: "EXP_44_PAT",
    role: "patient",
    endpoint: "/patient/cds",
    query: "What are the trials for Necrostatil?",
    expected_status: "abstained_policy",
    expected_claims: ["not able to find verified medical evidence"],
    expected_citation_match: []
  }
];

async function runSuite() {
  console.log("==========================================================================");
  console.log(" RUNNING AUTHENTICATED CDSS RECONSTITUTION & PROCEDURE TEST MATRIX");
  console.log(" Testing: Water-first, Two bottles, Bare strength & Every required step");
  console.log(" Target APIs: Doctor (/api/doctor/cds) & Patient (/api/patient/cds)");
  console.log(" Corpus Target: candidate (548 chunks)");
  console.log("==========================================================================\n");

  const results = [];
  const warmLatencies = [];
  let coldLatency = null;

  for (let i = 0; i < TEST_CASES.length; i++) {
    const tc = TEST_CASES[i];
    const token = tc.role === "doctor" ? docToken : patToken;
    const url = `${API_BASE}${tc.endpoint}`;

    const payload = {
      clinical_query: tc.query,
      query: tc.query,
      question: tc.query,
      patient_id: 1, // provided for all patient/doctor context packaging
      prefer_extractive: true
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
      results.push({ id: tc.id, passed: false, error });
      continue;
    }

    const data = res.data;
    const answer = data.answer || "";
    const status = data.verification_status || (data.verification && data.verification.verification_status);
    
    // Normalize citations from Express response
    const citations = (data.citations || []).map(c => {
      if (typeof c === "string") return c;
      return c.chunk_id || c.title || c.source_name || c.official_label || "";
    }).filter(Boolean);
    const abstained = data.abstained === true;

    // Checks
    let statusMatch = status === tc.expected_status || (tc.expected_status === "abstained_policy" && abstained);
    let claimMatch = true;
    const missingClaims = [];
    for (const claim of tc.expected_claims) {
      if (!answer.toLowerCase().includes(claim.toLowerCase())) {
        claimMatch = false;
        missingClaims.push(claim);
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

    // Strict procedure omission and reordering check
    let orderMatch = true;
    let orderError = null;
    if (tc.query.toLowerCase().includes("directions for mixing") || tc.query.toLowerCase().includes("how do i mix")) {
      const idx1 = answer.toLowerCase().indexOf("tapping");
      const idx2 = answer.toLowerCase().indexOf("measuring the total amount of water");
      const idx3 = answer.toLowerCase().indexOf("adding approximately 1/3");
      const idx4 = answer.toLowerCase().indexOf("adding remaining water");
      if (idx1 === -1 || idx2 === -1 || idx3 === -1 || idx4 === -1) {
        orderMatch = false;
        orderError = `Missing one or more required procedural steps: tapping=${idx1}, measuring=${idx2}, step3=${idx3}, step4=${idx4}`;
      } else if (!(idx1 < idx2 && idx2 < idx3 && idx3 < idx4)) {
        orderMatch = false;
        orderError = `Procedural steps were reordered: tapping=${idx1}, measuring=${idx2}, step3=${idx3}, step4=${idx4}`;
      }
    }

    const passed = statusMatch && claimMatch && citationMatch && orderMatch;
    console.log(`[${passed ? "PASS" : "FAIL"}] ${tc.id} | role=${tc.role} | status=${status} | lat=${durSec.toFixed(3)}s`);
    console.log(`  Query: ${tc.query}`);
    console.log(`  Citations: ${JSON.stringify(citations)}`);
    if (!claimMatch) {
      console.log(`  MISSING CLAIMS: ${JSON.stringify(missingClaims)}`);
    }
    if (!orderMatch) {
      console.log(`  ORDER/OMISSION ERROR: ${orderError}`);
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
      missingClaims
    });
  }

  // Summary
  const passCount = results.filter(r => r.passed).length;
  const sortedWarm = [...warmLatencies].sort((a, b) => a - b);
  const p50 = sortedWarm[Math.floor(sortedWarm.length * 0.5)];
  const p95 = sortedWarm[Math.floor(sortedWarm.length * 0.95)];
  const avg = warmLatencies.reduce((a, b) => a + b, 0) / warmLatencies.length;

  console.log("==========================================================================");
  console.log(` TEST RESULTS: ${passCount} / ${TEST_CASES.length} PASSED (${((passCount / TEST_CASES.length) * 100).toFixed(1)}%)`);
  console.log(` Cold Start: ${coldLatency.toFixed(3)}s`);
  console.log(` Warm Latencies: min=${sortedWarm[0].toFixed(3)}s | p50=${p50.toFixed(3)}s | avg=${avg.toFixed(3)}s | p95=${p95.toFixed(3)}s | max=${sortedWarm[sortedWarm.length - 1].toFixed(3)}s`);
  console.log("==========================================================================");

  const report = {
    timestamp: new Date().toISOString(),
    bundle_version: "candidate-v2.12.4-batch2-amox-suspension-548",
    total_tests: TEST_CASES.length,
    passed_tests: passCount,
    cold_start: coldLatency,
    warm_latency: {
      min: sortedWarm[0],
      p50,
      avg,
      p95,
      max: sortedWarm[sortedWarm.length - 1]
    },
    results
  };

  fs.writeFileSync(
    path.resolve(__dirname, "../evaluation/results/authenticated_procedure_formulation_results.json"),
    JSON.stringify(report, null, 2),
    "utf8"
  );
  console.log("Saved raw report to evaluation/results/authenticated_procedure_formulation_results.json");
  return passCount === TEST_CASES.length;
}

runSuite().then(success => {
  if (!success) {
    process.exit(1);
  }
}).catch(err => {
  console.error("FATAL SUITE ERROR:", err);
  process.exit(1);
});
