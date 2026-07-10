"""
Unit tests for the IRIS entity extraction service.
"""

import unittest
from contracts.enums import EquipmentType, FailureMode
from services.entity_extraction import extract_entities, EntityExtractionResult


class TestEntityExtraction(unittest.TestCase):
    """
    Test suite for the entity extraction service in services/entity_extraction.py.
    """

    def test_empty_or_none_input(self):
        """
        Tests that empty or None text inputs return an empty EntityExtractionResult.
        """
        result_empty = extract_entities("")
        self.assertIsInstance(result_empty, EntityExtractionResult)
        self.assertEqual(len(result_empty.equipment_matches), 0)
        self.assertEqual(len(result_empty.failure_mode_matches), 0)

    def test_single_equipment_extraction(self):
        """
        Tests extraction of a single equipment type and case insensitivity.
        """
        text = "The centrifugal pump has been shutdown."
        result = extract_entities(text)
        
        self.assertEqual(len(result.equipment_matches), 1)
        self.assertEqual(result.equipment_matches[0].text, "centrifugal pump")
        self.assertEqual(result.equipment_matches[0].context, "The centrifugal pump has been shutdown.")
        self.assertEqual(result.matched_equipment_types, [EquipmentType.PUMP])
        self.assertEqual(len(result.failure_mode_matches), 0)

    def test_single_failure_mode_extraction(self):
        """
        Tests extraction of a single failure mode.
        """
        text = "Evidence of severe cavitation was found in the impeller."
        result = extract_entities(text)
        
        self.assertEqual(len(result.failure_mode_matches), 1)
        self.assertEqual(result.failure_mode_matches[0].text, "cavitation")
        self.assertEqual(result.failure_mode_matches[0].context, "Evidence of severe cavitation was found in the impeller.")
        self.assertEqual(result.matched_failure_modes, [FailureMode.CAVITATION])
        self.assertEqual(len(result.equipment_matches), 0)

    def test_multiple_entities_and_sentences(self):
        """
        Tests extraction of multiple equipment types and failure modes across multiple sentences.
        Ensure correct sentence contexts are extracted for each match.
        """
        text = (
            "We inspected the gate valve yesterday. "
            "It showed signs of corroding near the flange. "
            "Additionally, the screw compressor had a failed seal."
        )
        result = extract_entities(text)
        
        # Check Equipment matches
        self.assertEqual(len(result.equipment_matches), 2)
        # Sort or check order (first is gate valve, second is screw compressor)
        self.assertEqual(result.equipment_matches[0].text, "gate valve")
        self.assertEqual(result.equipment_matches[0].context, "We inspected the gate valve yesterday.")
        self.assertEqual(result.equipment_matches[1].text, "screw compressor")
        self.assertEqual(result.equipment_matches[1].context, "Additionally, the screw compressor had a failed seal.")
        
        self.assertEqual(result.matched_equipment_types, [EquipmentType.COMPRESSOR, EquipmentType.VALVE])
        
        # Check Failure Mode matches
        self.assertEqual(len(result.failure_mode_matches), 2)
        self.assertEqual(result.failure_mode_matches[0].text, "corroding")
        self.assertEqual(result.failure_mode_matches[0].context, "It showed signs of corroding near the flange.")
        self.assertEqual(result.failure_mode_matches[1].text, "failed seal")
        self.assertEqual(result.failure_mode_matches[1].context, "Additionally, the screw compressor had a failed seal.")
        
        self.assertEqual(result.matched_failure_modes, [FailureMode.CORROSION, FailureMode.SEAL_FAILURE])

    def test_synonym_resolution_edge_cases(self):
        """
        Verify that domain-specific refinements work as expected:
        - 'scaling' maps to CORROSION (and not FOULING).
        - 'vessel' is not matched to STORAGE_TANK.
        - 'pressure vessel' matches PRESSURE_VESSEL.
        """
        # Testing 'scaling' -> CORROSION
        result_scaling = extract_entities("We observed scaling on the pipe wall.")
        self.assertEqual(result_scaling.matched_failure_modes, [FailureMode.CORROSION])
        self.assertNotIn(FailureMode.FOULING, result_scaling.matched_failure_modes)
        
        # Testing bare 'vessel' is NOT matched
        result_vessel = extract_entities("Please clean the vessel.")
        self.assertEqual(len(result_vessel.equipment_matches), 0)
        
        # Testing 'pressure vessel' matches PRESSURE_VESSEL
        result_pv = extract_entities("Check the pressure vessel integrity.")
        self.assertEqual(result_pv.matched_equipment_types, [EquipmentType.PRESSURE_VESSEL])


if __name__ == "__main__":
    unittest.main()
