"""
POST /pipeline/simulate
Thin HTTP wrapper around pipeline.stage6_simulation.run()
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from pipeline.stage6_simulation import run, SimulationError
from schemas.simulation_models import SimulationOutput

router = APIRouter(prefix="/pipeline", tags=["pipeline"])


class SimulationRequest(BaseModel):
    run_id: str = Field(min_length=1, description="run_id with completed schema.json (repair.json optional)")


class SimulationResponse(BaseModel):
    run_id:        str
    total:         int
    success:       int
    failed:        int
    simulations:   SimulationOutput
    saved_to:      str


@router.post("/simulate", response_model=SimulationResponse)
def simulate(body: SimulationRequest):
    """
    Stage 6 — simulate runtime execution scenarios from schema.json.
    Reads schema.json (+ repair.json if present); writes simulation.json.
    Always returns 200; check failed count for scenario failures.
    """
    try:
        result = run(run_id=body.run_id)
    except SimulationError as e:
        raise HTTPException(status_code=422, detail=str(e))

    return SimulationResponse(
        run_id=result.run_id,
        total=result.summary.total,
        success=result.summary.success,
        failed=result.summary.failed,
        simulations=result,
        saved_to=f"outputs/{result.run_id}/simulation.json",
    )