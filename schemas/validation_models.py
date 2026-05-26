from pydantic import BaseModel
from typing import Literal


class ValidationIssue(BaseModel):
    layer:   str          # e.g. "ui↔api", "api↔db", "auth↔pages", "structure"
    check:   str          # short rule name
    detail:  str          # human-readable description


class ValidationOutput(BaseModel):
    """Stage 4 output contract — consumed by Stage 5 (repair)."""
    run_id:     str
    valid:      bool
    errors:     list[ValidationIssue]   # blocks progression
    warnings:   list[ValidationIssue]   # advisory only
    repairable: bool                    # True if Stage 5 can attempt auto-fix