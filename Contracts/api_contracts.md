# API Contracts — Backend (Mohiddin)

## POST /cases
Request:
{
  "equipment_type": "Centrifugal Pump",
  "failure_mode": "Bearing wear",
  "description": "string"
}
Response 200:
{
  "query_vector": [float, ...],
  "matches": [
    {"case_id": str, "similarity_score": float, "confidence_band": str,
     "description": str, "resolution": str}
  ]
}

## POST /cases/{case_id}/decision
Request:
{
  "equipment_type": str,
  "failure_mode": str,
  "description": str,
  "resolution": str
}
Response 200: {"status": "logged", "case_id": str}

## Error shape (all endpoints)
Response 500: {"error": true, "message": str}
