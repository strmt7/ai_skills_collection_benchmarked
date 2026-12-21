# Verify the books API against its served OpenAPI document

The earlier POST returned 409 on a duplicate ID. GET, PATCH and DELETE
returned 404 on an absent book. All four responses were missing from
the served schema. The 400 and 415 descriptions omitted the JSON body.
The maintained app now declares a string detail for application errors
and preserves FastAPI's validation error schema.

In a fresh environment on Python 3.11 through 3.14, run from the checkout root.

```text
python -m pip install --only-binary=:all: --require-hashes -r artifacts/research/2026-12-18/book-responses/requirements.lock
python -m pip check
python -I -B artifacts/research/2026-12-18/book-responses/check_responses.py included/improved/skills/fastapi-router-contracts/examples/books.py
```

Compare the emitted list to `checks` in [observed.json](observed.json).
The script exercises a local TestClient and resolves response references
from that app's OpenAPI document. It checks status, media type, selected
body fields, the absence of a 204 body and the data visible after rejected
writes. The checks cover this example. They are not a full OpenAPI validator,
a database concurrency test or a model evaluation.
