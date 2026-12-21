# Check changelog ranges and documentation labels

The two commands in this study run locally. Neither requires a model. The changelog test reads this repository's actual Git objects. The index test reads rendered headings and link labels using a separate Markdown parser.

## What changed

The changelog guide now distinguishes partial history from a complete release. It explains how to break a long range at a known ancestor and check for reversions and merge resolution changes. [Git log](https://git-scm.com/docs/git-log) defines selection by reachability. A last displayed date does not identify a safe partition.

The index previously allowed literal names to be interpreted as HTML, character references, emphasis or code. In one example a reader displayed `List` instead of `List<T>`. The new formatter escapes syntax in titles and labels according to the [CommonMark backslash escape rules](https://spec.commonmark.org/0.31.2/#backslash-escapes). Expanded Markdown content retains its own formatting.

## Results and limitations

The first history check follows parent links in raw Git objects for a 16-commit range and compares subjects, links, topological order, inclusion and truncation. A separate range selected after freezing the package tests the partition rule against Git's revision listing. The prior collector passed both checks. No change to its code was necessary.

Four of seven display cases failed on the earlier library. The updated direct and library packages passed all seven, including links resolved at a root and a nested site, plus an expanded export check. These are local URL resolutions. They do not prove availability on a deployed site or interoperability with every documentation consumer.

[Results by interpreter](matrix.json) count repeated configurations separately. Each cell runs four test methods. The rendering cases are subtests. The same Markdown consumer reads output from every interpreter. An independent assessment of a written changelog and model-assisted documentation selection remains open.

## Reproduce

Use the complete repository history and the development environment with markdown-it-py 4.3.0. Run from the checkout root.

```sh
python -I -B artifacts/research/2026-12-17/wiki-output/check_wiki.py
```

Set `WIKI_SKILLS` to an extracted package's `included/improved/skills` directory and `WIKI_PYTHON` to the interpreter under test to reproduce an installed run. The parser runs in the test driver. The two installed tools use the Python standard library. The changelog collector and history checks also require Git.
