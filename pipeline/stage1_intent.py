"""
Stage 1 — Intent Extraction
Responsibility : Parse raw NL into a validated IntentOutput.
Input          : str (user prompt)
Output         : IntentOutput + outputs/{run_id}/intent.json
LLM calls      : 1 (Ollama local)
"""

import json
import re
import uuid
from pathlib import Path

import requests
from pydantic import ValidationError

from schemas.models import IntentOutput

# ──────────────────────────────────────────────────────────────
# Config
# ──────────────────────────────────────────────────────────────

OUTPUTS_DIR = Path("outputs")

OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL = "tinyllama"
TIMEOUT = 300


PROMPT_TEMPLATE = """
Return ONLY valid JSON.

Extract app intent from this request:

{user_input}

JSON format:
{{
  "app_type": "web_app",
  "summary": "short summary",
  "features": [],
  "constraints": [],
  "tech_preferences": {{
    "language": "python",
    "framework": "fastapi",
    "database": "sqlite"
  }},
  "tone": "technical",
  "confidence": 0.9
}}

Rules:
- no markdown
- no explanation
- no extra text
- valid JSON only
"""


# ──────────────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────────────

def _strip_markdown(text: str) -> str:
    """Clean markdown or prose around JSON."""
    text = text.strip()

    # Remove ```json fences
    match = re.search(r"```(?:json)?\s*(.*?)\s*```", text, re.DOTALL)
    if match:
        return match.group(1).strip()

    # Extract first JSON object
    match = re.search(r"(\{.*\})", text, re.DOTALL)
    if match:
        return match.group(1).strip()

    return text


def _save(run_id: str, data: dict) -> Path:
    """Save intent output."""
    out_dir = OUTPUTS_DIR / run_id
    out_dir.mkdir(parents=True, exist_ok=True)

    path = out_dir / "intent.json"
    path.write_text(json.dumps(data, indent=2))

    return path


def _call_llm(user_input: str) -> dict:
    """Call Ollama local model."""

    payload = {
        "model": MODEL,
        "prompt": PROMPT_TEMPLATE.format(
            user_input=user_input
        ),
        "stream": False,
        "options": {
            "temperature": 0
        }
    }

    response = requests.post(
        OLLAMA_URL,
        json=payload,
        timeout=TIMEOUT
    )

    response.raise_for_status()

    body = response.json()

    raw_text = body.get("response", "").strip()

    if not raw_text:
        raise ValueError("Empty model response")

    cleaned = _strip_markdown(raw_text)

    return json.loads(cleaned)


# ──────────────────────────────────────────────────────────────
# Public API
# ──────────────────────────────────────────────────────────────

class IntentExtractionError(Exception):
    def __init__(self, message: str, raw=None):
        super().__init__(message)
        self.raw = raw


def run(
    user_input: str,
    run_id: str | None = None
) -> IntentOutput:

    if not user_input.strip():
        raise IntentExtractionError(
            "user_input cannot be empty"
        )

    run_id = run_id or str(uuid.uuid4())[:8]

    try:
        raw = _call_llm(user_input)

    except json.JSONDecodeError as e:
        raise IntentExtractionError(
            f"Invalid JSON from model: {e}"
        ) from e

    except Exception as e:
        raise IntentExtractionError(
            f"LLM call failed: {e}"
        ) from e

    raw["run_id"] = run_id

    # Simple repair fallback for weak local models
    if not raw.get("features"):
        raw["features"] = ["basic_application"]

    if not raw.get("summary"):
        raw["summary"] = user_input[:100]

    if not raw.get("app_type"):
        raw["app_type"] = "web_app"

    if not raw.get("tech_preferences"):
        raw["tech_preferences"] = {
        "language": "python",
        "framework": "fastapi",
        "database": "sqlite"
      } 

    if not raw.get("tone"):
        raw["tone"] = "technical"

    if not raw.get("confidence"):
        raw["confidence"] = 0.5

    try:
        intent = IntentOutput(**raw)

    except ValidationError as e:
        raise IntentExtractionError(
            f"Schema validation failed: {e}",
            raw=raw
        ) from e

    _save(
        run_id,
        intent.model_dump()
    )

    return intent