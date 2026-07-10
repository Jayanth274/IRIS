"""
Unit tests for the IRIS structured output validation layer.
"""

import unittest
from datetime import datetime
from typing import List, Optional
from contracts.enums import ConfidenceBand, AgentType
from services.confidence import get_confidence_band
from services.output_validator import parse_and_validate, validate_with_retry, ValidationErrorDetail


class TestConfidenceBanding(unittest.TestCase):
    """
    Test suite for get_confidence_band function in services/confidence.py.
    """

    def test_valid_confidence_bands(self):
        """
        Tests that valid scores map to correct confidence bands.
        """
        # Under 0.6 -> NO_MATCH
        self.assertEqual(get_confidence_band(0.0), ConfidenceBand.NO_MATCH)
        self.assertEqual(get_confidence_band(0.59), ConfidenceBand.NO_MATCH)

        # 0.6 to < 0.85 -> CANDIDATE
        self.assertEqual(get_confidence_band(0.6), ConfidenceBand.CANDIDATE)
        self.assertEqual(get_confidence_band(0.84), ConfidenceBand.CANDIDATE)

        # >= 0.85 -> STRONG_MATCH
        self.assertEqual(get_confidence_band(0.85), ConfidenceBand.STRONG_MATCH)
        self.assertEqual(get_confidence_band(1.0), ConfidenceBand.STRONG_MATCH)

    def test_out_of_bounds_scores(self):
        """
        Tests that scores outside the [0.0, 1.0] range raise a ValueError.
        """
        with self.assertRaises(ValueError):
            get_confidence_band(-0.1)
        with self.assertRaises(ValueError):
            get_confidence_band(1.01)


class TestOutputValidator(unittest.TestCase):
    """
    Test suite for output_validator.py logic.
    """

    def setUp(self):
        self.valid_response_dict = {
            "id": "resp-001",
            "issue_id": "issue-001",
            "agent_type": "SAFETY",
            "response_text": "Evacuate the area immediately.",
            "confidence_score": 0.9,
            "confidence_band": "strong_match",
            "human_reviewed": False
        }

    def test_parse_and_validate_success(self):
        """
        Tests parse_and_validate with a fully valid JSON string.
        """
        import json
        raw_json = json.dumps(self.valid_response_dict)
        success, response, errors = parse_and_validate(raw_json)
        self.assertTrue(success)
        self.assertIsNotNone(response)
        self.assertIsNone(errors)
        self.assertEqual(response.id, "resp-001")
        self.assertEqual(response.confidence_band, ConfidenceBand.STRONG_MATCH)

    def test_parse_and_validate_json_error(self):
        """
        Tests parse_and_validate with a malformed/invalid JSON string.
        """
        malformed_json = '{"id": "resp-001", "issue_id": "issue-001",'
        success, response, errors = parse_and_validate(malformed_json)
        self.assertFalse(success)
        self.assertIsNone(response)
        self.assertIsNotNone(errors)
        self.assertEqual(len(errors), 1)
        self.assertEqual(errors[0].field, "json")
        self.assertEqual(errors[0].type, "json_decode_error")

    def test_parse_and_validate_validation_error(self):
        """
        Tests parse_and_validate with valid JSON that violates schema constraints.
        """
        # Mismatched confidence score (0.9 is strong_match, but we specify candidate)
        invalid_dict = self.valid_response_dict.copy()
        invalid_dict["confidence_band"] = "candidate"
        
        import json
        success, response, errors = parse_and_validate(json.dumps(invalid_dict))
        self.assertFalse(success)
        self.assertIsNone(response)
        self.assertIsNotNone(errors)
        self.assertTrue(len(errors) >= 1)
        self.assertEqual(errors[0].field, "")

    def test_parse_and_validate_human_review_error(self):
        """
        Tests model validation fails if human_reviewed is True but reviewer details are missing.
        """
        invalid_dict = self.valid_response_dict.copy()
        invalid_dict["human_reviewed"] = True  # Missing reviewed_by, etc.

        import json
        success, response, errors = parse_and_validate(json.dumps(invalid_dict))
        self.assertFalse(success)
        self.assertIsNone(response)
        self.assertIsNotNone(errors)
        self.assertTrue(len(errors) >= 1)
        self.assertEqual(errors[0].field, "")
        self.assertIn("human_decision", errors[0].message)


    def test_retry_loop_success_first_attempt(self):
        """
        Tests validate_with_retry succeeding on the first attempt.
        """
        import json
        calls = 0

        def generator(errors: Optional[List[ValidationErrorDetail]]) -> str:
            nonlocal calls
            calls += 1
            return json.dumps(self.valid_response_dict)

        result = validate_with_retry(generator)
        self.assertTrue(result.success)
        self.assertIsNotNone(result.data)
        self.assertIsNone(result.errors)
        self.assertEqual(result.attempts, 1)
        self.assertEqual(calls, 1)

    def test_retry_loop_success_second_attempt(self):
        """
        Tests validate_with_retry failing once and succeeding on retry.
        """
        import json
        calls = 0

        def generator(errors: Optional[List[ValidationErrorDetail]]) -> str:
            nonlocal calls
            calls += 1
            if calls == 1:
                # Return invalid model first
                bad_dict = self.valid_response_dict.copy()
                bad_dict["confidence_score"] = -0.5
                return json.dumps(bad_dict)
            else:
                return json.dumps(self.valid_response_dict)

        result = validate_with_retry(generator)
        self.assertTrue(result.success)
        self.assertEqual(result.attempts, 2)
        self.assertEqual(calls, 2)

    def test_retry_loop_exhausted_failures(self):
        """
        Tests validate_with_retry when all attempts consistently fail validation.
        """
        import json
        calls = 0

        def generator(errors: Optional[List[ValidationErrorDetail]]) -> str:
            nonlocal calls
            calls += 1
            bad_dict = self.valid_response_dict.copy()
            bad_dict["confidence_score"] = -0.5
            return json.dumps(bad_dict)

        result = validate_with_retry(generator, max_retries=2)
        self.assertFalse(result.success)
        self.assertIsNone(result.data)
        self.assertIsNotNone(result.errors)
        self.assertEqual(result.attempts, 3)  # 1 initial + 2 retries
        self.assertEqual(calls, 3)

    def test_retry_loop_exception_handling(self):
        """
        Tests validate_with_retry handles exceptions raised in generator gracefully.
        """
        calls = 0

        def generator(errors: Optional[List[ValidationErrorDetail]]) -> str:
            nonlocal calls
            calls += 1
            raise RuntimeError("API failure")

        result = validate_with_retry(generator, max_retries=2)
        self.assertFalse(result.success)
        self.assertIsNone(result.data)
        self.assertIsNotNone(result.errors)
        self.assertEqual(result.attempts, 3)
        self.assertEqual(result.errors[0].field, "generation")
        self.assertEqual(result.errors[0].type, "callback_error")


if __name__ == "__main__":
    unittest.main()
