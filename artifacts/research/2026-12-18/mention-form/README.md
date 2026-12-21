# Does the same skill reach the client request?

On this Windows worker, Codex CLI 0.178.0 included the FastAPI entrypoint
when installed alone and omitted it in the larger direct installation.
Both mention forms produced the same result. Keep the 0.177.4 pin while
investigating the installation difference.

## Observations

Each cell counts paired checks where the enabled request added the exact
installed wrapper and the disabled request preserved the startup baseline.
The [recorded observations](controls.json) include failures.

| Client | Installed package | Name | Linked path |
| --- | --- | --- | --- |
| 0.178.0 | 40 guides, direct | 0/2 | 0/2 |
| 0.178.0 | One guide, direct | 2/2 | 2/2 |
| 0.177.4 | 40 guides, direct | 2/2 | 2/2 |
| 0.178.0 | 40 guides, library wrapper only | 1/1 | 1/1 |

In all four failures the enabled and disabled requests had the same
seven messages. Discovery selected the intended entrypoint, yet the
request contained no matching wrapper. Each direct package used the same
633-byte `fastapi-router-contracts` entrypoint and the same guide resources.
The three mandatory development skills were present in every layout.

In an additional isolated control (`padded`), the one-guide package used
the other 39 direct names as extra disable rules whenever the original
disable list was nonempty. Both name checks passed. The experiment changed
only a disposable copy of the RPC helper. Its digest is recorded separately.
Longer name lists alone did not reproduce the omission here.

## How to repeat the comparison

1. Export the same maintained selection with and without the other 39 IDs.
   Verify the wrapper and resource bytes against both manifests. Record the
   package digests. The evidence represents local candidate tree
   `99f4e0b06925d7952ce7b527a05fd4da67ae5cfd` for package inputs.
2. Follow the anonymous Windows context procedure in
   `docs/native-benchmark-controller.md` for each admitted client.
   Use `tools/qualify_package_activation.py --qualification OUTPUT --archive ZIP --name fastapi-router-contracts --json`.
   Use a new installation for every pair. In order, test the default,
   `--linked --order enabled-first`, `--linked`, then `--order enabled-first`.
   Keep each result even if the command exits unsuccessfully.
3. For the library use `--name skill-library`, first with
   `--order enabled-first` and then with `--linked`. Check the wrapper only.
   These controls cannot establish whether the agent subsequently opens
   the intended guide.

[Explicit invocation](https://learn.chatgpt.com/docs/build-skills) is
distinct from automatic selection. The linked diagnostic exercises the
client's [mention parser](https://github.com/openai/codex/blob/1009efd55b938f3e7c7e04d2ca19e4e54b2d389d/codex-rs/skills/src/mentions.rs)
and [path selection](https://github.com/openai/codex/blob/1009efd55b938f3e7c7e04d2ca19e4e54b2d389d/codex-rs/ext/skills/src/selection.rs).
Those two files had identical Git blobs across the two client revisions.
Other code differed. This comparison does not locate the cause.

## Limits

The experiments ran sequentially on a shared host with outside user skills.
The package contents, installation paths, instruction manifests and
execution times varied. No general limit on package size follows from these
checks. Repeat on a clean worker and vary the co-installed guides before
attributing the result to their number. A scripted responder handled every
request. There was no model inference, task score or independent trial.
