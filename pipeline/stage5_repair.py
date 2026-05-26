"""
Stage 5 — Repair Engine
Responsibility : Patch schema.json based on validation.json errors.
Input          : outputs/{run_id}/schema.json + validation.json
Output         : outputs/{run_id}/repair.json  (RepairOutput)
LLM calls      : 0  (pure Python, targeted patches only)
"""

import json, re
from pathlib import Path
from copy import deepcopy

from schemas.repair_models import RepairOutput
from schemas.validation_models import ValidationOutput, ValidationIssue
from pipeline.stage4_validation import run as revalidate

OUTPUTS_DIR = Path("outputs")

class RepairError(Exception):
    pass

# ── I/O ───────────────────────────────────────────────────────────────────────

def _load(run_id: str) -> tuple[dict, ValidationOutput]:
    sp, vp = OUTPUTS_DIR / run_id / "schema.json", OUTPUTS_DIR / run_id / "validation.json"
    if not sp.exists(): raise RepairError(f"schema.json not found for run_id={run_id}")
    if not vp.exists(): raise RepairError(f"validation.json not found for run_id={run_id}")
    return json.loads(sp.read_text()), ValidationOutput(**json.loads(vp.read_text()))

def _save_schema(run_id: str, schema: dict) -> None:
    (OUTPUTS_DIR / run_id / "schema.json").write_text(json.dumps(schema, indent=2))

def _save_repair(run_id: str, data: dict) -> None:
    (OUTPUTS_DIR / run_id / "repair.json").write_text(json.dumps(data, indent=2))

# ── Helpers ───────────────────────────────────────────────────────────────────

def _db_col_names(s: dict) -> set[str]:
    return {c["name"] for t in s.get("db_schema", {}).get("tables", []) for c in t.get("columns", [])}

def _api_fields(s: dict) -> set[str]:
    fields: set[str] = set()
    for ep in s.get("api_schema", {}).get("endpoints", []):
        fields.update(ep.get("request_fields", [])); fields.update(ep.get("response_fields", []))
    return fields

# ── Patch handlers ────────────────────────────────────────────────────────────

_SKELETONS = {
    "ui_schema":  {"pages": [{"name": "Home", "route": "/", "layout": "default",
                               "components": [{"name": "HomeView", "type": "card", "fields": []}]}]},
    "api_schema": {"endpoints": [{"path": "/api/items", "method": "GET",
                                  "request_fields": [], "response_fields": ["id"], "roles": ["user"]}]},
    "db_schema":  {"tables": [{"name": "item",
                               "columns": [{"name": "id", "type": "integer", "nullable": False, "unique": True},
                                           {"name": "created_at", "type": "datetime", "nullable": True, "unique": False}],
                               "relations": []}]},
    "auth_rules": {"rules": [{"role": "user", "resource": "item", "actions": ["read"]}]},
}

def _patch_missing_top_key(s: dict, issue: ValidationIssue) -> bool:
    added = False
    for key, skel in _SKELETONS.items():
        if key not in s:
            s[key] = skel; added = True
    return added

def _patch_role_not_in_auth(s: dict, issue: ValidationIssue) -> bool:
    m = re.search(r"role '([^']+)'", issue.detail)
    if not m: return False
    role = m.group(1)
    tables = [t["name"] for t in s.get("db_schema", {}).get("tables", [])] or ["resource"]
    for table in tables:
        s.setdefault("auth_rules", {}).setdefault("rules", []).append(
            {"role": role, "resource": table, "actions": ["read"]})
    return True

def _patch_empty_actions(s: dict, _: ValidationIssue) -> bool:
    for rule in s.get("auth_rules", {}).get("rules", []):
        if not rule.get("actions"): rule["actions"] = ["read"]
    return True

def _patch_field_not_in_db(s: dict, issue: ValidationIssue) -> bool:
    m = re.search(r"field '([^']+)'", issue.detail)
    if not m or m.group(1) in _db_col_names(s): return False
    tables = s.get("db_schema", {}).get("tables", [])
    if not tables: return False
    tables[0]["columns"].append({"name": m.group(1), "type": "string", "nullable": True, "unique": False})
    return True

def _patch_field_not_in_api(s: dict, issue: ValidationIssue) -> bool:
    m = re.search(r"field '([^']+)'", issue.detail)
    if not m or m.group(1) in _api_fields(s): return False
    endpoints = s.get("api_schema", {}).get("endpoints", [])
    if not endpoints: return False
    endpoints[0].setdefault("response_fields", []).append(m.group(1))
    return True

_HANDLERS: dict[str, callable] = {
    "missing_top_key":      _patch_missing_top_key,
    "empty_list":           _patch_missing_top_key,
    "role_not_in_auth":     _patch_role_not_in_auth,
    "empty_actions":        _patch_empty_actions,
    "field_not_in_db":      _patch_field_not_in_db,
    "field_not_in_api":     _patch_field_not_in_api,
    "resource_not_a_table": lambda s, i: False,
}

# ── Public API ────────────────────────────────────────────────────────────────

def run(run_id: str) -> RepairOutput:
    schema, validation = _load(run_id)

    if validation.valid:
        result = RepairOutput(run_id=run_id, repaired=False,
                              patched_sections=[], skipped=[], result=validation)
        _save_repair(run_id, result.model_dump())
        return result

    patched = schema if validation.repairable else deepcopy(schema)
    patched_sections: list[str] = []
    skipped: list[str] = []

    for issue in (validation.errors + validation.warnings):
        handler = _HANDLERS.get(issue.check)
        if handler and handler(patched, issue):
            section = issue.layer.split("↔")[0].strip() or "structure"
            if section not in patched_sections:
                patched_sections.append(section)
        else:
            skipped.append(issue.check)

    _save_schema(run_id, patched)
    new_validation = revalidate(run_id)

    result = RepairOutput(run_id=run_id, repaired=len(patched_sections) > 0,
                          patched_sections=patched_sections,
                          skipped=list(set(skipped)), result=new_validation)
    _save_repair(run_id, result.model_dump())
    return result