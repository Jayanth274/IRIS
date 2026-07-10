"""
Validation service for parsing and validating LLM outputs against Pydantic contracts with auto-retry.
"""

import json
from typing import Callable, List, Optional, Tuple
from pydantic import BaseModel, Field, ValidationError
from contracts.agent import AgentResponse


class ValidationErrorDetail(BaseModel):
    """
    Schema representing details about a single field validation error.
    """
    field: str = Field(..., description="The dot-notated field path where the error occurred.")
    type: str = Field(..., description="The Pydantic or custom error type code.")
    message: str = Field(..., description="A user-friendly description of the validation failure.")


class ValidationResult(BaseModel):
    """
    Schema representing the final result of the validation and retry process.
    """
    success: bool = Field(..., description="True if the output was successfully validated, False otherwise.")
    data: Optional[AgentResponse] = Field(default=None, description="The successfully parsed AgentResponse model.")
    errors: Optional[List[ValidationErrorDetail]] = Field(default=None, description="List of validation errors if validation failed.")
    attempts: int = Field(..., description="The total number of generation/validation attempts made.")


def parse_and_validate(raw_json: str) -> Tuple[bool, Optional[AgentResponse], Optional[List[ValidationErrorDetail]]]:
    """
    Parses a raw JSON string and validates it against the AgentResponse Pydantic contract.

    Args:
        raw_json (str): Raw string output representing a JSON object.

    Returns:
        Tuple[bool, Optional[AgentResponse], Optional[List[ValidationErrorDetail]]]:
            A tuple of (success_status, parsed_model, list_of_error_details).
    """
    try:
        parsed_data = json.loads(raw_json)
    except json.JSONDecodeError as exc:
        error_detail = ValidationErrorDetail(
            field="json",
            type="json_decode_error",
            message=f"Failed to parse raw text as valid JSON: {str(exc)}"
        )
        return False, None, [error_detail]

    try:
        response = AgentResponse.model_validate(parsed_data)
        return True, response, None
    except ValidationError as exc:
        errors = []
        for err in exc.errors():
            # Construct dot-notation path for location
            field_path = ".".join(str(loc) for loc in err["loc"])
            errors.append(ValidationErrorDetail(
                field=field_path,
                type=err["type"],
                message=err["msg"]
            ))
        return False, None, errors


def validate_with_retry(
    generate_fn: Callable[[Optional[List[ValidationErrorDetail]]], str],
    max_retries: int = 2
) -> ValidationResult:
    """
    Validates LLM output with a self-correcting retry loop.

    If validation fails, the generator function is called again with the validation errors
    passed as context, up to the maximum number of retries. Catches all exceptions to ensure
    no unhandled exceptions are raised to the caller.

    Args:
        generate_fn (Callable[[Optional[List[ValidationErrorDetail]]], str]):
            Callback function that accepts previous validation errors and returns a raw JSON string.
        max_retries (int, optional):
            The maximum number of retries allowed (excluding the initial attempt). Defaults to 2.

    Returns:
        ValidationResult: The structured outcome of the validation process.
    """
    attempts = 0
    max_attempts = max_retries + 1
    last_errors: Optional[List[ValidationErrorDetail]] = None

    while attempts < max_attempts:
        attempts += 1
        try:
            # Call the generation callback with the last errors (if any)
            raw_output = generate_fn(last_errors)
        except Exception as exc:
            # Catch exceptions from generate_fn itself
            error_detail = ValidationErrorDetail(
                field="generation",
                type="callback_error",
                message=f"Generation callback raised an exception: {str(exc)}"
            )
            last_errors = [error_detail]
            continue

        # Parse and validate the response
        success, response, errors = parse_and_validate(raw_output)
        if success:
            return ValidationResult(
                success=True,
                data=response,
                errors=None,
                attempts=attempts
            )
        
        last_errors = errors

    # If we exhausted all attempts, return the final failed result
    return ValidationResult(
        success=False,
        data=None,
        errors=last_errors,
        attempts=attempts
    )
