"""Minimal stdlib JSON-Schema validator for ``required``/``type``/``const``.

The existing evaluators bundle their own JSON schemas under ``evaluators/``.
Adding a hard dependency on ``jsonschema`` would change the install surface,
so this module implements the tiny subset the schemas actually use:

* ``type``                (``object``, ``array``, ``string``, ``number``,
  ``integer``, ``boolean``, ``null``)
* ``required`` fields on objects
* ``properties`` with recursive validation
* ``items`` and ``minItems`` on arrays
* ``const``
* ``additionalProperties`` honoured only in the ``False`` case

Unsupported keywords and non-string type declarations are ignored. Other
supported rules in the same schema still apply. The goal is not to replace ``jsonschema``; it is to give
Batch-C tools a deterministic offline structural check.
"""

from __future__ import annotations

from typing import Any


class SchemaError(ValueError):
    """Raised when a JSON document fails the supported-schema subset."""


_TYPE_MAP: dict[str, tuple[type, ...]] = {
    "object": (dict,),
    "array": (list,),
    "string": (str,),
    "integer": (int,),
    "number": (int, float),
    "boolean": (bool,),
    "null": (type(None),),
}


def _json_equal(left: Any, right: Any) -> bool:
    """Compare decoded JSON values without conflating booleans and numbers."""
    if isinstance(left, bool) or isinstance(right, bool):
        return type(left) is type(right) and left == right
    if isinstance(left, list) and isinstance(right, list):
        return len(left) == len(right) and all(_json_equal(a, b) for a, b in zip(left, right, strict=True))
    if isinstance(left, dict) and isinstance(right, dict):
        return left.keys() == right.keys() and all(_json_equal(left[key], right[key]) for key in left)
    return bool(left == right)


def _validate(instance: Any, schema: Any, path: str) -> list[str]:
    errors: list[str] = []
    if not isinstance(schema, dict):
        return errors
    expected_type = schema.get("type")
    if isinstance(expected_type, str) and expected_type in _TYPE_MAP:
        types = _TYPE_MAP[expected_type]
        # bool is a subclass of int; reject it where ``number``/``integer`` is expected
        if expected_type in {"integer", "number"} and isinstance(instance, bool):
            errors.append(f"{path or '<root>'}: expected {expected_type}, got boolean")
        elif not isinstance(instance, types):
            errors.append(f"{path or '<root>'}: expected {expected_type}, got {type(instance).__name__}")
            return errors
    if "const" in schema and not _json_equal(instance, schema["const"]):
        errors.append(f"{path or '<root>'}: expected const {schema['const']!r}, got {instance!r}")
    if isinstance(instance, dict):
        for key in schema.get("required", []):
            if key not in instance:
                errors.append(f"{path or '<root>'}: required property '{key}' is missing")
        properties = schema.get("properties", {})
        for key, sub_schema in properties.items():
            if key in instance:
                errors.extend(_validate(instance[key], sub_schema, f"{path}.{key}" if path else key))
        if schema.get("additionalProperties") is False:
            allowed = set(properties)
            for key in instance:
                if key not in allowed:
                    errors.append(f"{path or '<root>'}: additional property '{key}' not permitted")
    if isinstance(instance, list):
        min_items = schema.get("minItems")
        if isinstance(min_items, int) and len(instance) < min_items:
            errors.append(f"{path or '<root>'}: expected at least {min_items} items, got {len(instance)}")
        items_schema = schema.get("items")
        if items_schema is not None:
            for idx, item in enumerate(instance):
                errors.extend(_validate(item, items_schema, f"{path}[{idx}]"))
    return errors


def validate_against_schema(instance: Any, schema: dict[str, Any]) -> list[str]:
    """Validate decoded JSON against the supported offline schema subset.

    Parameters
    ----------
    instance : Any
        Decoded JSON value to inspect.
    schema : dict[str, Any]
        Schema using the documented supported keywords. Unsupported keywords
        do not disable supported constraints.

    Returns
    -------
    list[str]
        Sorted unique human-readable errors. An empty list means the supported
        constraints passed.
    """

    return sorted(set(_validate(instance, schema, "")))
