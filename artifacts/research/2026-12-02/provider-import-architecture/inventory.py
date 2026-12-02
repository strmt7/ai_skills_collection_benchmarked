"""Map local tool imports from an exact Git source snapshot."""

import argparse
import ast
import json
import subprocess
from pathlib import PurePosixPath


def git(*arguments):
    return subprocess.check_output(["git", *arguments], timeout=30)


def read_modules(revision):
    records = []
    for record in git("ls-tree", "-r", "-l", "-z", revision, "--", "tools").split(b"\0")[:-1]:
        header, raw = record.split(b"\t", 1)
        mode, kind, oid, size = header.decode("ascii").split()
        path = PurePosixPath(raw.decode("utf-8"))
        if kind != "blob" or mode not in {"100644", "100755"} or path.suffix != ".py":
            continue
        components = path.relative_to("tools").with_suffix("").parts
        name = ".".join(components[:-1] if components[-1] == "__init__" else components)
        if name:
            records.append((name, path.as_posix(), oid, int(size)))
    modules = {}
    with subprocess.Popen(["git", "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as worker:
        assert worker.stdin is not None and worker.stdout is not None
        for name, path, oid, size in records:
            worker.stdin.write(oid.encode("ascii") + b"\n")
            worker.stdin.flush()
            assert worker.stdout.readline().decode("ascii").split() == [oid, "blob", str(size)]
            raw = worker.stdout.read(size)
            assert len(raw) == size and worker.stdout.read(1) == b"\n"
            modules[name] = (path, ast.parse(raw, filename=path), len(raw.splitlines()))
        worker.stdin.close()
        assert worker.wait(timeout=10) == 0
    return modules


def statements(node, phase="eager", conditional=False):
    if isinstance(node, (ast.Import, ast.ImportFrom)):
        yield node, phase, conditional
    elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        for statement in node.body:
            yield from statements(statement, "function", conditional)
    elif isinstance(node, ast.If):
        test = ast.unparse(node.test)
        guarded = {
            "TYPE_CHECKING": "type",
            "typing.TYPE_CHECKING": "type",
            "__name__ == '__main__'": "entrypoint",
        }.get(test, phase)
        for statement in node.body:
            yield from statements(statement, guarded, True)
        for statement in node.orelse:
            yield from statements(statement, phase, True)
    else:
        gated = conditional or isinstance(node, (ast.Try, ast.TryStar, ast.Match))
        for child in ast.iter_child_nodes(node):
            yield from statements(child, phase, gated)


def targets(node, name, path, modules):
    if isinstance(node, ast.Import):
        candidates = [alias.name for alias in node.names]
    else:
        parts = name.split(".")
        if not path.endswith("/__init__.py"):
            parts.pop()
        if node.level > 0:
            prefix = parts[: len(parts) - node.level + 1]
            if node.module is not None:
                prefix.extend(node.module.split("."))
            package = ".".join(prefix)
        else:
            package = node.module or ""
        candidates = [package, *(f"{package}.{alias.name}".lstrip(".") for alias in node.names)]
    for candidate in candidates:
        target = candidate.removeprefix("tools.")
        while target and target not in modules:
            target = target.rpartition(".")[0]
        if target and target != name:
            yield target


def reachable(graph, source):
    pending = list(graph[source])
    checked = set()
    while pending:
        node = pending.pop()
        if node not in checked:
            checked.add(node)
            pending.extend(graph[node] - checked)
    return checked


def components(graph):
    closures = {name: reachable(graph, name) for name in graph}
    pending = set(graph)
    cycles = []
    while pending:
        root = min(pending)
        group = {name for name in closures[root] if root in closures[name]}
        pending -= group | {root}
        if len(group) > 1:
            cycles.append(sorted(group))
    return cycles


def build(revision):
    modules = read_modules(revision)
    found = []
    eager = {name: set() for name in modules}
    for name, (path, tree, _) in modules.items():
        for node, phase, conditional in statements(tree):
            for target in sorted(set(targets(node, name, path, modules))):
                row = {
                    "source": name,
                    "target": target,
                    "line": node.lineno,
                    "phase": phase,
                    "conditional": conditional,
                }
                found.append(row)
                if phase == "eager":
                    eager[name].add(target)
    providers = (
        "build_crawl4ai_wheel_linux",
        "setup_crawl4ai_linux",
        "setup_cocoindex_linux",
        "cocoindex_linux_search",
        "_provider_launch",
    )
    return {
        "source_revision": revision,
        "tool_modules": len(modules),
        "source_lines": sum(item[2] for item in modules.values()),
        "eager_cycles": components(eager),
        "provider_dependencies": {name: sorted(reachable(eager, name)) for name in providers},
        "import_statements": found,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", default="HEAD")
    args = parser.parse_args()
    revision = git("rev-parse", "--verify", "--end-of-options", args.revision + "^{commit}").decode("ascii").strip()
    print(json.dumps(build(revision), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
