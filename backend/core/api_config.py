import os
import re
from pathlib import Path

from dotenv import dotenv_values
from pydantic import BaseModel, Field, field_validator

ROOT = Path(__file__).resolve().parents[1]


class ApiConfig(BaseModel):
    host: str = "127.0.0.1"
    port: int = Field(8000, ge=1, le=65535)
    allowed_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    enable_live: bool = False
    max_concurrent_jobs: int = Field(1, ge=1, le=8)
    max_queued_jobs: int = Field(4, ge=0, le=32)
    max_gemini_attempts: int = Field(10, ge=0, le=100)
    max_search_attempts: int = Field(2, ge=0, le=20)
    max_job_seconds: int = Field(120, ge=1, le=600)

    @field_validator("allowed_origins", mode="before")
    @classmethod
    def origins(cls, value):
        if isinstance(value, str):
            value = [v.strip() for v in value.split(",") if v.strip()]
        if any(not re.fullmatch(r"https?://[a-zA-Z0-9.-]+(:[0-9]{1,5})?", v) for v in value):
            raise ValueError("Explicit HTTP origins required")
        return value

    @classmethod
    def load(cls):
        env = {**dotenv_values(ROOT / ".env"), **os.environ}
        return cls(**{k: env["API_" + k.upper()] for k in cls.model_fields if "API_" + k.upper() in env})
