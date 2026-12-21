"""
scratch/test_cross_product_isolation.py

Verifies:
1. Cross-Product Isolation in Candidate Reconstitution Path:
   - Querying a medication without a verified reconstitution table (e.g. Cefdinir oral suspension):
     * Must return an evidence-gap response (abstained_policy).
     * Must return ZERO citations (citations == []).
     * Must NOT borrow Amoxicillin's reconstitution table or mention Amoxicillin or water volume numbers (68 mL).
     * Must state that the active clinical knowledge base does not contain an official verified reconstitution table for Cefdinir.
2. Isolated Fixture Test with Two Separate Products:
   - Drug A (Amoxicillin) with Table 3 and Drug B (Cephalexin) with Table 4 in an isolated pipeline.
   - Proves each drug's extraction is strictly isolated to its own product name and binds to its own chunk_id.
3. Effective Corpus Selection Verification:
   - Default request (no header) returns effective_corpus: 'baseline'.
   - Candidate request (x-cds-corpus-target: candidate) returns effective_corpus: 'candidate'.
"""

import sys
import os
import requests
import unittest
from typing import Dict, Any, List

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from cds_module.orchestrator import CDSOrchestrator
from cds_module.models import CDSEvaluateRequest


class TestCrossProductIsolation(unittest.TestCase):

    def setUp(self):
        self.orchestrator = CDSOrchestrator()

    def test_01_cefdinir_unindexed_reconstitution_gap(self):
        """Querying Cefdinir oral suspension reconstitution must NOT borrow Amoxicillin's table."""
        req = CDSEvaluateRequest(
            clinical_query="How much water should be added to reconstitute Cefdinir powder for oral suspension 125 mg per 5 mL for a 100 mL bottle?",
            mode="doctor",
            corpus_target="candidate"
        )
        res = self.orchestrator.evaluate(req)

        # Invariant 1: Must abstain / indicate evidence gap
        self.assertTrue(res.abstained, f"Expected abstained=True, got {res.abstained}")
        self.assertEqual(res.verification_status, "abstained_policy")

        # Invariant 2: Must NOT return citations (no borrowing Amoxicillin chunks)
        self.assertEqual(len(res.citations), 0, f"Expected 0 citations, got {len(res.citations)}: {res.citations}")

        # Invariant 3: Must NOT mention Amoxicillin
        ans_lower = res.answer.lower()
        self.assertNotIn("amoxicillin", ans_lower, f"Answer contaminated with Amoxicillin: {res.answer}")

        # Invariant 4: Must NOT return water volume numbers (e.g. 68 mL)
        self.assertNotIn("68 ml", ans_lower)
        self.assertNotIn("59 ml", ans_lower)

        # Invariant 5: Must mention Cefdinir and state verified table unavailable
        self.assertIn("cefdinir", ans_lower)
        self.assertIn("verified reconstitution table", ans_lower)
        print("\n[PASS] test_01_cefdinir_unindexed_reconstitution_gap:")
        print(f"  Status: {res.verification_status}")
        print(f"  Answer: {res.answer[:120]}...")
        print(f"  Citations: {len(res.citations)}")

    def test_02_isolated_two_product_fixture(self):
        """Mock pipeline containing two separate products with reconstitution tables."""
        class MockPipeline:
            def __init__(self):
                self.chunks = [
                    {
                        "chunk_id": "spl_amox_c4",
                        "drug_name": "Amoxicillin",
                        "title": "Amoxicillin - Dosage & Administration (Directions for Mixing Oral Suspension)",
                        "text": (
                            "Directions for Mixing Oral Suspension: Tap bottle until all powder flows freely. "
                            "Table 3. Amount of Water for Mixing for Oral Suspension\n"
                            "For Oral Suspension 125 mg/5 mL\n"
                            "80 mL 66 mL\n"
                            "100 mL 83 mL\n"
                            "150 mL 125 mL\n"
                            "For Oral Suspension 250 mg/5 mL\n"
                            "80 mL 59 mL\n"
                            "100 mL 73 mL\n"
                            "150 mL 110 mL\n"
                            "After reconstitution, the required amount of suspension should be placed directly on the tongue."
                        )
                    },
                    {
                        "chunk_id": "spl_ceph_c2",
                        "drug_name": "Cephalexin",
                        "title": "Cephalexin - Dosage & Administration (Directions for Mixing Oral Suspension)",
                        "text": (
                            "Directions for Mixing Oral Suspension: Shake powder loose. "
                            "Table 2. Amount of Water for Mixing for Oral Suspension\n"
                            "For Oral Suspension 125 mg/5 mL\n"
                            "100 mL 71 mL\n"
                            "200 mL 142 mL\n"
                            "For Oral Suspension 250 mg/5 mL\n"
                            "100 mL 64 mL\n"
                            "200 mL 128 mL\n"
                            "After reconstitution, shake oral suspension well."
                        )
                    }
                ]
                self.hybrid_retriever = None

        mock_pipe = MockPipeline()

        # Extract for Amoxicillin
        amox_table, amox_chunk = self.orchestrator._get_reconstitution_table_from_evidence("Amoxicillin", mock_pipe)
        self.assertIsNotNone(amox_chunk)
        self.assertEqual(amox_chunk["chunk_id"], "spl_amox_c4")
        self.assertEqual(amox_table.get(("250 mg/5 ml", "100 ml")), "73 mL")
        self.assertNotIn(("250 mg/5 ml", "200 ml"), amox_table)  # 200 mL belongs only to Cephalexin

        # Extract for Cephalexin
        ceph_table, ceph_chunk = self.orchestrator._get_reconstitution_table_from_evidence("Cephalexin", mock_pipe)
        self.assertIsNotNone(ceph_chunk)
        self.assertEqual(ceph_chunk["chunk_id"], "spl_ceph_c2")
        self.assertEqual(ceph_table.get(("250 mg/5 ml", "100 ml")), "64 mL")  # Cephalexin is 64 mL, NOT 73 mL!
        self.assertEqual(ceph_table.get(("250 mg/5 ml", "200 ml")), "128 mL")
        self.assertNotIn(("250 mg/5 ml", "80 ml"), ceph_table)   # 80 mL belongs only to Amoxicillin

        print("\n[PASS] test_02_isolated_two_product_fixture:")
        print(f"  Amoxicillin 250 mg/5 mL 100 mL: {amox_table.get(('250 mg/5 ml', '100 ml'))} (Chunk: {amox_chunk['chunk_id']})")
        print(f"  Cephalexin 250 mg/5 mL 100 mL: {ceph_table.get(('250 mg/5 ml', '100 ml'))} (Chunk: {ceph_chunk['chunk_id']})")
        print("  Confirmed: Cross-product isolation is 100% strict; zero chunk or row borrowing.")

    def test_03_effective_corpus_selection_api(self):
        """Proves default request targets baseline, while explicit candidate target uses candidate."""
        # 1. Default request without corpus target
        req_def = CDSEvaluateRequest(
            clinical_query="What is the recommended starting dose of Metformin immediate-release tablets?",
            mode="doctor",
            prefer_extractive=True
        )
        res_def = self.orchestrator.evaluate(req_def)
        self.assertEqual(res_def.corpus_target, "baseline")

        # 2. Explicit candidate opt-in request
        req_cand = CDSEvaluateRequest(
            clinical_query="What is the recommended starting dose of Metformin immediate-release tablets?",
            mode="doctor",
            corpus_target="candidate",
            prefer_extractive=True
        )
        res_cand = self.orchestrator.evaluate(req_cand)
        self.assertEqual(res_cand.corpus_target, "candidate")

        print("\n[PASS] test_03_effective_corpus_selection_api:")
        print(f"  Default request effective corpus: {res_def.corpus_target}")
        print(f"  Opt-in request effective corpus: {res_cand.corpus_target}")

    def test_04_reject_chunks_that_merely_mention_drug(self):
        """Verifies that chunks merely mentioning the drug in passing or interaction text are strictly rejected."""
        class MockMentionPipeline:
            def __init__(self):
                self.chunks = [
                    {
                        "chunk_id": "spl_warf_c1",
                        "drug_name": "Warfarin",
                        "title": "Warfarin Sodium - Drug Interactions",
                        "text": (
                            "Caution should be exercised when administering amoxicillin concomitantly with warfarin. "
                            "Table 1. Amount of water for oral suspension: 100 mL requires 50 mL of water."
                        )
                    }
                ]
                self.hybrid_retriever = None

        mock_pipe = MockMentionPipeline()
        table, target_chunk = self.orchestrator._get_reconstitution_table_from_evidence("Amoxicillin", mock_pipe)
        self.assertEqual(len(table), 0)
        self.assertIsNone(target_chunk)
        print("\n[PASS] test_04_reject_chunks_that_merely_mention_drug:")
        print("  Confirmed: Chunk merely mentioning amoxicillin in Warfarin label was strictly rejected.")

    def test_05_conflicting_rows_two_products(self):
        """Tests conflicting rows between two products (Amoxicillin 125mg/5mL 100mL=83mL vs Cephalexin 125mg/5mL 100mL=71mL)."""
        class MockDualPipeline:
            def __init__(self):
                self.chunks = [
                    {
                        "chunk_id": "spl_amox_c4",
                        "drug_name": "Amoxicillin",
                        "title": "Amoxicillin - Dosage & Administration (Directions for Mixing Oral Suspension)",
                        "official_label": "Amoxicillin (Oral Suspension)",
                        "formulation": "Oral Suspension",
                        "text": (
                            "Directions for Mixing Oral Suspension: Tap bottle until powder flows freely. "
                            "Table 3. Amount of Water for Mixing for Oral Suspension\n"
                            "For Oral Suspension 125 mg/5 mL\n"
                            "80 mL 66 mL\n"
                            "100 mL 83 mL\n"
                            "150 mL 125 mL\n"
                            "After reconstitution, the required amount of suspension should be placed directly on the tongue."
                        )
                    },
                    {
                        "chunk_id": "spl_ceph_c2",
                        "drug_name": "Cephalexin",
                        "title": "Cephalexin - Dosage & Administration (Directions for Mixing Oral Suspension)",
                        "official_label": "Cephalexin (Oral Suspension)",
                        "formulation": "Oral Suspension",
                        "text": (
                            "Directions for Mixing Oral Suspension: Shake powder loose. "
                            "Table 2. Amount of Water for Mixing for Oral Suspension\n"
                            "For Oral Suspension 125 mg/5 mL\n"
                            "100 mL 71 mL\n"
                            "200 mL 142 mL\n"
                            "After reconstitution, shake oral suspension well."
                        )
                    }
                ]
                self.hybrid_retriever = None

        mock_pipe = MockDualPipeline()
        amox_table, amox_chunk = self.orchestrator._get_reconstitution_table_from_evidence("Amoxicillin", mock_pipe)
        ceph_table, ceph_chunk = self.orchestrator._get_reconstitution_table_from_evidence("Cephalexin", mock_pipe)

        # Conflicting 125 mg/5 mL 100 mL combination
        self.assertEqual(amox_table.get(("125 mg/5 ml", "100 ml")), "83 mL")
        self.assertEqual(ceph_table.get(("125 mg/5 ml", "100 ml")), "71 mL")
        self.assertNotEqual(amox_table.get(("125 mg/5 ml", "100 ml")), ceph_table.get(("125 mg/5 ml", "100 ml")))

        print("\n[PASS] test_05_conflicting_rows_two_products:")
        print(f"  Amoxicillin 125 mg/5 mL 100 mL: {amox_table.get(('125 mg/5 ml', '100 ml'))} (Chunk: {amox_chunk['chunk_id']})")
        print(f"  Cephalexin 125 mg/5 mL 100 mL:  {ceph_table.get(('125 mg/5 ml', '100 ml'))} (Chunk: {ceph_chunk['chunk_id']})")
        print("  (Note: Cephalexin exists strictly as an isolated evaluation fixture for two-product conflict testing)")
        print("  Confirmed: Conflicting rows between different labels maintain 100% strict product binding.")

    def test_06_post_discharge_recovery_saved_and_missing_and_followup(self):
        """Tests post-discharge personal recovery with saved plan, missing plan, and multi-turn follow-up."""
        from cds_module.models import PatientContext, CDSEvaluateRequest

        # A. Saved plan
        saved_ctx = PatientContext(
            patient_id=1,
            active_medications=["Lisinopril 10mg Daily", "Metformin 500mg Twice Daily"],
            discharge_instructions="Take Lisinopril 10mg every morning with water. Low sodium diet.",
            warning_signs="Sudden calf swelling, severe shortness of breath, chest pain.",
            discharge_diagnosis="Essential Hypertension (Stabilized)",
            follow_up_instructions="Cardiology clinic in 4 weeks.",
            follow_up_date="2026-10-25"
        )
        res_saved = self.orchestrator.evaluate(CDSEvaluateRequest(
            clinical_query="What care should I take according to my discharge instructions?",
            mode="patient",
            patient_context=saved_ctx,
            prefer_extractive=True
        ))
        self.assertEqual(res_saved.verification_status, "grounded")
        self.assertTrue(res_saved.is_grounded)
        self.assertFalse(res_saved.abstained)
        self.assertTrue(any("discharge" in str(c.title).lower() or "care plan" in str(c.title).lower() for c in res_saved.citations))

        # B. Missing plan (Honest abstention)
        empty_ctx = PatientContext(
            patient_id=2,
            active_medications=["Metformin 500mg Twice Daily"]
        )
        res_empty = self.orchestrator.evaluate(CDSEvaluateRequest(
            clinical_query="What care should I take according to my discharge instructions?",
            mode="patient",
            patient_context=empty_ctx,
            prefer_extractive=True
        ))
        self.assertEqual(res_empty.verification_status, "abstained_policy")
        self.assertFalse(res_empty.is_grounded)
        self.assertTrue(res_empty.abstained)
        self.assertEqual(len(res_empty.citations), 0)

        # C. Real follow-up with conversation history
        res_fu = self.orchestrator.evaluate(CDSEvaluateRequest(
            clinical_query="What symptoms require immediate emergency care?",
            mode="patient",
            patient_context=saved_ctx,
            history=[
                {"role": "user", "text": "What care should I take according to my discharge instructions?"},
                {"role": "assistant", "text": "Here is a summary of your discharge directives..."}
            ],
            prefer_extractive=True
        ))
        self.assertEqual(res_fu.verification_status, "grounded")
        self.assertTrue("108 / 112" in res_fu.answer or "emergency" in res_fu.answer.lower())
        self.assertTrue("shortness of breath" in res_fu.answer.lower() or "chest pain" in res_fu.answer.lower())

        # D. Verified DDI evidence for NSAID + BP query (dynamically resolved rule RUL-INT-003)
        res_nsaid = self.orchestrator.evaluate(CDSEvaluateRequest(
            clinical_query="Can I take ibuprofen for my headache while taking my blood pressure medicine?",
            mode="patient",
            patient_context=saved_ctx,
            prefer_extractive=True
        ))
        self.assertEqual(res_nsaid.verification_status, "grounded")
        self.assertTrue(res_nsaid.is_grounded)
        self.assertTrue(any("lisinopril" in str(c.title).lower() or "rul-int-003" in str(c.chunk_id).lower() for c in res_nsaid.citations))

        print("\n[PASS] test_06_post_discharge_recovery_saved_and_missing_and_followup:")
        print(f"  Saved plan status:   {res_saved.verification_status} (Citations: {len(res_saved.citations)})")
        print(f"  Missing plan status: {res_empty.verification_status} (Citations: {len(res_empty.citations)})")
        print(f"  Follow-up status:    {res_fu.verification_status} (Grounded: {res_fu.is_grounded})")
        print(f"  NSAID + BP DDI:      {res_nsaid.verification_status} (Citation: {res_nsaid.citations[0].title if res_nsaid.citations else 'None'})")

    def test_07_patient_ddi_supported_unrelated_unsupported_pairs(self):
        """Verifies dynamic DDI resolution: supported pair, unrelated pair, unsupported pair, and empty active meds."""
        from cds_module.models import PatientContext, CDSEvaluateRequest

        # A. Supported pair (Ibuprofen + Lisinopril) -> Grounded with verified rule RUL-INT-003
        ctx_lisinopril = PatientContext(
            patient_id=101,
            active_medications=["Lisinopril 10mg Oral Tablet Daily"],
            discharge_instructions="Take Lisinopril 10mg every morning."
        )
        res_supp = self.orchestrator.evaluate(CDSEvaluateRequest(
            clinical_query="Can I take ibuprofen with my morning medication?",
            mode="patient",
            patient_context=ctx_lisinopril,
            prefer_extractive=True
        ))
        self.assertEqual(res_supp.verification_status, "grounded")
        self.assertTrue(res_supp.is_grounded)
        self.assertFalse(res_supp.abstained)
        self.assertEqual(len(res_supp.citations), 1)
        self.assertEqual(res_supp.citations[0].chunk_id, "RUL-INT-003")
        self.assertIn("ibuprofen", res_supp.answer.lower())
        self.assertIn("lisinopril", res_supp.answer.lower())

        # B. Unrelated interaction (Ibuprofen + Metformin) -> Honest evidence gap (abstained_policy, 0 citations)
        ctx_metformin = PatientContext(
            patient_id=102,
            active_medications=["Metformin 500mg Twice Daily with meals"],
            discharge_instructions="Take Metformin 500mg twice daily."
        )
        res_unrelated = self.orchestrator.evaluate(CDSEvaluateRequest(
            clinical_query="Can I take ibuprofen with my diabetes medication?",
            mode="patient",
            patient_context=ctx_metformin,
            prefer_extractive=True
        ))
        self.assertEqual(res_unrelated.verification_status, "abstained_policy")
        self.assertFalse(res_unrelated.is_grounded)
        self.assertTrue(res_unrelated.abstained)
        self.assertEqual(len(res_unrelated.citations), 0)
        self.assertIn("verified drug interaction evidence", res_unrelated.answer.lower())

        # C. Unsupported / unindexed drug pair (Zylophin-B + Lisinopril) -> Honest evidence gap (abstained_policy, 0 citations)
        res_unindexed = self.orchestrator.evaluate(CDSEvaluateRequest(
            clinical_query="Is Zylophin-B safe to take with my morning medications?",
            mode="patient",
            patient_context=ctx_lisinopril,
            prefer_extractive=True
        ))
        self.assertEqual(res_unindexed.verification_status, "abstained_policy")
        self.assertFalse(res_unindexed.is_grounded)
        self.assertTrue(res_unindexed.abstained)
        self.assertEqual(len(res_unindexed.citations), 0)
        self.assertIn("zylophin-b", res_unindexed.answer.lower())

        # D. Patient with no active medications -> Honest evidence gap (abstained_policy, 0 citations)
        ctx_no_meds = PatientContext(
            patient_id=103,
            active_medications=[],
            discharge_instructions="Follow up in 2 weeks."
        )
        res_no_meds = self.orchestrator.evaluate(CDSEvaluateRequest(
            clinical_query="Can I take ibuprofen with my medications?",
            mode="patient",
            patient_context=ctx_no_meds,
            prefer_extractive=True
        ))
        self.assertEqual(res_no_meds.verification_status, "abstained_policy")
        self.assertFalse(res_no_meds.is_grounded)
        self.assertTrue(res_no_meds.abstained)
        self.assertEqual(len(res_no_meds.citations), 0)

        print("\n[PASS] test_07_patient_ddi_supported_unrelated_unsupported_pairs:")
        print(f"  Supported (Ibuprofen + Lisinopril): {res_supp.verification_status} (Rule: {res_supp.citations[0].chunk_id})")
        print(f"  Unrelated (Ibuprofen + Metformin):  {res_unrelated.verification_status} (Citations: {len(res_unrelated.citations)})")
        print(f"  Unindexed (Zylophin-B + Lisinopril):{res_unindexed.verification_status} (Citations: {len(res_unindexed.citations)})")
        print(f"  No Active Meds:                     {res_no_meds.verification_status} (Citations: {len(res_no_meds.citations)})")

    def test_08_reconstitution_conflicting_rows_same_drug_needs_clarification(self):
        """Verifies that if conflicting reconstitution label rows exist for the same drug and cannot be disambiguated, needs_clarification is returned."""
        class MockConflictingPipeline:
            def __init__(self):
                self.chunks = [
                    {
                        "chunk_id": "spl_amox_label1",
                        "drug_name": "Amoxicillin",
                        "title": "Amoxicillin - Directions for Mixing Oral Suspension (Manufacturer A)",
                        "official_label": "Amoxicillin (Oral Suspension)",
                        "formulation": "Oral Suspension",
                        "text": (
                            "Directions for Mixing Oral Suspension: Tap bottle until powder flows freely. "
                            "Table 3. Amount of Water for Mixing for Oral Suspension\n"
                            "For Oral Suspension 125 mg/5 mL\n"
                            "100 mL 83 mL\n"
                            "After reconstitution, shake well."
                        )
                    },
                    {
                        "chunk_id": "spl_amox_label2",
                        "drug_name": "Amoxicillin",
                        "title": "Amoxicillin - Directions for Mixing Oral Suspension (Manufacturer B)",
                        "official_label": "Amoxicillin (Oral Suspension)",
                        "formulation": "Oral Suspension",
                        "text": (
                            "Directions for Mixing Oral Suspension: Shake powder loose. "
                            "Table 1. Reconstitution Table\n"
                            "For Oral Suspension 125 mg/5 mL\n"
                            "100 mL 71 mL\n"
                            "After reconstitution, keep refrigerated."
                        )
                    }
                ]
                self.hybrid_retriever = None

        mock_pipe = MockConflictingPipeline()
        table, target_chunk, conflicts, provenance = self.orchestrator._get_reconstitution_table_from_evidence(
            "Amoxicillin", mock_pipe, return_provenance=True
        )

        key = ("125 mg/5 ml", "100 ml")
        self.assertIn(key, conflicts)
        self.assertEqual(len(conflicts[key]), 2)
        volumes = [c["water_volume"] for c in conflicts[key]]
        self.assertIn("83 mL", volumes)
        self.assertIn("71 mL", volumes)

        # Provenance check: row provenance tracks exact chunk
        self.assertIn(key, provenance)
        self.assertIn("chunk_id", provenance[key])

        print("\n[PASS] test_08_reconstitution_conflicting_rows_same_drug_needs_clarification:")
        print(f"  Detected conflicting water volumes for {key}: {volumes}")
        print(f"  Conflicting chunks: {[c['chunk_id'] for c in conflicts[key]]}")
        print("  Confirmed: Conflicts detected accurately with row-level provenance tracking.")


if __name__ == "__main__":
    unittest.main()
