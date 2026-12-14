# Write documentation users can act on

Start with the reader's task, prerequisites and expected result. Lead from the
collection's public entrypoints to installing, choosing, using and interpreting
a skill. Put exact options and schemas in reference pages. Explain evidence
and tradeoffs where readers need to make a decision. Link contributor setup,
execution policy and release steps from user pages. [Contribution guide](../CONTRIBUTING.md) · [Development setup](development.md) · [Diátaxis](https://diataxis.fr/start-here/) · [Audience guidance](https://developers.google.com/tech-writing/one/audience)

## Document callable contracts

Open a public function or method docstring with a short action summary. When
callers need a fuller contract, use the same section order and underline the
headings with hyphens.

- **Parameters** lists the arguments in signature order and explains their
  units, accepted values, defaults and required input state.
- **Returns** describes the result's shape and meaning. Use **Yields** for
  a generator's item contract.
- **Raises** lists exceptions callers can handle and the conditions that
  trigger them.
- **Notes** describes relevant side effects, ownership, cleanup or ordering
  when those details need a separate explanation.

Use the signature for types and the docstring for caller-visible behavior. Use a short
summary for a helper that has no additional caller constraints. Explain
runtime behavior at the point where a caller observes it. [PEP 257](https://peps.python.org/pep-0257/) · [numpydoc format](https://numpydoc.readthedocs.io/en/latest/format.html)

For a command entry point, document how it handles `argv=None`, what it writes
or prints, and what its returned status means. List the command parser's return
value in its own docstring. Compare the command's help and argument-error paths with the
previous revision when updating docstrings. Keep a maintained script and its
bundled copy byte-identical where the package's tests require it.
[Argument parsing](https://docs.python.org/3/library/argparse.html)

Get the current committed Python callable counts and review queue from the
collection checkout.

```sh
python tools/report_code_review_coverage.py --callable-contracts --summary
python tools/report_code_review_coverage.py --callable-contracts
```

The summary counts callable docstrings, parameter headings, and return or yield
headings in tooling and benchmark graders. The second command also lists
`main` and `build_parser` functions with missing applicable sections. Use the
list to choose code to read and test. [Python AST reference](https://docs.python.org/3/library/ast.html)

## Find unreviewed source ranges

Choose an exact commit and a repository-relative path. Start with a
small directory or a single file. The report lists each committed Git blob and
SHA-256 and shows which inclusive line ranges still lack matching review evidence.

```sh
revision=$(git rev-parse HEAD)
python tools/report_code_review_coverage.py --revision "$revision" --review-gaps tools --limit 3
python tools/report_code_review_coverage.py --revision "$revision" --review-gaps AGENTS.md --include-other-text
```

The default checks source and build configuration. Use `--include-other-text`
for instructions, skill guides, and other tracked UTF-8 files. If `next_after`
contains a path, pass it with `--after` using the same revision, path and text
option. An empty file list means this page has no uncovered lines in the chosen
scope. The separate `--reviewed --summary` report counts all matching review
receipts, including prose that those receipts cover. Both reports load
qualification data through one Git object reader and verify the exact committed
digests. The measured current and historical controls kept the same report bytes.
[Git tree format](https://git-scm.com/docs/git-ls-tree) · [Git batch protocol](https://git-scm.com/docs/git-cat-file) · [Review method](skill-improvement-method.md)

## Verify instructions before publication

1. Read the implementation and its normal callers. Confirm option names,
   defaults, units, output locations, exit status and failure cleanup.
2. Exercise complete examples at the supported entry point. Record the
   exact source and runtime when a result depends on them. Link retained
   component evidence from the guide.
3. Keep the current readiness page current and add milestone results to the
   development history. Preserve benchmark inputs, historic outcomes,
   licenses and evidence hashes. Regenerate catalog pages through their
   generator. [Development status](development-status.md) · [Development history](development-history.md)
4. Check whether a cited script is part of a recorded qualification. Verify
   the recorded file hashes before changing archived reproducers. Document the
   environment that actually ran the example, including dependencies needed
   before command parsing. [Example qualification](../artifacts/research/2026-11-02/simpo-postrun-comparison/qualification.json)
5. Label planned checks, component qualification and counted model results
   by their actual scope. Report what the evidence measures. [Improvement plan](improvement-plan.md)

The retained Markdown link report uses canonical UTF-8 bytes with LF line
endings. Run `python tools/report_local_markdown_link_failures.py --check` to
compare it with the output generated from recorded runtime artifacts. A stale
report identifies the first differing byte. Run the same command without
`--check` to regenerate the report, or use `--stdout` to print without writing.
Select only one of `--check` and `--stdout` per invocation.
[Retained link report](local-markdown-link-failures.md)

## Reviewed public documentation patterns

| Project | User entrypoint | Contributor and evidence placement |
| --- | --- | --- |
| Ruff | Installation, usage and configuration examples | Separate contribution guide with explicit CI validation jobs. [Pinned README](https://github.com/astral-sh/ruff/blob/e139fbd6e8ddd5a1653d2f2c15c1123c090a3456/README.md) · [Docs](https://docs.astral.sh/ruff/) |
| pytest | A small test and its failure output | Contribution and security files plus separate link and test workflows. [Pinned README](https://github.com/pytest-dev/pytest/blob/082ed70e314ee8e1ab117763d17fe801648f7508/README.rst) · [Docs](https://docs.pytest.org/en/stable/getting-started.html) |
| VS Code | Purpose, download and feedback routes | Separate build, development and CI instructions. [Pinned README](https://github.com/microsoft/vscode/blob/af3b54ddd0c4f81765fc218856e2e73491051092/README.md) · [Docs](https://code.visualstudio.com/docs) |
| Kubernetes | Supported ways to get started | Separate contribution and security routes. [Pinned README](https://github.com/kubernetes/kubernetes/blob/623dec64e7cffd0b273d9c0664a611de433b8f10/README.md) · [Docs](https://kubernetes.io/docs/home/) |
| Agent Skills | Format, discovery, activation and getting started | Concrete contribution and evidence rules. [Pinned README](https://github.com/agentskills/agentskills/blob/69ef37e9424c0a7ea9dd2293b559e43ec8176379/README.md) |
| Anthropic skills | Skill purpose, sets and client-specific use | Labeled demonstration scope, behavior and licenses. [Pinned README](https://github.com/anthropics/skills/blob/dbd4588f9e1033efb41dad4bef2f7947c8993d44/README.md) |

The survey covers the sampled README entrypoints and selected workflow and
policy properties. Popularity informed the project sample. Coverage guidance
uses Codecov's published OIDC and YAML contracts, and the read-only FlitzZip
sample supplies a badge and measured-report pattern. [Survey record](../artifacts/research/documentation/enterprise-survey.json) · [Codecov OIDC](https://github.com/codecov/codecov-action/blob/303a32d7a59b442fa8d48b6a1cc6825c09c847a5/README.md#using-oidc) · [Codecov YAML](https://docs.codecov.com/docs/codecov-yaml)
