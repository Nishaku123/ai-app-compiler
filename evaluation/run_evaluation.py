"""
Evaluation Framework — run_evaluation.py
Runs all prompts in prompts.json through the full 6-stage pipeline.
Saves per-run details to evaluation/results.json
Saves aggregate metrics to evaluation/summary.json
Usage: python -m evaluation.run_evaluation
"""

import json
import sys
import time
import uuid
import traceback
from pathlib import Path
from datetime import datetime, timezone

# ── Path setup so pipeline imports resolve ────────────────────────────────────
sys.path.insert(0, str(Path(__file__).parent.parent))

from pipeline.stage1_intent    import run as run_intent,   IntentExtractionError
from pipeline.stage2_design    import run as run_design,    SystemDesignError
from pipeline.stage3_schema    import run as run_schema,    SchemaGenerationError
from pipeline.stage4_validation import run as run_validate, ValidationError
from pipeline.stage5_repair    import run as run_repair,    RepairError
from pipeline.stage6_simulation import run as run_simulate, SimulationError

EVAL_DIR    = Path(__file__).parent
PROMPTS     = EVAL_DIR / "prompts.json"
RESULTS_OUT = EVAL_DIR / "results.json"
SUMMARY_OUT = EVAL_DIR / "summary.json"

STAGES = [
    ("intent",   lambda run_id, inp: run_intent(inp, run_id)),
    ("design",   lambda run_id, _:   run_design(run_id)),
    ("schema",   lambda run_id, _:   run_schema(run_id)),
    ("validate", lambda run_id, _:   run_validate(run_id)),
    ("repair",   lambda run_id, _:   run_repair(run_id)),
    ("simulate", lambda run_id, _:   run_simulate(run_id)),
]

STAGE_ERRORS = (
    IntentExtractionError, SystemDesignError, SchemaGenerationError,
    ValidationError, RepairError, SimulationError,
)

def run_single(prompt_obj: dict) -> dict:
    """Run one prompt through all 6 stages. Returns a result record."""
    run_id     = str(uuid.uuid4())[:8]
    prompt     = prompt_obj["prompt"]
    stage_times: dict[str, float] = {}
    stage_pass:  dict[str, bool]  = {}
    failed_stage = None
    error_msg    = None
    retries      = 0

    t_total = time.monotonic()

    for name, fn in STAGES:
        t0 = time.monotonic()
        try:
            result = fn(run_id, prompt)
            stage_times[name] = round(time.monotonic() - t0, 3)
            stage_pass[name]  = True

            # Repair counts as a retry if it actually patched something
            if name == "repair" and getattr(result, "repaired", False):
                retries += 1

        except STAGE_ERRORS as e:
            stage_times[name] = round(time.monotonic() - t0, 3)
            stage_pass[name]  = False
            failed_stage      = name
            error_msg         = str(e)
            break
        except Exception as e:
            stage_times[name] = round(time.monotonic() - t0, 3)
            stage_pass[name]  = False
            failed_stage      = name
            error_msg         = f"Unexpected: {e}"
            break

    total_latency = round(time.monotonic() - t_total, 3)
    success       = failed_stage is None

    return {
        "id":            prompt_obj["id"],
        "category":      prompt_obj["category"],
        "run_id":        run_id,
        "success":       success,
        "failed_stage":  failed_stage,
        "error":         error_msg,
        "retries":       retries,
        "latency_s":     total_latency,
        "stage_times":   stage_times,
        "stage_pass":    stage_pass,
        "validation_ok": stage_pass.get("validate", False),
        "simulation_ok": stage_pass.get("simulate", False),
    }

def build_summary(results: list[dict]) -> dict:
    total    = len(results)
    success  = sum(1 for r in results if r["success"])
    failed   = total - success

    latencies = [r["latency_s"] for r in results]
    avg_lat   = round(sum(latencies) / total, 3) if total else 0

    retries_total = sum(r["retries"] for r in results)
    avg_retries   = round(retries_total / total, 3) if total else 0

    # Failure breakdown by stage
    failure_types: dict[str, int] = {}
    for r in results:
        if r["failed_stage"]:
            failure_types[r["failed_stage"]] = failure_types.get(r["failed_stage"], 0) + 1

    # Category breakdown
    by_category: dict[str, dict] = {}
    for r in results:
        cat = r["category"]
        if cat not in by_category:
            by_category[cat] = {"total": 0, "success": 0}
        by_category[cat]["total"] += 1
        if r["success"]:
            by_category[cat]["success"] += 1

    val_pass  = sum(1 for r in results if r["validation_ok"])
    sim_pass  = sum(1 for r in results if r["simulation_ok"])

    return {
        "generated_at":       datetime.now(timezone.utc).isoformat(),
        "total_prompts":      total,
        "successful_runs":    success,
        "failed_runs":        failed,
        "success_rate":       round(success / total, 3) if total else 0,
        "avg_latency_s":      avg_lat,
        "avg_retries":        avg_retries,
        "total_retries":      retries_total,
        "validation_pass_rate": round(val_pass / total, 3) if total else 0,
        "simulation_pass_rate": round(sim_pass / total, 3) if total else 0,
        "failure_by_stage":   failure_types,
        "results_by_category": by_category,
    }

def main():
    prompts = json.loads(PROMPTS.read_text())
    results = []

    print(f"\n{'─'*54}")
    print(f"  NL Compiler — Evaluation Framework")
    print(f"  {len(prompts)} prompts · {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'─'*54}\n")

    for i, p in enumerate(prompts, 1):
        print(f"[{i:02d}/{len(prompts)}] {p['id']:<16} {p['category']:<28} ", end="", flush=True)
        result = run_single(p)
        results.append(result)

        mark   = "✓" if result["success"] else "✗"
        detail = f"{result['latency_s']}s" if result["success"] else f"FAIL @ {result['failed_stage']}"
        print(f"{mark}  {detail}")

    summary = build_summary(results)

    RESULTS_OUT.write_text(json.dumps(results,  indent=2))
    SUMMARY_OUT.write_text(json.dumps(summary, indent=2))

    print(f"\n{'─'*54}")
    print(f"  Results   : {RESULTS_OUT}")
    print(f"  Summary   : {SUMMARY_OUT}")
    print(f"{'─'*54}")
    print(f"  Total     : {summary['total_prompts']}")
    print(f"  Success   : {summary['successful_runs']}  ({summary['success_rate']*100:.1f}%)")
    print(f"  Failed    : {summary['failed_runs']}")
    print(f"  Avg Latency: {summary['avg_latency_s']}s")
    print(f"  Validation: {summary['validation_pass_rate']*100:.1f}% pass rate")
    print(f"  Simulation: {summary['simulation_pass_rate']*100:.1f}% pass rate")
    print(f"{'─'*54}\n")

if __name__ == "__main__":
    main()