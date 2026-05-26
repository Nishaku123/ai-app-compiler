"""
POST /pipeline/schema
Thin HTTP wrapper around pipeline.stage3_schema.run()
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from pipeline.stage3_schema import run, SchemaGenerationError
from schemas.schema_models import SchemaOutput

router = APIRouter(prefix="/pipeline", tags=["pipeline"])


class SchemaRequest(BaseModel):
    run_id: str = Field(min_length=1, description="run_id from a completed Stage 2 /pipeline/design")


class SchemaResponse(BaseModel):
    run_id:   str
    schema_:  SchemaOutput = Field(alias="schema")
    saved_to: str

    model_config = {"populate_by_name": True}


@router.post("/schema", response_model=SchemaResponse, response_model_by_alias=True)
def generate_schema(body: SchemaRequest):
    """
    Stage 3 — generate ui/api/db/auth schemas from a completed Stage 2 design.
    Reads outputs/{run_id}/design.json; writes outputs/{run_id}/schema.json.
    Falls back to deterministic defaults if Ollama is unavailable.
    """
    try:
        schema = run(run_id=body.run_id)
    except SchemaGenerationError as e:
        raise HTTPException(status_code=422, detail=str(e))

    return SchemaResponse(
        run_id=schema.run_id,
        schema=schema,
        saved_to=f"outputs/{schema.run_id}/schema.json",
    )