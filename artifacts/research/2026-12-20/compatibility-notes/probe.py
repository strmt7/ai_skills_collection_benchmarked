"""Compare exact and task lookup and render the original mirror in each layout."""

import json
from pathlib import Path
import subprocess
import sys


def main():
    root = Path.cwd()
    sys.path.insert(0, str(root / "tools"))
    import package_skills as pkg

    tree = subprocess.check_output(["git", "write-tree"], text=True).strip()
    sid = "k-dense-ai-scientific-agent-skills-scientific-skills-matplotlib-skill-md"
    row = json.loads(Path("data/skill_compatibility.json").read_bytes())[sid]
    exact = pkg.find(root, sid, tree=tree)
    ranked = pkg.find(root, "matplotlib", tree=tree, task=True)
    assert exact["matches"][0]["id"] == sid
    assert exact["matches"][0]["compatibility"] == row["note"]
    assert [r["id"] for r in ranked["matches"] if "compatibility" in r] == [sid]
    previews = {}
    for layout in ("direct", "library"):
        result = pkg._render_layout(
            root, tree, [sid], None, linux_cocoindex=False, maintained=False, library=layout == "library"
        )
        assert result["skills"] == 1
        previews[layout] = result
    print(json.dumps(dict(tree=tree, original=sid, note=row["note"], layouts=previews), sort_keys=True))


if __name__ == "__main__":
    main()
