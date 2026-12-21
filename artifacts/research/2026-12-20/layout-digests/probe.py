"""Compare two disposable worker layouts with a preview of the same Git tree."""

import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path


def main():
    root = Path.cwd()
    sys.path.insert(0, str(root / "tools"))
    import package_skills as pkg
    import qualify_worker_discovery as worker

    tree = subprocess.check_output(["git", "write-tree"], text=True).strip()
    raw = pkg.git_bytes(root, "show", f"{tree}:{pkg.OVERLAY_MANIFEST}")
    ids, _ = pkg._portable_selection(json.loads(raw))
    result = {}
    for layout in ("direct", "inline", "library"):
        library = layout == "library"
        inline = layout == "inline"
        preview = pkg.preflight(root, tree, ids, layout="library" if library else "direct", inline=inline)
        source = worker.TreePreview(tree, tuple(ids), library, inline)
        for _ in range(2):
            with tempfile.TemporaryDirectory() as tmp:
                target = Path(tmp) / "staging"
                observed = worker.prepare_layout(source, target)
                raw = (target / pkg.MANIFEST).read_bytes()
                files = json.loads(raw)["files"]
                if (
                    observed["manifest_sha256"] != preview["manifest_sha256"]
                    or hashlib.sha256(raw).hexdigest() != preview["manifest_sha256"]
                ):
                    raise ValueError("Manifest drift")
                names = {p.relative_to(target).as_posix() for p in target.rglob("*") if p.is_file()}
                if set(files) | {pkg.MANIFEST} != names or len(files) != preview["files"]:
                    raise ValueError("Inventory mismatch")
                size = len(raw)
                for name, metadata in files.items():
                    data = (target / name).read_bytes()
                    size += len(data)
                    if len(data) != metadata["bytes"] or hashlib.sha256(data).hexdigest() != metadata["sha256"]:
                        raise ValueError(f"Content mismatch in {name}")
                if size != observed["uncompressed_bytes"] or size != preview["preview_uncompressed_bytes"]:
                    raise ValueError("Byte count differs")
        result[layout] = preview
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
