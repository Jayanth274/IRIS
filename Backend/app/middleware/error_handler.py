"""
Consistent error JSON shape across all endpoints - per agreed error contract.
"""

from fastapi import Request
from fastapi.responses import JSONResponse


async def error_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"error": True, "message": str(exc)},
    )
