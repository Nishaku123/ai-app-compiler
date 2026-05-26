"""
Stage 6 — Execution Simulation
Responsibility : Simulate runtime scenarios from schema + repair outputs.
Input          : outputs/{run_id}/schema.json + repair.json
Output         : outputs/{run_id}/simulation.json  (SimulationOutput)
LLM calls      : 0  (pure deterministic Python)
"""

import json
from pathlib import Path

from schemas.simulation_models import (
    SimulationOutput, Simulation, SimulationStep, SimulationSummary,
)

OUTPUTS_DIR = Path("outputs")

class SimulationError(Exception):
    pass

# ── I/O ───────────────────────────────────────────────────────────────────────

def _load(run_id: str) -> tuple[dict, dict]:
    sp = OUTPUTS_DIR / run_id / "schema.json"
    rp = OUTPUTS_DIR / run_id / "repair.json"
    if not sp.exists(): raise SimulationError(f"schema.json not found for run_id={run_id}")
    repair = json.loads(rp.read_text()) if rp.exists() else {}
    return json.loads(sp.read_text()), repair

def _save(run_id: str, data: dict) -> None:
    (OUTPUTS_DIR / run_id / "simulation.json").write_text(json.dumps(data, indent=2))

# ── Index builders ────────────────────────────────────────────────────────────

def _all_roles(schema: dict) -> list[str]:
    roles = {r["role"] for r in schema.get("auth_rules", {}).get("rules", [])}
    return list(roles) or ["user"]

def _endpoint_map(schema: dict) -> dict[str, dict]:
    """path → endpoint dict"""
    return {ep["path"]: ep for ep in schema.get("api_schema", {}).get("endpoints", [])}

def _role_resources(schema: dict, role: str) -> set[str]:
    return {r["resource"] for r in schema.get("auth_rules", {}).get("rules", [])
            if r["role"] == role}

def _auth_endpoint(endpoints: dict) -> str | None:
    for path in endpoints:
        if "login" in path or "auth" in path or "token" in path:
            return path
    return None

# ── Scenario builders ─────────────────────────────────────────────────────────

def _sim_login(schema: dict) -> Simulation:
    eps = _endpoint_map(schema)
    auth_path = _auth_endpoint(eps)
    steps: list[SimulationStep] = []

    if auth_path:
        ep = eps[auth_path]
        steps.append(SimulationStep(
            action=f"POST {auth_path}", actor="anonymous",
            input={"email": "user@example.com", "password": "••••••"},
            output={"access_token": "<jwt>", "role": _all_roles(schema)[0]},
            status=200,
        ))
        success, reason = True, ""
    else:
        steps.append(SimulationStep(
            action="POST /api/auth/login", actor="anonymous",
            input={"email": "user@example.com", "password": "••••••"},
            output={"detail": "auth endpoint not defined in schema"},
            status=404,
        ))
        success, reason = False, "No auth/login endpoint found in api_schema"

    return Simulation(scenario="login_flow", steps=steps, success=success, reason=reason)

def _sim_dashboard(schema: dict) -> Simulation:
    pages = schema.get("ui_schema", {}).get("pages", [])
    dash = next((p for p in pages if "dashboard" in p["name"].lower()), pages[0] if pages else None)
    steps: list[SimulationStep] = []

    if dash:
        role = (dash.get("roles") or _all_roles(schema))[0]
        steps.append(SimulationStep(
            action=f"GET {dash['route']}", actor=role,
            input={"headers": {"Authorization": "Bearer <jwt>"}},
            output={"page": dash["name"], "components": [c["name"] for c in dash.get("components", [])]},
            status=200,
        ))
        steps.append(SimulationStep(
            action=f"GET {dash['route']}", actor="anonymous",
            input={"headers": {}},
            output={"detail": "Unauthorized"},
            status=401,
        ))
        return Simulation(scenario="dashboard_access", steps=steps, success=True)

    return Simulation(scenario="dashboard_access", steps=steps, success=False,
                      reason="No pages defined in ui_schema")

def _sim_crud(schema: dict) -> Simulation:
    tables = schema.get("db_schema", {}).get("tables", [])
    if not tables:
        return Simulation(scenario="crud_operation", steps=[], success=False, reason="No tables in db_schema")
    resource, role = tables[0]["name"], _all_roles(schema)[0]
    base, eps = f"/api/{resource}", _endpoint_map(schema)
    ops = [("GET",200,{},{"items":[],"total":0}),("POST",201,{"name":"example"},{"id":1}),
           ("PUT",200,{"id":1,"name":"updated"},{"id":1,"updated":True}),("DELETE",204,{"id":1},{})]
    steps = [SimulationStep(action=f"{m} {base}", actor=role, input=b, output=r, status=s)
             for m, s, b, r in ops
             if not (eps.get(base) and m not in (eps[base].get("method",""), "GET"))]
    return Simulation(scenario="crud_operation", steps=steps,
                      success=bool(steps), reason="" if steps else "No matching endpoints for CRUD")

def _sim_protected_route(schema: dict) -> Simulation:
    eps = _endpoint_map(schema)
    roles = _all_roles(schema)
    steps: list[SimulationStep] = []

    if len(roles) < 2 or not eps:
        return Simulation(scenario="protected_route_access", steps=steps, success=False,
                          reason="Need ≥2 roles and ≥1 endpoint to simulate access control")

    privileged, unprivileged = roles[0], roles[-1]
    path, ep = next(iter(eps.items()))
    ep_roles = ep.get("roles", [])

    steps.append(SimulationStep(
        action=f"{ep.get('method','GET')} {path}", actor=privileged,
        input={"headers": {"Authorization": "Bearer <jwt>", "role": privileged}},
        output={"data": ep.get("response_fields", [])},
        status=200 if privileged in ep_roles else 403,
    ))
    steps.append(SimulationStep(
        action=f"{ep.get('method','GET')} {path}", actor=unprivileged,
        input={"headers": {"Authorization": "Bearer <jwt>", "role": unprivileged}},
        output={"detail": "Forbidden"} if unprivileged not in ep_roles else {"data": []},
        status=403 if unprivileged not in ep_roles else 200,
    ))

    return Simulation(scenario="protected_route_access", steps=steps, success=True)

# ── Public API ────────────────────────────────────────────────────────────────

def run(run_id: str) -> SimulationOutput:
    schema, _ = _load(run_id)

    sims = [
        _sim_login(schema),
        _sim_dashboard(schema),
        _sim_crud(schema),
        _sim_protected_route(schema),
    ]

    success_count = sum(1 for s in sims if s.success)
    output = SimulationOutput(
        run_id=run_id,
        simulations=sims,
        summary=SimulationSummary(
            total=len(sims),
            success=success_count,
            failed=len(sims) - success_count,
        ),
    )
    _save(run_id, output.model_dump())
    return output