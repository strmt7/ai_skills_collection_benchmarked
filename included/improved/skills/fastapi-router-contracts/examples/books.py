"""A local FastAPI example with an app-scoped, in-memory store. No server needed."""

import json
import re
from collections.abc import Awaitable, Callable
from math import isfinite
from threading import Lock
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from pydantic import BaseModel, BeforeValidator, ConfigDict, Field
from pydantic_core import PydanticKnownError

Stars = Annotated[int, Field(ge=0, le=5)]
MAX_SAFE_ID = 2**53 - 1
BookId = Annotated[int, Field(ge=-MAX_SAFE_ID, le=MAX_SAFE_ID)]


def parse_book_id(value: object) -> str:
    """Accept only the decimal representation produced by str(book.id)."""
    if not isinstance(value, str) or not re.fullmatch(r"0|-?[1-9][0-9]*", value):
        raise PydanticKnownError("int_parsing")
    return value


PathBookId = Annotated[BookId, BeforeValidator(parse_book_id)]


class RatingPatch(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    stars: Stars = 0
    note: str | None = None


class NewBook(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    id: BookId
    title: str = Field(min_length=1)
    stars: Stars = 0
    note: str | None = None


class BookView(BaseModel):
    id: BookId
    title: str
    stars: Stars
    note: str | None


class BookError(BaseModel):
    detail: str


class BookFieldError(BaseModel):
    loc: list[str]
    type: str
    msg: str


class BookValidationError(BaseModel):
    detail: list[BookFieldError]


ERROR_MESSAGES = {
    "missing": "Field required",
    "json_invalid": "Malformed JSON",
    "extra_forbidden": "Unexpected field",
    "string_type": "Expected a string",
    "string_too_short": "String is too short",
    "int_type": "Expected an integer",
    "int_parsing": "Expected an integer",
    "greater_than_equal": "Value below minimum",
    "less_than_equal": "Value above maximum",
}


def validation_response(method: str, exc: RequestValidationError) -> JSONResponse:
    """Expose declared names and stable messages without reflecting submitted data."""
    fields = NewBook.model_fields if method == "POST" else RatingPatch.model_fields
    detail = []
    for error in exc.errors():
        location = error["loc"]
        if location[:2] == ("path", "book_id"):
            public = ["path", "book_id"]
        elif len(location) == 2 and location[0] == "body" and location[1] in fields:
            public = ["body", location[1]]
        else:
            public = ["body"]
        code = error["type"]
        message = ERROR_MESSAGES.get(code)
        if message is None:
            code, message = "invalid", "Invalid request"
        detail.append(BookFieldError(loc=public, type=code, msg=message))
    return JSONResponse(status_code=422, content=BookValidationError(detail=detail).model_dump())


class StoredBook(BookView):
    revision: int


class Shelf:
    """Each app owns its shelf. The lock covers one complete read or write."""

    def __init__(self) -> None:
        self.books: dict[int, StoredBook] = {}
        self.lock = Lock()

    def require(self, book_id: int) -> StoredBook:
        if book_id not in self.books:
            raise HTTPException(404, "Book not found")
        return self.books[book_id]


def get_shelf(request: Request) -> Shelf:
    return request.app.state.shelf


def unique_fields(pairs: list[tuple[str, object]]) -> dict[str, object]:
    """Check decoded names while duplicate members are still visible."""
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("Repeated JSON field")
    return fields


def finite_number(token: str) -> float:
    value = float(token)
    if not isfinite(value):
        raise ValueError("Number outside the supported range")
    return value


def check_text(value: object) -> None:
    """Require encodable text in keys and values before validation."""
    if isinstance(value, str):
        value.encode("utf-8")
    elif isinstance(value, dict):
        for key, item in value.items():
            key.encode("utf-8")
            check_text(item)
    elif isinstance(value, list):
        for item in value:
            check_text(item)


class BookRequest(Request):
    """Decode JSON once at the route boundary, before model validation."""

    async def json(self) -> object:
        body = await self.body()
        try:
            # Passing bytes to json.loads also admits UTF-16 and UTF-32.
            document = json.loads(
                body.decode("utf-8-sig"),
                object_pairs_hook=unique_fields,
                parse_float=finite_number,
                parse_constant=finite_number,
            )
            check_text(document)
            return document
        except json.JSONDecodeError:
            raise  # Keep FastAPI's normal syntax error response.
        except ValueError as exc:
            raise HTTPException(400, "Invalid JSON field, text or number") from exc


class BookRoute(APIRoute):
    """Enforce the published write format before FastAPI decodes the body."""

    def get_route_handler(self) -> Callable[[Request], Awaitable[Response]]:
        handle = super().get_route_handler()

        async def route(request: Request) -> Response:
            if request.method in {"POST", "PATCH"}:
                types = request.headers.getlist("content-type")
                if len(types) != 1 or types[0].partition(";")[0].strip().lower() != "application/json":
                    raise HTTPException(415, "Use application/json for book writes")
                request = BookRequest(request.scope, request.receive)
            try:
                return await handle(request)
            except RequestValidationError as exc:
                return validation_response(request.method, exc)

        return route


Library = Annotated[Shelf, Depends(get_shelf)]
router = APIRouter(prefix="/books", route_class=BookRoute, responses={422: {"model": BookValidationError}})
BAD_DOCUMENT = {"model": BookError, "description": "Repeated JSON field, invalid Unicode text or unsupported number"}
NOT_FOUND = {"model": BookError, "description": "Book not found"}
UNSUPPORTED_MEDIA = {"model": BookError, "description": "Book writes require application/json"}


@router.post(
    "",
    response_model=BookView,
    status_code=status.HTTP_201_CREATED,
    responses={
        400: BAD_DOCUMENT,
        409: {"model": BookError, "description": "Book already exists"},
        415: UNSUPPORTED_MEDIA,
    },
)
def add_book(book: NewBook, shelf: Library) -> StoredBook:
    with shelf.lock:
        if book.id in shelf.books:
            raise HTTPException(409, "Book already exists")
        stored = StoredBook(**book.model_dump(), revision=1)
        shelf.books[book.id] = stored
        return stored


@router.get("/{book_id}", response_model=BookView, responses={404: NOT_FOUND})
def get_book(book_id: PathBookId, shelf: Library) -> StoredBook:
    with shelf.lock:
        return shelf.require(book_id)


@router.patch(
    "/{book_id}",
    response_model=BookView,
    responses={400: BAD_DOCUMENT, 404: NOT_FOUND, 415: UNSUPPORTED_MEDIA},
)
def rate_book(book_id: PathBookId, patch: RatingPatch, shelf: Library) -> StoredBook:
    changes = patch.model_dump(exclude_unset=True)
    with shelf.lock:
        current = shelf.require(book_id)
        if not changes:
            return current
        merged = current.model_dump() | changes
        merged["revision"] += 1
        updated = StoredBook.model_validate(merged)
        shelf.books[book_id] = updated
        return updated


@router.delete("/{book_id}", status_code=status.HTTP_204_NO_CONTENT, responses={404: NOT_FOUND})
def delete_book(book_id: PathBookId, shelf: Library) -> Response:
    with shelf.lock:
        if shelf.books.pop(book_id, None) is None:
            raise HTTPException(404, "Book not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def create_app() -> FastAPI:
    app = FastAPI()
    app.state.shelf = Shelf()
    app.include_router(router, prefix="/v1")
    return app


if __name__ == "__main__":
    from fastapi.testclient import TestClient

    with TestClient(create_app()) as client:
        for response in (
            client.post("/v1/books", json={"id": 7, "title": "North", "stars": 3}),
            client.patch("/v1/books/7", json={"stars": 0}),
            client.delete("/v1/books/7"),
        ):
            response.raise_for_status()
            print(response.status_code, response.content)
