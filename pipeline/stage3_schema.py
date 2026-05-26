"""
Stage 3 — Schema Generation
Responsibility : Convert DesignOutput → ui/api/db/auth schemas.
Input          : outputs/{run_id}/design.json
Output         : outputs/{run_id}/schema.json  (SchemaOutput)
LLM calls      : 1 primary + 1 repair; deterministic fallback on total failure
"""

import json
import re
from pathlib import Path

import requests
from pydantic import ValidationError

from schemas.schema_models import (
    SchemaOutput, UISchema, UIPage, UIComponent,
    APISchema, APIEndpoint, DBSchema, DBTable, DBColumn,
    AuthRules, AuthRule,
)

OUTPUTS_DIR = Path("outputs")
OLLAMA_URL  = "http://localhost:11434/api/generate"
MODEL       = "tinyllama"
TIMEOUT     = 300

PROMPT = """\
You are a software architect. Output ONLY a single valid JSON object.
No markdown. No code fences. No explanation. No text before or after the JSON.

Application design:
{design}

Return exactly this structure:
{{
  "ui_schema": {{"pages": [{{"name":"str","route":"/path","layout":"default|sidebar|full|auth","components":[{{"name":"str","type":"form|table|card|chart","fields":["f1"]}}]}}]}},
  "api_schema": {{"endpoints": [{{"path":"/api/res","method":"GET|POST|PUT|DELETE|PATCH","request_fields":[],"response_fields":["id"],"roles":["user"]}}]}},
  "db_schema":  {{"tables": [{{"name":"str","columns":[{{"name":"id","type":"integer","nullable":false,"unique":true}}],"relations":[]}}]}},
  "auth_rules": {{"rules": [{{"role":"str","resource":"str","actions":["read"]}}]}}
}}

Rules: one UIPage per design page · one DBTable per entity · every table needs id+created_at · API endpoints cover CRUD per entity · auth_rules reflect design permissions.
JSON:"""

REPAIR_PROMPT = """\
Fix the JSON below to match the required schema. Output ONLY valid JSON. No markdown. No explanation.
Errors: {errors}
Broken: {broken}
Fixed JSON:"""


class SchemaGenerationError(Exception):
    def __init__(self, msg: str, raw: dict | None = None):
        super().__init__(msg); self.raw = raw


def _load(run_id: str) -> dict:
    p = OUTPUTS_DIR / run_id / "design.json"
    if not p.exists():
        raise SchemaGenerationError(f"design.json not found for run_id={run_id}")
    return json.loads(p.read_text())


def _save(run_id: str, data: dict) -> None:
    (OUTPUTS_DIR / run_id / "schema.json").write_text(json.dumps(data, indent=2))


def _strip(text: str) -> str:
    text = text.strip()
    m = re.search(r"```(?:json)?\s*([\s\S]+?)\s*```", text)
    if m: return m.group(1).strip()
    m = re.search(r"(\{[\s\S]+\})", text)
    return m.group(1).strip() if m else text


def _ollama(prompt: str) -> dict:
    r = requests.post(OLLAMA_URL,
        json={"model": MODEL, "prompt": prompt, "stream": False, "options": {"temperature": 0}},
        timeout=TIMEOUT)
    r.raise_for_status()
    raw = (r.json().get("response") or "").strip()
    if not raw: raise ValueError("empty Ollama response")
    return json.loads(_strip(raw))


def _fallback(design: dict, run_id: str) -> SchemaOutput:
    roles = design.get("user_roles", ["user"])
    entities = design.get("entities", [{"name": "Item", "fields": ["name"], "relations": []}])
    pages = design.get("app_pages", [{"name": "Home", "route": "/", "roles": roles}])
    std_cols = [DBColumn(name="id", type="integer", nullable=False, unique=True),
                DBColumn(name="created_at", type="datetime")]
    return SchemaOutput(
        run_id=run_id,
        ui_schema=UISchema(pages=[
            UIPage(name=p["name"], route=p.get("route", "/"), layout="default",
                   components=[UIComponent(name=p["name"] + "View", type="card")])
            for p in pages]),
        api_schema=APISchema(endpoints=[
            APIEndpoint(path=f"/api/{e['name'].lower()}", method="GET",
                        response_fields=e.get("fields", ["id"]), roles=roles)
            for e in entities]),
        db_schema=DBSchema(tables=[
            DBTable(name=e["name"].lower(), columns=std_cols + [
                DBColumn(name=f, type="string") for f in e.get("fields", [])],
                relations=e.get("relations", []))
            for e in entities]),
        auth_rules=AuthRules(rules=[
            AuthRule(role=r, resource=e["name"].lower(), actions=["read"])
            for r in roles for e in entities]),
    )


def run(run_id: str) -> SchemaOutput:
    design = _load(run_id)
    raw: dict = {}
    try:
        raw = _ollama(PROMPT.format(design=json.dumps(design, indent=2)))
        raw["run_id"] = run_id
        schema = SchemaOutput(**raw)
    except (json.JSONDecodeError, ValueError, requests.RequestException):
        schema = _fallback(design, run_id)
    except ValidationError as e:
        try:
            repaired = _ollama(REPAIR_PROMPT.format(
                errors=json.dumps(e.errors(), indent=2),
                broken=json.dumps(raw, indent=2)))
            repaired["run_id"] = run_id
            schema = SchemaOutput(**repaired)
        except Exception:
            schema = _fallback(design, run_id)
    _save(run_id, schema.model_dump())
    return schema