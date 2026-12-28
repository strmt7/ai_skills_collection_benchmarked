---
name: fastapi-router-contracts
description: Implement or diagnose FastAPI APIRouter endpoints when mounted paths, PATCH behavior, response schemas or HTTP status codes disagree with clients. Use for request and response tests with TestClient and OpenAPI. Excludes deployment and database provisioning.
compatibility: Read the mounted application and client tests. Adding cases requires permission to write tests. Run requests only against an isolated test app with disposable state.
license: MIT
---

# Check a FastAPI router through the application

Start with one client request. Find the application factory, each `include_router` call, the route decorator and the service operation. Write down the effective method and path, request shape, status, response fields and resulting stored state. Preserve the existing versioning and error conventions.

## Choose the check

- **Trace a route** (`trace-route`). Compare a client test with the
  mounted application. Follow one request from registration through the
  handler to response serialization. Identify the first boundary where
  the client's expectation and the implementation differ.
- **Test the endpoint** (`test-endpoint`). If you may write tests, pair a
  successful request with one that changes a single input. Use the same
  application factory and dependency overrides. Check both the response
  and what a later read observes. Restore overrides after the case.
- **Verify the endpoint** (`verify-endpoint`). Run the project tests on
  an isolated application with disposable state. Check which handler ran
  when several routes can return the same status. A direct handler call
  cannot establish route selection or the public response encoding.

With read access alone, report the predicted boundary and the request
that would distinguish the alternatives. Label unexecuted tests clearly.

## Check the document before validation

Check the client's Content-Type against the route's published request types. A JSON decoder can accept several formats with incompatible update rules. In this example, `{"note": null}` leaves the key present with a null value. In [JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396.html) it removes the member. JSON Patch uses a sequence of operations.

Send raw bytes when testing repeated names. A dictionary cannot represent both occurrences. For example, a decoder might reduce `{"stars":9,"stars":1}` to one valid value before a model sees it. Decide how the API handles repeats, including names that become equal after unescaping. [RFC 8259](https://www.rfc-editor.org/rfc/rfc8259.html#section-4) recommends unique names. This example rejects repeats on creation and update.

Test nonfinite numbers too. Some decoders accept `NaN` or convert a large exponent to infinity. A validation error containing those values can itself fail JSON serialization. The books route rejects them while decoding, before touching the shelf. The example returns 422 for malformed JSON and ordinary field errors.

Check that decoded strings can reach the response encoder before committing a write. Python's JSON decoder can return an unpaired surrogate from `"\ud800"`. A response can then fail after the database has already changed. Check keys and nested values too, since validation errors can echo them. Exercise the real HTTP encoder and read the record again after rejection. A valid escaped pair must round-trip without replacement.

For an existing API, preserve every supported format. Compare each write operation with its own OpenAPI request body. A framework may decode a `+json` type that the operation never advertised. Test identical bytes with different media types, missing and repeated headers, then read the record again. Include malformed bytes with an unsupported type to check which error wins.

The books example requires one `Content-Type: application/json` header on both POST and PATCH. It accepts media type parameters. A missing, repeated or unsupported type returns 415 before decoding. Verify that a rejected create leaves no record and a rejected update leaves both the stored values and revision unchanged.

Test the wire encoding separately. Python's `json.loads(bytes)` can detect
UTF-16 and UTF-32 even under a UTF-8 header. The example decodes UTF-8 first,
tolerates a leading UTF-8 signature and ignores media type parameters when
choosing the decoder. Invalid UTF-8 returns 400. Valid UTF-8 containing
malformed JSON follows the framework's 422 path. Send non-ASCII text as
literal bytes too. A client that escapes every character can hide a mismatch.

Use the ID returned by creation to build the next request, including the
client's normal JSON decoding step. A rounded ID can fetch the wrong book.
The example accepts signed IDs from `-(2**53 - 1)` to `2**53 - 1` so clients
using JavaScript `Number` preserve every digit. Check both endpoints and
the first rejected values in request, response and path schemas. For a
wider ID space, consider decimal strings and plan compatibility for existing
clients before changing their contract.

Test the spelling of an ID before converting the path parameter to an
integer. Some parsers accept `1_0` as `10` or `1.0` as `1`. With both
records present, a malformed DELETE can remove a real record. The example
uses the decimal form of the returned ID after URL decoding. It accepts
`0` and `-10` and rejects `-0`, `+1`, leading zeros and whitespace with 422.
All three item routes share this rule. The integer range check still
applies after parsing.

For an existing API, first check whether clients depend on alternate
spellings. Keep opaque identifiers as strings when leading zeros carry
meaning. For each rejected write, verify the original record and revision
as well as the response.

## Connect the route to the operation

- Apply each prefix once. Check route order if a fixed path such as `/books/latest` could match a parameter. Exercise the mounted app, including dependencies and lifespan.
- Use `async def` for awaitable calls. A synchronous handler can use FastAPI's worker pool for blocking calls. Moving blocking I/O into a helper called directly from an async handler still blocks the event loop.
- Separate writable input from the public response. A return annotation can define the response schema. Use an explicit `response_model` when the service returns a wider record. Returning a raw `Response` puts serialization in your hands.
- For a partial update, extract supplied fields with `model_dump(exclude_unset=True)`. Keep explicit resets and validate the combined state before persistence. Define what an empty update does. Map a known domain rejection to the application's documented error. Preserve unexpected service errors for diagnosis.
- Base success on the actual write result. A preliminary read cannot prove a later conditional update or delete succeeded. Test a conflict and a missing record. Check rollback and read back state through a separate request.

## Prove the public contract

Run [the local books app](examples/books.py) with `python -I -B examples/books.py` from this directory. Tested with Python 3.11â€“3.14, FastAPI 0.168.3, Pydantic 2.14.4 and httpx2 2.18.1. It opens no listening socket. Its per-app shelf and lock only coordinate threads within one process.

Use `with TestClient(create_app()) as client` to exercise startup and shutdown. For the example, verify the following sequence. Adapt the expectations to the target API before changing its implementation.

| Request | Expected observation |
| --- | --- |
| Create a book twice | 201 then 409. The first title survives. |
| Repeat a rating key or send a nonfinite number in raw JSON | 400. A fresh GET shows the prior values. |
| PATCH a rating to zero | 200. A fresh GET shows zero and the original title. |
| Send an invalid rating with a valid note | 422. Neither value changes. |
| Clear a note using ordinary JSON | 200. The response and fresh GET both include `"note": null`. |
| Send those same bytes as Merge Patch | 415. A fresh GET shows the previous note. |
| DELETE twice | Empty 204 body then 404. |

Fetch the mounted app's OpenAPI document. Match each request to its path template and method, then find the observed status, media type and schema. Resolve local references before comparing fields. Check that the internal revision stays private and that a 204 declares no body.

Document application errors in the route's `responses`. Raising `HTTPException` alone does not publish the contract. In this example 400, 404, 409 and 415 carry a string `detail`. The books router declares a 422 response with a list of field errors. Additional response models document the shape but do not validate the exception handler's output. Exercise both paths through the client.

## Check what rejected requests reveal

Send a synthetic marker as an invalid value, an unexpected key and a path parameter. Also omit a required field while the marker appears elsewhere in the document. Inspect the response bytes. A field error may include the whole input, and even a location can repeat an unknown key.

The books router returns only declared locations, error codes and fixed messages. For example, an invalid rating points to `["body", "stars"]`. An unknown key points to `["body"]`. Check the 422 schema for every operation and confirm unrelated routes keep their error contract. In an existing API, coordinate changes to public error fields with clients. Check logging separately.

Report a minimal reproduction with synthetic values, the observed result after repair and any persistence or concurrency paths still untested.

See [FastAPI partial updates](https://fastapi.tiangolo.com/tutorial/body-updates/) for supplied-field extraction.
