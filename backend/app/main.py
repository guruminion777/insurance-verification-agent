"""FastAPI service exposing verify_order."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException, Request

from backend.services.agent import verify_order

app = FastAPI(title="Insurance verification API", version="0.1.0")


@app.get("/")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/verify")
async def verify(request: Request) -> dict[str, Any]:
    """Accept a JSON order object; return verify_order result."""
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON body")

    if not isinstance(body, dict):
        raise HTTPException(
            status_code=400,
            detail="Request body must be a JSON object (dictionary)",
        )

    return verify_order(body)
