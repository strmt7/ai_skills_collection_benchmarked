"""Apply a flat JSON patch with camelCase keys to an inclusive index interval."""

import json
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, field_validator, model_validator, with_config
from pydantic.alias_generators import to_camel
from typing_extensions import TypedDict

# Keep adjacent indexes distinct in clients that decode JSON numbers as binary64.
Index = Annotated[int, Field(ge=0, le=2**53 - 1)]
POLICY = ConfigDict(alias_generator=to_camel, strict=True, extra="forbid")


class Bounds(BaseModel):
    model_config = ConfigDict(
        **POLICY,
        frozen=True,
        serialize_by_alias=True,
        json_schema_serialization_defaults_required=True,
    )

    first_index: Index
    last_index: Index
    label: str | None
    enabled: bool = True

    @property
    def model_fields_set(self) -> set[str]:
        """Return a selection callers can edit without changing sparse storage."""
        return super().model_fields_set.copy()

    @field_validator("label")
    @classmethod
    def check_label(cls, value: str | None) -> str | None:
        """Validate stored text for both decoded mappings and raw JSON updates."""
        if value is not None:
            value.encode("utf-8")
        return value

    @model_validator(mode="after")
    def check_order(self) -> Self:
        if self.first_index > self.last_index:
            raise ValueError("firstIndex must not exceed lastIndex")
        return self


@with_config(POLICY)
class Changes(TypedDict, total=False):
    first_index: Index
    last_index: Index
    label: str | None
    enabled: bool


PATCH = TypeAdapter(Changes)


def apply_patch(current: Bounds, payload: object) -> Bounds:
    """Replace supplied fields and validate the resulting interval before storing it."""
    changes = PATCH.validate_python(payload, by_alias=True, by_name=False)
    # Keep an omitted static default implicit until a caller supplies it.
    merged = current.model_dump(by_alias=False, exclude_unset=True) | changes
    return Bounds.model_validate(merged, by_alias=False, by_name=True)


def unique_fields(pairs: list[tuple[str, object]]) -> dict[str, object]:
    """Check decoded names while duplicate members are still visible."""
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("Repeated JSON field")
    return fields


def decode_document(document: bytes) -> object:
    """Preserve duplicate names until checked on both read paths."""
    return json.loads(document, object_pairs_hook=unique_fields)


def load_json(document: bytes) -> Bounds:
    """Read a complete interval using the public field names."""
    return Bounds.model_validate(decode_document(document), by_alias=True, by_name=False)


def apply_json(current: Bounds, document: bytes) -> Bounds:
    """Validate a partial update and return a new interval."""
    return apply_patch(current, decode_document(document))


def replacement_json(current: Bounds, document: bytes) -> bytes | None:
    """Prepare a sparse replacement. Invalid updates raise before the no-op check."""
    updated = apply_json(current, document)
    # Equal scalar values can differ in whether a default was explicitly supplied.
    if updated == current and updated.model_fields_set == current.model_fields_set:
        return None
    return updated.model_dump_json(exclude_unset=True).encode("utf-8")


if __name__ == "__main__":
    original = load_json(b'{"firstIndex":2,"lastIndex":5,"label":"sample"}')
    updated = apply_json(original, b'{"firstIndex": 0, "label": null}')
    print(updated.model_dump_json())
