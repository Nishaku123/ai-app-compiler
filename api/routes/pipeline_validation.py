"""
POST /pipeline/validate
Thin HTTP wrapper around pipeline.stage4_validation.run()
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from pipeline.stage4_validation import run, ValidationError
from schemas.validation_models import ValidationOutput

router = APIRouter(prefix="/pipeline", tags=["pipeline"])


class ValidationRequest(BaseModel):
    run_id: str = Field(min_length=1, description="run_id from a completed Stage 3 /pipeline/schema")


class ValidationResponse(BaseModel):
    run_id:   str
    result:   ValidationOutput
    saved_to: str


@router.post("/validate", response_model=ValidationResponse)
def validate_schema(body: ValidationRequest):
    """
    Stage 4 — validate cross-layer consistency of schema.json.
    Reads outputs/{run_id}/schema.json; writes outputs/{run_id}/validation.json.
    Always returns 200; check result.valid to determine pass/fail.
    """
    try:
        result = run(run_id=body.run_id)
    except ValidationError as e:
        raise HTTPException(status_code=422, detail=str(e))

    return ValidationResponse(
        run_id=result.run_id,
        result=result,
        saved_to=f"outputs/{result.run_id}/validation.json",
    )