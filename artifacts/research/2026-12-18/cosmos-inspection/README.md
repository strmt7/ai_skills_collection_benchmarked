# Cosmos DB container checks

The managed helper separates inspection from creation. Before this change
a read could succeed even when a caller supplied a different TTL or partition
path. All six creation options now fail with exit status 2 in inspection mode
before the helper opens a client. Valid inspection reads existing properties.
Creation can create both a database and a container.

## Reproduce locally

From the repository root, run `python -m pytest -q tests/test_azure_cosmos_overlay.py`.
For the SDK comparison use a fresh Python 3.14 environment with the
[locked transport dependencies](requirements.txt). Install them with
`python -m pip install --require-hashes --only-binary=:all: -r artifacts/research/2026-12-18/cosmos-inspection/requirements.txt`.
Place the three SDK wheels from the [recorded URLs](wheels.json) in a
separate folder. Pass the folder path as the first argument and run each
version in a fresh process.

```text
python -I -B artifacts/research/2026-12-18/cosmos-inspection/compare.py WHEELS 4.17.1
python -I -B artifacts/research/2026-12-18/cosmos-inspection/compare.py WHEELS 4.17.2
```

The comparison verifies wheel digests, loads the selected wheels and runs
the [earlier local transport](../../2026-12-02/azure-cosmos-container-review/reproduce.py).
Both SDKs returned the [same eight-case result](observed.json), including
17 transport requests and successful cleanup. These controls cover client
serialization and helper behavior. They do not test Azure authentication,
service limits, billing, throughput provisioning or model performance.

## Review boundary

The locked helper fails Python syntax parsing at line 68. The maintained
package preserves the original and supplies a separate working helper.
The [upstream comparison](upstream.json) found a changed entrypoint and
two missing paths at the newer revision. Both retained references match
the locked files after newline normalization. The old acceptance examples
and wider query and partitioning guidance still need a separate technical
review. Keep the upstream pin unchanged pending that review.
