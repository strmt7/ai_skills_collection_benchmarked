# GitLab native build inputs

Recreate the Ubuntu build context and Rust archive set for the pinned
GitLab CI Patterns benchmark. The lock includes 80 Ubuntu packages and
213 Rust crates. The preparation command verifies their sizes and SHA-256
digests before publishing the complete input directory.

From the collection root, use Python 3.11 or newer and a new scratch path.

```powershell
python artifacts/research/2026-12-13/gitlab-offline-inputs/prepare.py --output .venv/gitlab-native-inputs
```

The command acquires about 448 MB of archives from the dated Ubuntu snapshot
and crates.io. It writes the Docker build context to `inputs/context/`,
the Rust archives to `inputs/crates/`, and an inventory to `inputs/receipt.json`.
Use a fresh output directory for each attempt.

With the pinned base image available in a Linux x86-64 Docker engine, build
the context with the package-install step offline.

```powershell
docker pull --platform linux/amd64 docker.io/zhangyiiiiii/swe-skills-bench-ruby@sha256:fa5497839a3891571a70a5b8eb22ce510bf1932d801a4086fef78eb02c4406f5
docker buildx build --platform linux/amd64 --network=none --pull=false --load .venv/gitlab-native-inputs/inputs/context
```

The recipe checks the original Ubuntu package-state digest and each local
package before installation. It produces a derived toolchain image. Keep the
actual image identity with each subsequent control run. Ubuntu publishes the
dated package inputs through its snapshot service, and Cargo accepts a local
directory source for verified registry crates.
[Ubuntu Snapshot Service](https://snapshot.ubuntu.com/) · [Cargo source replacement](https://doc.rust-lang.org/cargo/reference/source-replacement.html)

The project tree, original evaluator, Ruby builder release and frozen Ruby gem
set are recorded in the existing intake evidence. [GitLab intake](../gitlab-streamed-intake/controls.json) · [Native build controls](controls.json) · [Controller setup](../../../../docs/native-benchmark-controller.md#gitlab-source-and-dependency-intake)

