# Evaluation Framework

Tests the full NL Compiler pipeline against 20 prompts (10 normal + 10 edge cases) and produces structured metrics.

## Run

```bash
# From the project root (nl-compiler/)
python -m evaluation.run_evaluation
```

Outputs:
- `evaluation/results.json` — per-run record for all 20 prompts
- `evaluation/summary.json` — aggregate metrics

---

## Dataset

### Normal prompts (`normal_01` – `normal_10`)
Well-formed, realistic product descriptions covering:
task management · e-commerce · blog · chat · inventory · clinic booking · LMS · job board · expense reporting · analytics dashboard

### Edge case prompts (`edge_01` – `edge_10`)

| ID | Category | What it tests |
|---|---|---|
| `edge_01` | `edge_vague` | Single-sentence input with no features |
| `edge_02` | `edge_conflicting` | Mutually exclusive requirements (public + private) |
| `edge_03` | `edge_incomplete` | No domain or feature specifics |
| `edge_04` | `edge_role_ambiguity` | Roles with contradictory permission semantics |
| `edge_05` | `edge_missing_auth` | Healthcare data with no auth requirements stated |
| `edge_06` | `edge_impossible` | Physically impossible performance requirements |
| `edge_07` | `edge_overbroad` | "Rebuild Google Workspace" — scope too large |
| `edge_08` | `edge_payment_ambiguity` | Multiple conflicting payment models |
| `edge_09` | `edge_unclear_database` | No data model implied |
| `edge_10` | `edge_security_sensitive` | Intentionally insecure by design |

---

## Metrics

### `summary.json` fields

| Field | Description |
|---|---|
| `total_prompts` | Always 20 |
| `successful_runs` | Prompts that completed all 6 stages |
| `failed_runs` | Prompts that errored at any stage |
| `success_rate` | `successful / total` (0.0–1.0) |
| `avg_latency_s` | Mean wall-clock time per full run |
| `avg_retries` | Mean repair triggers per run |
| `validation_pass_rate` | Runs where Stage 4 reported `valid: true` |
| `simulation_pass_rate` | Runs where Stage 6 completed without error |
| `failure_by_stage` | Count of failures per stage name |
| `results_by_category` | Success/total breakdown per prompt category |

### `results.json` fields (per run)

| Field | Description |
|---|---|
| `id` | Prompt identifier |
| `category` | `normal` or `edge_*` |
| `run_id` | 8-char UUID used for output files |
| `success` | `true` if all 6 stages completed |
| `failed_stage` | Stage name where error occurred, or `null` |
| `error` | Error message string, or `null` |
| `retries` | Number of repair patches applied |
| `latency_s` | Total wall-clock seconds |
| `stage_times` | Per-stage timing `{ "intent": 1.2, ... }` |
| `stage_pass` | Per-stage boolean `{ "intent": true, ... }` |
| `validation_ok` | Stage 4 passed |
| `simulation_ok` | Stage 6 passed |

---

## What to expect

**Normal prompts:** should achieve high success rates. Latency is dominated by Ollama inference (~5–30s per stage depending on model and hardware).

**Edge cases:** expected to surface interesting failure modes:
- `edge_vague` and `edge_incomplete` — low confidence scores, minimal features
- `edge_conflicting` — Stage 4 validation warnings or errors
- `edge_impossible` / `edge_overbroad` — Stage 1 may cap features or return `confidence < 0.5`
- `edge_security_sensitive` — Stage 3/4 may flag auth rule issues
- `edge_missing_auth` — Stage 4 `role_not_in_auth` errors → Stage 5 repair triggered

Repair-triggered runs will show `retries: 1` and can be compared against their validation results to measure repair effectiveness.

---

## Output files location

```
evaluation/
├── prompts.json         # input dataset (read-only)
├── run_evaluation.py    # runner script
├── results.json         # generated after run
├── summary.json         # generated after run
└── README.md
outputs/
└── {run_id}/            # one dir per prompt run
    ├── intent.json
    ├── design.json
    ├── schema.json
    ├── validation.json
    ├── repair.json
    └── simulation.json
```

Each prompt's intermediate outputs are preserved under its `run_id` directory for inspection and debugging.