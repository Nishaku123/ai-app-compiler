from pydantic import BaseModel
from schemas.validation_models import ValidationOutput


class RepairOutput(BaseModel):
    """Stage 5 output contract."""
    run_id:           str
    repaired:         bool
    patched_sections: list[str]       # e.g. ["auth_rules", "db_schema"]
    skipped:          list[str]       # checks that couldn't be auto-repaired
    result:           ValidationOutput  # re-validation result after patching