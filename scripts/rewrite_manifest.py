"""Rewrite dist/clatch.json for the packaged binary (Windows: bin/yta.exe).

Run from the repo root by scripts/package.ps1. A separate file (not `python
-c`) because PowerShell 5.1 mangles embedded quotes in inline code.
"""

import json
from pathlib import Path

root = Path(__file__).resolve().parent.parent
manifest = json.loads((root / "clatch.json").read_text(encoding="utf-8"))
manifest["launch"]["windows"] = "bin/yta.exe"
manifest["connector"]["cliBin"] = "bin/yta.exe"
(root / "dist" / "clatch.json").write_text(
    json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
)
print("dist/clatch.json rewritten for bin/yta.exe")
