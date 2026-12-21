"""A local FastAPI example with an app-scoped, in-memory store. No server needed."""

import json
from collections.abc import Awaitable, Callable
from math import isfinite
from threading import Lock
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request, Response, status
from fastapi.routing import APIRoute
from pydantic import BaseModel, ConfigDict, Field

Stars = Annotated[int, Field(ge=0, le=5)]
MAX_SAFE_ID = 2**53 - 1
BookId = Annotated[int, Field(ge=-MAX_SAFE_ID, le=MAX_SAFE_ID)]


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
    """Require encodable text even in keys and values echoed by validation errors."""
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
            return await handle(request)

        return route


Library = Annotated[Shelf, Depends(get_shelf)]
router = APIRouter(prefix="/books", route_class=BookRoute)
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
def get_book(book_id: BookId, shelf: Library) -> StoredBook:
    with shelf.lock:
        return shelf.require(book_id)


@router.patch(
    "/{book_id}",
    response_model=BookView,
    responses={400: BAD_DOCUMENT, 404: NOT_FOUND, 415: UNSUPPORTED_MEDIA},
)
def rate_book(book_id: BookId, patch: RatingPatch, shelf: Library) -> StoredBook:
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
def delete_book(book_id: BookId, shelf: Library) -> Response:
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
