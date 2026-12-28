---
name: api-design-current
description: Design or review HTTP API contracts, request validation, authorization scope, pagination, retries and compatibility. Use for endpoint changes and API reviews; preserve the application's actual framework and client contracts.
license: MIT
---

# API contracts

## Compare supplied contracts (`compare-contracts`)

Use the old and proposed definitions. For each changed field, identify
who sends it and who reads it. Find an old request that the new server
would reject, or a new response that an old client could no longer read.
Check missing, null and unknown values separately.

For example, adding a required request field breaks callers that omit
it. Adding an optional response field depends on how existing clients
handle unknown fields. If their behavior is unspecified, report the
condition and the check that would settle it. Do not infer a deployed
failure from a schema alone.

With only the request, stop after the comparison. State which version
or definition is missing if you cannot compare both sides.

## Trace actual consumers (`trace-consumers`)

Read the relevant code and tests. Identify the caller, parser and
observable result. Report which path you traced. A test definition
cannot show that the tested version ran. Use the checks below to
review the design. Stop before editing or executing anything.

Start from the consumers, published schema, supported versions and failure
semantics. Keep existing names and response shapes unless the task authorizes a
compatibility change. Plural paths, envelopes and URL versioning are conventions,
not reasons to break a working client. Additive fields can also break strict
consumers; check their actual contracts.

- Distinguish malformed JSON, schema-invalid input, authentication, authorization,
  domain conflicts and unexpected failures. Choose documented status codes and
  stable public error codes. A body field does not override the HTTP status.
  A 401 response needs an applicable `WWW-Authenticate` challenge.
- Use the framework's request parser and enforce accepted media types, byte
  limits and deadlines at the ingress boundary. Consume the body once. Validate
  syntax and domain shape before effects. Preserve cancellation and unexpected
  infrastructure errors instead of turning all parser failures into bad input.
- Authenticate with a maintained verifier configured for the required issuer,
  audience and algorithms. Validate the resulting claims. Type assertions do not
  establish trust. Authorize each operation and object within the authenticated
  account/tenant; a role check alone does not establish ownership.
- Define replay safety before retrying. POST is not automatically safe to repeat.
  Durable idempotency requires an atomic, scoped server contract covering payload
  conflicts, concurrent attempts, retention and partial failure. A process-local
  map is not a durable cross-instance guarantee.
- Give pagination a stable total order. Use an immutable unique tie-breaker when
  sort values can tie. Match the cursor predicate to the full order, including
  sort directions and null placement. Bind each cursor to the filter, sort, and
  access scope. Define what concurrent inserts, deletes, and sort-key updates
  can do to traversal. Choose a snapshot when the contract requires one result
  set across pages. Bound page size and query cost.
- Define public response fields explicitly. Keep internal diagnostics and
  credentials out of errors, URLs, examples and logs. Use placeholders that do not
  resemble provider credentials.
- Separate HTTP caching from application caching. Review authorization scope,
  `Cache-Control` and representation selection with `Vary`. Cache invalidation
  on one request path does not prove global consistency. Choose a documented
  staleness and cache-failure policy for the actual data.

For a small Web Request/Zod parsing example, read
[request-json.ts](references/request-json.ts). It returns a discriminated result
and distinguishes JSON syntax errors from schema failures. It assumes an already
bounded, JSON-only ingress; it is not a server, authentication layer or universal
error handler. Adapt its 400/422 choice to the established application contract.

In Go, [DecodeJSON](references/decode-json.go) bounds the body and checks
for EOF after one value. A type error can leave some fields populated.
A second document or an over-budget tail can fail after the first value
has decoded. Never pass a live record or a shallow copy with shared maps
or slices as the destination. Decode into a fresh request type, validate
it, then apply the accepted fields in one write.

This helper for create requests uses the same package and imports `errors`,
`net/http` and `strings`. Decoding through `&draft` keeps top-level
`null` distinguishable from a record. The example requires a nonblank
title and a positive page count.

```go
type CreateBook struct {
	Title string
	Pages int
}

func readBook(w http.ResponseWriter, r *http.Request, limit int64) (*CreateBook, error) {
	var draft *CreateBook
	if err := DecodeJSON(w, r, &draft, limit); err != nil {
		return nil, err
	}
	if draft == nil || strings.TrimSpace(draft.Title) == "" || draft.Pages < 1 {
		return nil, errors.New("invalid book")
	}
	return draft, nil
}
```

Keep the original decoding error so the HTTP layer can recognize
`*http.MaxBytesError`. The server closes the body. Choose unknown-field,
case and duplicate-name policies separately. For partial updates, track
field presence before merging with stored values. Test a valid object
followed by another value or excess whitespace and verify that storage
is unchanged.

## Verify compatibility (`verify-compatibility`)

Run the existing checks against the supported implementations when
permitted. Record the client and server versions and distinguish missing
coverage from an observed failure. Creating tests or changing code
requires separate permission.

Verify ordinary success as well as malformed input, authorization boundaries,
duplicate or replayed operations, and failure responses relevant to the change.
For pagination, seed ties across a page boundary and traverse every page. Compare
the exact ordered IDs under different query plans or physical row orders.
Exercise concurrent changes against the declared consistency guarantee.
Generate HTTP dates through the platform formatter and verify the resulting
header when changing deprecation behavior. Run the actual supported framework
when claiming framework readiness.
Selected component controls do not establish whole-skill or agent superiority.
