"""
POST /pipeline/repair
Thin HTTP wrapper around pipeline.stage5_repair.run()
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from pipeline.stage5_repair import run, RepairError
from schemas.repair_models import RepairOutput

router = APIRouter(prefix="/pipeline", tags=["pipeline"])


class RepairRequest(BaseModel):
    run_id: str = Field(min_length=1, description="run_id from a completed Stage 4 /pipeline/validate")


class RepairResponse(BaseModel):
    run_id:           str
    repaired:         bool
    patched_sections: list[str]
    skipped:          list[str]
    still_valid:      bool
    saved_to:         str


@router.post("/repair", response_model=RepairResponse)
def repair_schema(body: RepairRequest):
    """
    Stage 5 — repair schema.json based on validation errors.
    Reads schema.json + validation.json; writes repaired schema.json + repair.json.
    Returns 200 even if repair could not fully resolve all issues — check still_valid.
    """
    try:
        result = run(run_id=body.run_id)
    except RepairError as e:
        raise HTTPException(status_code=422, detail=str(e))

    return RepairResponse(
        run_id=result.run_id,
        repaired=result.repaired,
        patched_sections=result.patched_sections,
        skipped=result.skipped,
        still_valid=result.result.valid,
        saved_to=f"outputs/{result.run_id}/repair.json",
    )