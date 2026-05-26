"""
Stage 4 — Validation Engine
Responsibility : Cross-layer consistency checks on SchemaOutput.
Input          : outputs/{run_id}/schema.json
Output         : outputs/{run_id}/validation.json  (ValidationOutput)
LLM calls      : 0  (pure Python rules engine)
"""

import json
from pathlib import Path

from schemas.validation_models import ValidationOutput, ValidationIssue

OUTPUTS_DIR = Path("outputs")

# ── Loader ────────────────────────────────────────────────────────────────────

class ValidationError(Exception):
    pass


def _load(run_id: str) -> dict:
    p = OUTPUTS_DIR / run_id / "schema.json"
    if not p.exists():
        raise ValidationError(f"schema.json not found for run_id={run_id}")
    return json.loads(p.read_text())


def _save(run_id: str, data: dict) -> None:
    (OUTPUTS_DIR / run_id / "validation.json").write_text(json.dumps(data, indent=2))


# ── Index builders ────────────────────────────────────────────────────────────

def _api_fields(schema: dict) -> set[str]:
    """All request + response field names across every API endpoint."""
    fields: set[str] = set()
    for ep in schema.get("api_schema", {}).get("endpoints", []):
        fields.update(ep.get("request_fields", []))
        fields.update(ep.get("response_fields", []))
    return fields


def _db_fields(schema: dict) -> set[str]:
    """All column names across every DB table."""
    cols: set[str] = set()
    for tbl in schema.get("db_schema", {}).get("tables", []):
        for col in tbl.get("columns", []):
            cols.add(col.get("name", ""))
    return cols


def _auth_roles(schema: dict) -> set[str]:
    """All roles defined in auth_rules."""
    return {r.get("role", "") for r in schema.get("auth_rules", {}).get("rules", [])}


# ── Check functions  (each returns lists of errors / warnings) ─────────────

def _check_structure(schema: dict) -> tuple[list, list]:
    errors, warnings = [], []
    top_keys = {"ui_schema", "api_schema", "db_schema", "auth_rules"}
    for key in top_keys:
        if key not in schema:
            errors.append(ValidationIssue(
                layer="structure", check="missing_top_key",
                detail=f"'{key}' is absent from schema.json"))

    # Empty list guards
    empties = {
        "ui_schema.pages":        schema.get("ui_schema", {}).get("pages", None),
        "api_schema.endpoints":   schema.get("api_schema", {}).get("endpoints", None),
        "db_schema.tables":       schema.get("db_schema", {}).get("tables", None),
        "auth_rules.rules":       schema.get("auth_rules", {}).get("rules", None),
    }
    for path, val in empties.items():
        if val is None:
            errors.append(ValidationIssue(layer="structure", check="missing_list",
                                          detail=f"'{path}' key is missing"))
        elif len(val) == 0:
            errors.append(ValidationIssue(layer="structure", check="empty_list",
                                          detail=f"'{path}' must not be empty"))
    return errors, warnings


def _check_ui_api(schema: dict) -> tuple[list, list]:
    """UI component fields must exist in API schema."""
    errors, warnings = [], []
    api_fields = _api_fields(schema)
    if not api_fields:
        return errors, warnings   # structural check already caught this

    for page in schema.get("ui_schema", {}).get("pages", []):
        for comp in page.get("components", []):
            for field in comp.get("fields", []):
                if field not in api_fields:
                    warnings.append(ValidationIssue(
                        layer="ui↔api", check="field_not_in_api",
                        detail=f"Component '{comp.get('name')}' field '{field}' "
                               f"has no match in any API endpoint"))
    return errors, warnings


def _check_api_db(schema: dict) -> tuple[list, list]:
    """API request/response fields must exist in DB columns."""
    errors, warnings = [], []
    db_cols = _db_fields(schema)
    if not db_cols:
        return errors, warnings

    EXEMPT = {"token", "password", "access_token", "refresh_token", "message", "status"}
    for ep in schema.get("api_schema", {}).get("endpoints", []):
        all_fields = ep.get("request_fields", []) + ep.get("response_fields", [])
        for field in all_fields:
            if field in EXEMPT:
                continue
            if field not in db_cols:
                warnings.append(ValidationIssue(
                    layer="api↔db", check="field_not_in_db",
                    detail=f"Endpoint '{ep.get('path')}' field '{field}' "
                           f"has no matching DB column"))
    return errors, warnings


def _check_auth_pages(schema: dict) -> tuple[list, list]:
    """Page roles must be defined in auth_rules."""
    errors, warnings = [], []
    auth_roles = _auth_roles(schema)
    if not auth_roles:
        return errors, warnings

    for page in schema.get("ui_schema", {}).get("pages", []):
        for role in page.get("roles", []):
            if role not in auth_roles:
                errors.append(ValidationIssue(
                    layer="auth↔pages", check="role_not_in_auth",
                    detail=f"Page '{page.get('name')}' uses role '{role}' "
                           f"which is not defined in auth_rules"))
    return errors, warnings


def _check_permissions(schema: dict) -> tuple[list, list]:
    """Auth rule resources should correspond to a DB table or API path segment."""
    errors, warnings = [], []
    tables = {t.get("name", "") for t in schema.get("db_schema", {}).get("tables", [])}
    for rule in schema.get("auth_rules", {}).get("rules", []):
        resource = rule.get("resource", "")
        if resource and resource not in tables:
            warnings.append(ValidationIssue(
                layer="auth↔db", check="resource_not_a_table",
                detail=f"Auth rule resource '{resource}' has no matching DB table"))
        if not rule.get("actions"):
            errors.append(ValidationIssue(
                layer="auth↔db", check="empty_actions",
                detail=f"Auth rule for role '{rule.get('role')}' / "
                       f"resource '{resource}' has no actions"))
    return errors, warnings


# ── Public API ────────────────────────────────────────────────────────────────

def run(run_id: str) -> ValidationOutput:
    """
    Validate cross-layer consistency of schema.json.

    Args:
        run_id: must match an existing outputs/{run_id}/schema.json

    Returns:
        ValidationOutput (also written to outputs/{run_id}/validation.json)
    """
    schema = _load(run_id)

    all_errors:   list[ValidationIssue] = []
    all_warnings: list[ValidationIssue] = []

    for check_fn in (_check_structure, _check_ui_api,
                     _check_api_db, _check_auth_pages, _check_permissions):
        errs, warns = check_fn(schema)
        all_errors.extend(errs)
        all_warnings.extend(warns)

    # repairable = only warnings, or only minor field-mismatch errors
    repairable = all(
        e.check in {"field_not_in_api", "field_not_in_db", "resource_not_a_table"}
        for e in all_errors
    ) if all_errors else False

    result = ValidationOutput(
        run_id=run_id,
        valid=len(all_errors) == 0,
        errors=all_errors,
        warnings=all_warnings,
        repairable=repairable,
    )
    _save(run_id, result.model_dump())
    return result