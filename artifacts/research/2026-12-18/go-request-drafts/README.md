# Keep rejected JSON out of application state

The Go decoder can fill a field before returning a type error. An endpoint
that decodes straight into a stored record also exposes the first object
before checking for a second value or a malformed tail. All three cases
changed the destination in the control. This is documented behavior for
[type mismatches](https://pkg.go.dev/encoding/json#Unmarshal).

The maintained API design example now creates a fresh draft. The test
extracts the example from the skill and compiles it alongside the existing
decoder. Ten rejected requests returned an error and no draft. The byte
limit error retained its type. Two valid requests preserved the exact
title and page count. See [the recorded cases](results.json).

From the repository root, pass the path to a local Go executable.

```text
python artifacts/research/2026-12-18/go-request-drafts/check.py included/improved/skills/api-design-current <go-executable>
```

The check uses standard library packages and disables module downloads.
It runs in a temporary directory with the local Go build cache. This is a
component check for create requests. It does not exercise a database,
framework, partial update protocol or model performance.
