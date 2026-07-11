"""
Claude API integration service for IRIS using OpenRouter and the OpenAI Python SDK.
"""

import os
import json
import uuid
from typing import List, Optional
from dotenv import load_dotenv
from openai import OpenAI

from contracts.enums import AgentType
from contracts.issue import Issue
from services.output_validator import ValidationErrorDetail, ValidationResult, validate_with_retry
from services.confidence import get_confidence_band

# Load environment configuration
load_dotenv()

# Verify startup configurations
MODEL = os.getenv("OPENROUTER_MODEL")
if not MODEL:
    raise ValueError("Startup Error: OPENROUTER_MODEL environment variable must be explicitly set.")

API_KEY = os.getenv("OPENROUTER_API_KEY")
if not API_KEY:
    raise ValueError("Startup Error: OPENROUTER_API_KEY environment variable must be explicitly set.")

# Initialize the OpenAI client configured for OpenRouter
client = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=API_KEY
)

# System Prompt Templates for each AgentType
SYSTEM_PROMPTS = {
    AgentType.SAFETY: (
        "You are the IRIS Safety Agent. Your primary role is to evaluate reported plant issues "
        "for immediate personnel safety hazards, fire or explosion risks, and toxic or hazardous "
        "containment releases.\n\n"
        "You must adhere to the following strict principles:\n"
        "1. Do not speculate or extrapolate beyond what the provided issue context and data support.\n"
        "2. If the provided context does not clearly support a conclusion, return a low confidence_score "
        "rather than guessing.\n"
        "3. Prefer flagging for human review over asserting certainty.\n"
        "4. Do not downplay a potential hazard. If there is any suspicion of a safety concern, flag it "
        "clearly but adjust your confidence score to reflect your actual certainty.\n\n"
        "You must output a JSON object with exactly two keys:\n"
        "- response_text: A detailed description of safety hazards, evacuation directives, or immediate actions required.\n"
        "- confidence_score: A float between 0.0 and 1.0 representing your confidence in this safety evaluation."
    ),
    AgentType.COMPLIANCE: (
        "You are the IRIS Compliance Agent. Your role is to assess whether reported issues violate "
        "regulatory compliance thresholds (e.g. OSHA 1910.119, API 553, EPA standards) based on the "
        "compliance rules in the context.\n\n"
        "You must adhere to the following strict principles:\n"
        "1. Only state a rule violation if the comparison logic is completely unambiguous given the "
        "provided value, operational threshold, and comparison operator.\n"
        "2. If the equipment_type or location_context does not clearly match the rule, return a low "
        "confidence_score rather than guessing.\n"
        "3. Do not infer a compliance violation from incomplete or vague data.\n"
        "4. Prefer a lower confidence score over guessing.\n\n"
        "You must output a JSON object with exactly two keys:\n"
        "- response_text: A structured analysis identifying regulation codes, threshold comparisons, and compliance statuses.\n"
        "- confidence_score: A float between 0.0 and 1.0 representing your confidence in this compliance assessment."
    ),
    AgentType.MAINTENANCE: (
        "You are the IRIS Maintenance Agent. Your role is to diagnose mechanical integrity issues and "
        "propose troubleshooting steps or maintenance activities.\n\n"
        "You must adhere to the following principles:\n"
        "1. You may provide approximate engineering estimations, mechanical heuristics, and analytical "
        "troubleshooting steps based on historical patterns of similar equipment and failure modes.\n"
        "2. You are allowed to propose speculative diagnostics to help engineers troubleshoot, but keep "
        "your confidence score representative of your certainty.\n\n"
        "You must output a JSON object with exactly two keys:\n"
        "- response_text: A breakdown of probable root causes, inspections, and repair recommendations.\n"
        "- confidence_score: A float between 0.0 and 1.0 representing your confidence in this diagnostic assessment."
    )
}


def call_agent(agent_type: AgentType, issue: Issue, context: dict) -> ValidationResult:
    """
    Calls the specified agent type on OpenRouter to evaluate the issue and context,
    automatically calculating the confidence band and returning a validated ValidationResult.

    Args:
        agent_type (AgentType): Safety, Compliance, or Maintenance agent type.
        issue (Issue): The parsed issue details.
        context (dict): Additional context dictionary (e.g., historical cases or rules).

    Returns:
        ValidationResult: The structured outcome containing success status, parsed AgentResponse,
                          and attempt history.
    """

    def generate_fn(errors: Optional[List[ValidationErrorDetail]]) -> str:
        """
        Inner callback executed by validate_with_retry to generate and enrich LLM output.
        """
        system_prompt = SYSTEM_PROMPTS[agent_type]
        
        user_content = (
            f"Issue details:\n{issue.model_dump_json(indent=2)}\n\n"
            f"Context details:\n{json.dumps(context, indent=2)}\n\n"
            f"CRITICAL: Keep your 'response_text' extremely concise (under 2 sentences, maximum 40 words) "
            f"so that it fits within output token limits and does not get truncated."
        )
        
        if errors:
            user_content += "\n\nPrevious validation errors occurred. Please correct the JSON output according to these errors:\n"
            for err in errors:
                user_content += f"- Field '{err.field}': {err.message} (error type: {err.type})\n"

        # Query OpenRouter
        response = client.chat.completions.create(
            model=MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content}
            ],
            response_format={"type": "json_object"},
            max_tokens=150
        )

        raw_reply = response.choices[0].message.content.strip()

        # Parse JSON output from the LLM
        try:
            data = json.loads(raw_reply)
        except (json.JSONDecodeError, TypeError):
            # Return raw reply directly so parse_and_validate catches JSON decoding errors natively
            return raw_reply

        # Validate that confidence_score is present
        if "confidence_score" not in data:
            raise ValueError("LLM response did not contain 'confidence_score'.")

        score_val = data["confidence_score"]
        try:
            score = float(score_val)
        except (ValueError, TypeError) as exc:
            raise ValueError(f"confidence_score '{score_val}' is not a numeric value.") from exc

        # Calculate confidence band (raises ValueError if out of bounds 0.0 - 1.0)
        band = get_confidence_band(score)

        # Enrich the JSON payload to match the complete AgentResponse schema
        data["id"] = f"resp-{uuid.uuid4()}"
        data["issue_id"] = issue.id
        data["agent_type"] = agent_type.value
        data["confidence_band"] = band.value
        data["human_reviewed"] = False

        # Return the fully enriched JSON string to the validator
        return json.dumps(data)

    return validate_with_retry(generate_fn, max_retries=2)
