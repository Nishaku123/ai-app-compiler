"""
POST /pipeline/design
Thin HTTP wrapper around pipeline.stage2_design.run()
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from pipeline.stage2_design import run, SystemDesignError
from schemas.design_models import DesignOutput

router = APIRouter(prefix="/pipeline", tags=["pipeline"])


class DesignRequest(BaseModel):
    run_id: str = Field(min_length=1, description="run_id from Stage 1 /pipeline/intent")


class DesignResponse(BaseModel):
    run_id:   str
    design:   DesignOutput
    saved_to: str


@router.post("/design", response_model=DesignResponse)
def generate_design(body: DesignRequest):
    """
    Stage 2 — generate system architecture from a completed Stage 1 intent.
    Reads outputs/{run_id}/intent.json; writes outputs/{run_id}/design.json.
    """
    try:
        design = run(run_id=body.run_id)
    except SystemDesignError as e:
        raise HTTPException(status_code=422, detail=str(e))

    return DesignResponse(
        run_id=design.run_id,
        design=design,
        saved_to=f"outputs/{design.run_id}/design.json",
    )