"""
Unit tests for the IRIS Claude API Integration Service.
"""

import json
import unittest
from unittest.mock import MagicMock, patch
from datetime import datetime, timezone

from contracts.enums import AgentType, EquipmentType, FailureMode, CaseStatus, ConfidenceBand
from contracts.issue import Issue
from services.output_validator import ValidationErrorDetail, ValidationResult
from services.claude_service import call_agent


class TestClaudeService(unittest.TestCase):
    """
    Test cases for services/claude_service.py.
    """

    def setUp(self):
        """
        Set up shared test issue fixture.
        """
        self.issue = Issue(
            id="issue-123",
            title="Pump Overheating",
            description="Bearing temperature has exceeded safety threshold.",
            equipment_type=EquipmentType.PUMP,
            failure_mode=FailureMode.OVERHEATING,
            location_context="Zone 2",
            reported_at=datetime.now(timezone.utc),
            status=CaseStatus.OPEN
        )
        self.context = {"related_rules": ["OSHA 1910.119"]}

    @patch("services.claude_service.client")
    def test_call_agent_success(self, mock_client):
        """
        Tests that call_agent parses, enriches, and successfully returns a valid AgentResponse.
        """
        # Mocking OpenAI response
        mock_response = MagicMock()
        mock_response.choices = [
            MagicMock(message=MagicMock(content='{"response_text": "Check bearing temperature immediately.", "confidence_score": 0.9}'))
        ]
        mock_client.chat.completions.create.return_value = mock_response

        # Execute
        result = call_agent(AgentType.SAFETY, self.issue, self.context)

        # Verify Result
        self.assertTrue(result.success)
        self.assertEqual(result.attempts, 1)
        self.assertIsNotNone(result.data)
        self.assertEqual(result.data.response_text, "Check bearing temperature immediately.")
        self.assertEqual(result.data.confidence_score, 0.9)
        self.assertEqual(result.data.confidence_band, ConfidenceBand.STRONG_MATCH)
        self.assertEqual(result.data.agent_type, AgentType.SAFETY)
        self.assertEqual(result.data.issue_id, "issue-123")
        self.assertFalse(result.data.human_reviewed)

        # Check prompt matching
        mock_client.chat.completions.create.assert_called_once()
        args, kwargs = mock_client.chat.completions.create.call_args
        messages = kwargs["messages"]
        self.assertEqual(messages[0]["role"], "system")
        self.assertIn("IRIS Safety Agent", messages[0]["content"])

    @patch("services.claude_service.client")
    def test_call_agent_retry_non_numeric_score(self, mock_client):
        """
        Tests that a non-numeric confidence score raises a ValueError inside the generation callback,
        triggers a retry, and succeeds on the second attempt.
        """
        # Mocking first call with invalid (non-numeric) score, second call with valid score
        mock_response_1 = MagicMock()
        mock_response_1.choices = [
            MagicMock(message=MagicMock(content='{"response_text": "Speculative hazard.", "confidence_score": "high"}'))
        ]
        mock_response_2 = MagicMock()
        mock_response_2.choices = [
            MagicMock(message=MagicMock(content='{"response_text": "Confirmed hazard.", "confidence_score": 0.8}'))
        ]
        mock_client.chat.completions.create.side_effect = [mock_response_1, mock_response_2]

        # Execute
        result = call_agent(AgentType.SAFETY, self.issue, self.context)

        # Verify
        self.assertTrue(result.success)
        self.assertEqual(result.attempts, 2)
        self.assertEqual(result.data.confidence_score, 0.8)
        self.assertEqual(result.data.confidence_band, ConfidenceBand.CANDIDATE)
        self.assertEqual(mock_client.chat.completions.create.call_count, 2)

        # Confirm the error feedback prompt was passed in the second call
        args, kwargs = mock_client.chat.completions.create.call_args
        user_msg = kwargs["messages"][1]["content"]
        self.assertIn("Previous validation errors occurred", user_msg)
        self.assertIn("is not a numeric value", user_msg)

    @patch("services.claude_service.client")
    def test_call_agent_retry_out_of_bounds_score(self, mock_client):
        """
        Tests that an out-of-bounds confidence score (e.g. 1.5) triggers a retry and succeeds on the second attempt.
        """
        mock_response_1 = MagicMock()
        mock_response_1.choices = [
            MagicMock(message=MagicMock(content='{"response_text": "Issue is minor.", "confidence_score": 1.5}'))
        ]
        mock_response_2 = MagicMock()
        mock_response_2.choices = [
            MagicMock(message=MagicMock(content='{"response_text": "Issue is minor.", "confidence_score": 0.5}'))
        ]
        mock_client.chat.completions.create.side_effect = [mock_response_1, mock_response_2]

        # Execute
        result = call_agent(AgentType.MAINTENANCE, self.issue, self.context)

        # Verify
        self.assertTrue(result.success)
        self.assertEqual(result.attempts, 2)
        self.assertEqual(result.data.confidence_score, 0.5)
        self.assertEqual(result.data.confidence_band, ConfidenceBand.NO_MATCH)
        self.assertEqual(mock_client.chat.completions.create.call_count, 2)

        # Confirm error feedback
        args, kwargs = mock_client.chat.completions.create.call_args
        user_msg = kwargs["messages"][1]["content"]
        self.assertIn("Previous validation errors occurred", user_msg)
        self.assertIn("Confidence score must be between 0.0 and 1.0", user_msg)


if __name__ == "__main__":
    unittest.main()
