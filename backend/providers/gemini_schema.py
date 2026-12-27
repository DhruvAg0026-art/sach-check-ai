"""Provider-facing JSON schema compatibility for Google GenAI structured output."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel


def gemini_provider_schema(response_model: type[BaseModel]) -> dict[str, Any]:
    """Omit unsupported false additionalProperties markers for the SDK request."""
    schema = response_model.model_json_schema()

    def remove_false_additional_properties(value: object) -> None:
        if isinstance(value, dict):
            if value.get("additionalProperties") is False:
                del value["additionalProperties"]
            for nested in value.values():
                remove_false_additional_properties(nested)
        elif isinstance(value, list):
            for nested in value:
                remove_false_additional_properties(nested)

    remove_false_additional_properties(schema)
    return schema
