"""Repair configuration. Credentials are read only at live dispatch."""
import os
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, Field


class RepairSettings(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, str_strip_whitespace=True)
    provider: Literal["mock", "gemini", "groq"] = "mock"
    model: str = ""
    timeout_seconds: float = Field(default=30, gt=0)
    total_timeout_seconds: float = Field(default=60, gt=0)
    max_attempts: int = Field(default=1, ge=1, le=5)
    max_output_tokens: int = Field(default=2048, ge=1, le=65536)

    @classmethod
    def from_env(cls, provider=None, environ=None):
        if environ is None:
            load_dotenv(Path(__file__).resolve().parents[1] / ".env", override=False)
            environ = os.environ
        data = {k: environ["REPAIR_" + k.upper()] for k in cls.model_fields
                if "REPAIR_" + k.upper() in environ}
        if provider:
            data["provider"] = provider
        return cls.model_validate(data)
