# Full pinned GitLab source handoff

The frozen GitLab source contains 65,786 Git blobs, 12,102 directories,
282 executable files and 12 symlinks. The Linux control projected 65,787
ordinary byte parts, sealed and restored the archive, and verified every
original Git mode and blob after rebuilding the native directory. Its
503,660,899 bytes fit the existing transport byte limits. The legacy and
version 2 file count limits rejected the full source. Version 3 admits the
required part count under an explicit 66,000-file declaration. [Controls](controls.json)

The public source archive contained all pinned paths. One archived email
fixture differed from the raw Git object. The control obtained the raw object
independently and used it for that fixture before reconstructing the root tree.
GitHub documents the stability of extracted commit archive contents and the
possibility of different compression settings over time. Git also documents
archive attributes that can change the exported contents. [GitHub archive documentation](https://docs.github.com/en/repositories/working-with-files/using-files/downloading-source-code-archives) · [Git archive attributes](https://git-scm.com/docs/gitattributes#_export_subst)

## Reproduce the transfer

1. Obtain the public tar archive for the pinned commit. Its recorded SHA-256
   is `29b78797724f9be191870498f78c122de9ec3d447e101e45eae17cf96602bfb0`.
   If GitHub recompresses it, record the newly observed digest and pass it
   with `--archive-sha256`. The resulting tree must match the pinned Git root
   regardless of the archive digest. [Commit archive](https://api.github.com/repos/gitlabhq/gitlabhq/tarball/d91b0b33f4c63b5f4b7307059a9b70d9b82a7b41)
2. Obtain the 16,137 raw bytes of the exact Git blob. The normal JSON API
   provides base64 content. Decode the content field to a local file and keep
   the original encoding and line endings. [Git blob](https://api.github.com/repos/gitlabhq/gitlabhq/git/blobs/0c5e2c439ae34fe05d529efc85e6cd4930f92e1b)
3. Choose an existing POSIX temporary directory with at least 1.43 GB of free
   storage after accounting for the retained inputs. Run the reproducer, then
   compare its capture, topology and handoff SHA-256 values with the receipt.
   [Reproducer](reproduce.py) · [Controls](controls.json)

```sh
python artifacts/research/2026-12-03/gitlab-source-handoff/reproduce.py \
  --archive pinned-gitlab.tar.gz --fixture-blob exact-fixture.blob \
  --temporary-root /path/to/temporary-space --output gitlab-handoff.json
```

This control exercises source transfer. The verified publisher layers ran
Ruby 3.2.3 and Bundler 2.4.20 offline. GitLab declares Ruby 3.3.10 and its
lockfile names Bundler 2.7.1. A separate offline build and YAML probe exercised
the project versions using the official Ruby archive and Bundler gem. The full
gem graph, Windows transfer, original evaluator and common admission remain open.
The separate Black control exercises a locally built formatter using pinned
source and a hashed wheel graph. It leaves the original Mypy and nested Pytest
stages open. [Publisher follow-through](../../../../docs/development-status.md#publisher-cohort-follow-through)
