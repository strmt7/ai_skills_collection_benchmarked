"""Replay the released SDKs against a local transport without an Azure account."""

import hashlib
import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType

ROOT = Path.cwd()
FIXTURE = ROOT / "artifacts/research/2026-12-02/azure-cosmos-container-review/reproduce.py"
CORE = "522b4011e8180b1a3dcd2024396a4e7fe9ac37fb8597db47163d230b5efe892d"
COSMOS = {
    "4.17.1": "a33b796d055d1923b6dc7b6195aa1cfb5ae786dbc38771bb4ad702b0e5ec18db",
    "4.17.2": "5534bc48e477b4d1c3568058b3ea6889871269730d8b0bb3c9f10a74f4123ef2",
}


def run(folder, version):
    if not __debug__ or "azure" in sys.modules:
        raise RuntimeError("Run with assertions in a fresh process")
    wheels = {f"azure_cosmos-{version}": COSMOS[version], "azure_core-1.41.0": CORE}
    azure = ModuleType("azure")
    azure.__path__ = []
    for stem, expected in wheels.items():
        path = (folder / f"{stem}-py3-none-any.whl").resolve(strict=True)
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError(f"Unexpected wheel for {stem}")
        azure.__path__.append(f"{path}/azure")
    sys.modules["azure"] = azure
    spec = importlib.util.spec_from_file_location("local_transport", FIXTURE)
    fixture = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fixture)
    result = fixture.reproduce()
    from azure import core, cosmos

    if (core.__version__, cosmos.__version__) != ("1.41.0", version):
        raise ValueError("Unexpected SDK versions")
    return result


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1]), sys.argv[2]), indent=2))
