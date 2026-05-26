from pydantic import BaseModel, Field
from typing import Literal


# ── UI Schema ────────────────────────────────────────────────────────────────

class UIComponent(BaseModel):
    name:   str
    type:   str                          # e.g. "form", "table", "card", "chart"
    fields: list[str] = Field(default_factory=list)


class UIPage(BaseModel):
    name:       str
    route:      str
    layout:     Literal["default", "sidebar", "full", "auth"] = "default"
    components: list[UIComponent] = Field(min_length=1)


class UISchema(BaseModel):
    pages: list[UIPage] = Field(min_length=1)


# ── API Schema ───────────────────────────────────────────────────────────────

class APIEndpoint(BaseModel):
    path:            str                 # e.g. "/api/users"
    method:          Literal["GET", "POST", "PUT", "DELETE", "PATCH"]
    request_fields:  list[str] = Field(default_factory=list)
    response_fields: list[str] = Field(min_length=1)
    roles:           list[str] = Field(min_length=1)


class APISchema(BaseModel):
    endpoints: list[APIEndpoint] = Field(min_length=1)


# ── DB Schema ────────────────────────────────────────────────────────────────

class DBColumn(BaseModel):
    name:     str
    type:     str                        # e.g. "string", "integer", "boolean", "datetime"
    nullable: bool = True
    unique:   bool = False


class DBTable(BaseModel):
    name:      str
    columns:   list[DBColumn] = Field(min_length=1)
    relations: list[str]      = Field(default_factory=list)


class DBSchema(BaseModel):
    tables: list[DBTable] = Field(min_length=1)


# ── Auth Rules ───────────────────────────────────────────────────────────────

class AuthRule(BaseModel):
    role:      str
    resource:  str
    actions:   list[str] = Field(min_length=1)


class AuthRules(BaseModel):
    rules: list[AuthRule] = Field(min_length=1)


# ── Root Output ──────────────────────────────────────────────────────────────

class SchemaOutput(BaseModel):
    """Stage 3 output contract — consumed by Stages 4-6."""
    run_id:     str
    ui_schema:  UISchema
    api_schema: APISchema
    db_schema:  DBSchema
    auth_rules: AuthRules