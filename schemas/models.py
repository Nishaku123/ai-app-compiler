from pydantic import BaseModel, Field
from typing import Literal
from enum import Enum


class AppType(str, Enum):
    web_app      = "web_app"
    api_service  = "api_service"
    cli_tool     = "cli_tool"
    data_pipeline = "data_pipeline"
    unknown      = "unknown"


class TechPreferences(BaseModel):
    language:  str = Field(default="python", description="Primary language")
    framework: str = Field(default="fastapi",  description="Main framework")
    database:  str | None = Field(default=None)


class IntentOutput(BaseModel):
    """Stage 1 output contract. All downstream stages consume this."""
    run_id:           str
    app_type:         AppType
    summary:          str              = Field(max_length=200)
    features:         list[str]        = Field(min_length=1, max_length=12)
    constraints:      list[str]        = Field(default_factory=list, max_length=8)
    tech_preferences: TechPreferences  = Field(default_factory=TechPreferences)
    tone:             Literal["formal", "casual", "technical"] = "technical"
    confidence:       float            = Field(ge=0.0, le=1.0, default=1.0)