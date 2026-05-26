"""
POST /pipeline/intent
Thin HTTP wrapper around pipeline.stage1_intent.run()
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from pipeline.stage1_intent import run, IntentExtractionError
from schemas.models import IntentOutput

router = APIRouter(prefix="/pipeline", tags=["pipeline"])


class IntentRequest(BaseModel):
    input:  str            = Field(min_length=10, max_length=2000)
    run_id: str | None     = Field(default=None, description="Reuse an existing run")


class IntentResponse(BaseModel):
    run_id:  str
    intent:  IntentOutput
    saved_to: str


@router.post("/intent", response_model=IntentResponse)
def extract_intent(body: IntentRequest):
    """
    Stage 1 — extract structured intent from natural language.
    On success, writes intent.json to outputs/{run_id}/ and returns the parsed model.
    """
    try:
        intent = run(user_input=body.input, run_id=body.run_id)
    except IntentExtractionError as e:
        raise HTTPException(status_code=422, detail=str(e))

    return IntentResponse(
        run_id=intent.run_id,
        intent=intent,
        saved_to=f"outputs/{intent.run_id}/intent.json",
    )