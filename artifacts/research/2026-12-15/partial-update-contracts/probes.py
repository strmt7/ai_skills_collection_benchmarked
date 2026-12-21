"""Independent experiments on validation behavior and real ASGI dispatch."""

import json
import warnings
from threading import get_ident

from fastapi import APIRouter, FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field, PydanticUserError, ValidationError, model_validator


def invalid(make):
    try:
        make()
    except ValidationError as error:
        return error.errors()[0]["type"]
    raise AssertionError("Invalid input accepted")


class FieldRules(BaseModel):
    category: str = Field(min_length=1)
    summary: str | None
    size: int = 0


assert FieldRules.model_fields["category"].is_required()
assert FieldRules.model_fields["summary"].is_required()
assert invalid(lambda: FieldRules(category="x")) == "missing"
assert FieldRules(category="x", summary=None).summary is None
with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter("always")

    class Legacy(BaseModel):
        name: str

        class Config:
            populate_by_name = True

    assert any("deprecated" in str(issue.message).lower() for issue in caught)
try:

    class Storage(BaseModel):
        _partition_key: str = Field(...)
except PydanticUserError as err:
    assert "leading underscores" in str(err)
else:
    raise AssertionError("Unexpected underscore support")


class Interval(BaseModel):
    low: int
    high: int

    @model_validator(mode="after")
    def check_range(self):
        if self.low > self.high:
            raise ValueError("range")
        return self


current = Interval(low=2, high=7)
copy = current.model_copy(update={"high": 1})
assert copy.low > copy.high
assert invalid(lambda: Interval.model_validate(copy.model_dump())) == "value_error"


class Update(BaseModel):
    summary: str | None = None
    enabled: bool = True
    size: int = 0


sent = Update(summary=None, size=0)
assert sent.model_dump(exclude_none=True) == {"size": 0, "enabled": True}
assert sent.model_dump(exclude_defaults=True) == {}
assert sent.model_dump(exclude_unset=True) == {"summary": None, "size": 0}

router = APIRouter()


@router.get("/worker")
def synchronous() -> int:
    return get_ident()


@router.get("/loop")
async def asynchronous() -> int:
    return get_ident()


@router.patch("/items/{item_id}")
def update(item_id: int, patch: Update) -> FieldRules:
    return FieldRules(category=str(item_id), summary=patch.summary)


app = FastAPI()
app.include_router(router, prefix="/v1")
with TestClient(app) as c:
    assert c.get("/v1/worker").json() != c.get("/v1/loop").json()
    response = c.patch("/v1/items/3", json={"summary": None})
    assert response.status_code == 200 and response.json() == dict(category="3", summary=None, size=0)
    schema = app.openapi()["paths"]["/v1/items/{item_id}"]["patch"]["responses"]["200"]
    assert schema["content"]["application/json"]["schema"]["$ref"].endswith("/FieldRules")
print(
    json.dumps(
        dict(
            required_nullable=True,
            required_without_ellipsis=True,
            legacy_warning=True,
            leading_underscore_rejected=True,
            copy_invalid=copy.model_dump(),
            excluded_defaults=sent.model_dump(exclude_defaults=True),
            sent=sent.model_dump(exclude_unset=True),
            sync_worker_separate=True,
            inferred_response=200,
        )
    )
)
