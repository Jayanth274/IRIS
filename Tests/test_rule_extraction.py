"""
test_rule_extraction.py
Tests extraction/rule_schema_extractor.py — the 6-field Rule Extraction
Schema (architecture doc Section 4). Mocks the Anthropic API call so
tests are fast, free, and don't depend on network/API keys in CI —
per the workflow's push for independent, non-blocking development.
"""

import pytest
from unittest.mock import patch, MagicMock
import json

from extraction.rule_schema_extractor import (
    looks_like_a_rule,
    split_into_sentences,
    extract_rule_facts_from_sentence,
    extract_rule_facts_from_document,
)


def test_looks_like_a_rule_detects_trigger_words():
    assert looks_like_a_rule("Gas detectors shall be calibrated at intervals not exceeding 30 days.") is True
    assert looks_like_a_rule("This document describes general safety principles.") is False


def test_split_into_sentences_handles_multiple_rules():
    text = "Gas detectors shall be calibrated within 30 days. Valves must be inspected at least yearly."
    sentences = split_into_sentences(text)
    assert len(sentences) == 2


@patch("extraction.rule_schema_extractor.client")
def test_extract_rule_facts_from_sentence_parses_llm_response(mock_client):
    """Mocks the Claude API call — asserts our parsing logic is correct
    given a KNOWN, controlled LLM response, without depending on the
    actual model output (which could vary run to run)."""
    mock_response = MagicMock()
    mock_response.content = [MagicMock(text=json.dumps([{
        "equipment_type": "gas detector",
        "location_context": "hazardous areas",
        "rule_type": "calibration_interval",
        "value": 30,
        "unit": "days",
        "comparison": "max",
    }]))]
    mock_client.messages.create.return_value = mock_response

    sentence = "Gas detectors installed in hazardous areas shall be calibrated at intervals not exceeding 30 days."
    facts = extract_rule_facts_from_sentence(sentence)

    assert len(facts) == 1
    assert facts[0].equipment_type == "gas detector"
    assert facts[0].value == 30
    assert facts[0].comparison == "max"
    assert facts[0].source_sentence == sentence


@patch("extraction.rule_schema_extractor.client")
def test_extract_rule_facts_handles_malformed_llm_json(mock_client):
    """If the LLM returns garbage instead of clean JSON, this must not
    crash the whole document's extraction — just skip that sentence."""
    mock_response = MagicMock()
    mock_response.content = [MagicMock(text="not valid json {{{")]
    mock_client.messages.create.return_value = mock_response

    facts = extract_rule_facts_from_sentence("Some rule sentence shall apply.")
    assert facts == []


@patch("extraction.rule_schema_extractor.client")
def test_extract_rule_facts_skips_non_rule_sentences(mock_client):
    """Sentences without trigger words should never reach the LLM call
    at all — asserts the cost-saving pre-filter actually works."""
    doc_text = "This is a general introduction. It contains no rules at all."
    facts = extract_rule_facts_from_document(doc_text)

    mock_client.messages.create.assert_not_called()
    assert facts == []