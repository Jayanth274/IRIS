"""
HTTP endpoints. Kept thin - delegates to case_controller.
Contract for these endpoints lives in /Contracts/api_contracts.md
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from Backend.app.controllers import case_controller

router = APIRouter()


class NewCaseRequest(BaseModel):
    equipment_type: str
    failure_mode: str
    description: str


class DecisionRequest(BaseModel):
    equipment_type: str
    failure_mode: str
    description: str
    resolution: str


@router.post("/cases")
def submit_case(payload: NewCaseRequest):
    try:
        result = case_controller.handle_new_case(
            payload.equipment_type,
            payload.failure_mode,
            payload.description,
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/cases/{case_id}/decision")
def submit_decision(case_id: str, payload: DecisionRequest):
    success = case_controller.handle_decision(
        case_id,
        payload.equipment_type,
        payload.failure_mode,
        payload.description,
        payload.resolution,
    )
    if not success:
        raise HTTPException(status_code=500, detail="Failed to log case")
    return {"status": "logged", "case_id": case_id}
