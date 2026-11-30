"""Convert Pydantic models to JSON Schemas accepted by strict structured output.

Strict modes (Anthropic strict tool use, OpenAI-style json_schema strict)
reject some keywords and require closed objects. We inline $refs, drop
unsupported constraints (Pydantic still enforces them after the call), make
every property required and set additionalProperties to false.
"""

from __future__ import annotations

import copy

from pydantic import BaseModel

UNSUPPORTED = {
    "title",
    "default",
    "examples",
    "minLength",
    "maxLength",
    "minimum",
    "maximum",
    "exclusiveMinimum",
    "exclusiveMaximum",
    "minItems",
    "maxItems",
    "pattern",
    "format",
    "uniqueItems",
    "multipleOf",
}


def _inline(node, defs):
    if isinstance(node, dict):
        if "$ref" in node:
            name = node["$ref"].rsplit("/", 1)[-1]
            return _inline(copy.deepcopy(defs[name]), defs)
        return {
            k: {name: _inline(schema, defs) for name, schema in v.items()} if k == "properties" else _inline(v, defs)
            for k, v in node.items()
            if k not in UNSUPPORTED
        }
    if isinstance(node, list):
        return [_inline(v, defs) for v in node]
    return node


def _close(node):
    if isinstance(node, dict):
        if node.get("type") == "object" and "properties" in node:
            node["additionalProperties"] = False
            node["required"] = list(node["properties"])
        for value in node.values():
            _close(value)
    elif isinstance(node, list):
        for value in node:
            _close(value)
    return node


def strict_schema(model: type[BaseModel]) -> dict:
    raw = model.model_json_schema()
    defs = raw.pop("$defs", {})
    return _close(_inline(raw, defs))
