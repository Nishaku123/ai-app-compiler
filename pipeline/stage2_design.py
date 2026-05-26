"""
Stage 2 — System Design
Responsibility : Convert IntentOutput → app architecture.
Input          : outputs/{run_id}/intent.json
Output         : outputs/{run_id}/design.json
LLM calls      : 1
"""

import json
import re
from pathlib import Path

import requests
from pydantic import ValidationError

from schemas.design_models import DesignOutput


# ─────────────────────────────────────────────
# Config
# ─────────────────────────────────────────────

OUTPUTS_DIR = Path("outputs")

OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL = "tinyllama"
TIMEOUT = 300


PROMPT_TEMPLATE = """
Return ONLY valid JSON.

Generate app system design from this intent:

{intent}

Format:
{{
  "entities": [
    {{
      "name": "User",
      "fields": ["id", "email"],
      "relations": []
    }}
  ],
  "user_roles": [
    "admin",
    "user"
  ],
  "permissions": [
    {{
      "role": "admin",
      "resource": "dashboard",
      "actions": ["read", "write"]
    }}
  ],
  "app_pages": [
    {{
      "name": "Dashboard",
      "route": "/dashboard",
      "roles": ["admin"],
      "components": ["navbar"]
    }}
  ],
  "navigation_flow": [
    "login",
    "dashboard"
  ],
  "business_flows": [
    {{
      "name": "login",
      "steps": [
        "enter credentials",
        "authenticate"
      ]
    }}
  ]
}}

Rules:
- JSON only
- no markdown
- no explanation
- minimal output
"""


# ─────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────

def _load_intent(run_id: str) -> dict:
    path = OUTPUTS_DIR / run_id / "intent.json"

    if not path.exists():
        raise SystemDesignError(
            f"intent.json not found for {run_id}"
        )

    return json.loads(path.read_text())


def _save(run_id: str, data: dict):
    path = OUTPUTS_DIR / run_id / "design.json"

    path.write_text(
        json.dumps(data, indent=2)
    )


def _strip(text: str) -> str:
    """Extract JSON safely."""

    text = text.strip()

    match = re.search(
        r"```(?:json)?\s*(.*?)\s*```",
        text,
        re.DOTALL
    )

    if match:
        text = match.group(1)

    start = text.find("{")
    end = text.rfind("}")

    if start != -1 and end != -1:
        return text[start:end + 1]

    return text


def _ollama(prompt: str) -> str:
    response = requests.post(
        OLLAMA_URL,
        json={
            "model": MODEL,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": 0
            }
        },
        timeout=TIMEOUT
    )

    response.raise_for_status()

    return (
        response.json()
        .get("response", "")
        .strip()
    )


def _parse(raw: str) -> dict:
    if not raw:
        raise ValueError(
            "Empty model response"
        )

    cleaned = _strip(raw)

    return json.loads(cleaned)


# ─────────────────────────────────────────────
# Public API
# ─────────────────────────────────────────────

class SystemDesignError(Exception):
    def __init__(self, message, raw=None):
        super().__init__(message)
        self.raw = raw


def run(run_id: str) -> DesignOutput:

    intent = _load_intent(run_id)

    try:
        raw = _parse(
            _ollama(
                PROMPT_TEMPLATE.format(
                    intent=json.dumps(intent)
                )
            )
        )

    except Exception as e:
        raise SystemDesignError(
            f"LLM failed: {e}"
        ) from e

    # ─────────────────────────────────
    # Repair malformed output
    # ─────────────────────────────────

    fixed_pages = []

    for page in raw.get("app_pages", []):

        # malformed login flow
        if "steps" in page:
            fixed_pages.append({
                "name": page.get("name", "Page"),
                "route": f"/{page.get('name', 'page').lower()}",
                "roles": ["user"],
                "components": ["form"]
            })
            continue

        fixed_pages.append({
            "name": page.get(
                "name",
                "Dashboard"
            ),
            "route": page.get(
                "route",
                f"/{page.get('name', 'dashboard').lower()}"
            ),
            "roles": page.get(
                "roles",
                [page.get("role", "user")]
            ),
            "components": page.get(
                "components",
                ["card"]
            )
        })

    raw["app_pages"] = fixed_pages

    # fallback defaults
    if not raw.get("entities"):
        raw["entities"] = [{
            "name": "User",
            "fields": ["id", "email"],
            "relations": []
        }]

    if not raw.get("user_roles"):
        raw["user_roles"] = [
            "admin",
            "user"
        ]

    if not raw.get("permissions"):
        raw["permissions"] = [{
            "role": "admin",
            "resource": "dashboard",
            "actions": ["read", "write"]
        }]

    if not raw.get("business_flows"):
        raw["business_flows"] = [{
            "name": "login",
            "steps": [
                "enter credentials",
                "authenticate"
            ]
        }]

    if not raw.get("navigation_flow"):
        raw["navigation_flow"] = [
            "login",
            "dashboard"
        ]

    raw["run_id"] = run_id

    # ─────────────────────────────────
    # Validate
    # ─────────────────────────────────

    try:
        design = DesignOutput(**raw)

    except ValidationError as e:
        raise SystemDesignError(
            f"Validation failed: {e}",
            raw=raw
        )

    _save(
        run_id,
        design.model_dump()
    )

    return design