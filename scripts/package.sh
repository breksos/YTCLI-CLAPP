#!/usr/bin/env sh
# Assemble the installable dist/ folder (macOS/Linux): dist/{clatch.json,
# bin/yta (the PyInstaller binary), assets/icon.png}. launch + cliBin in the
# manifest already point at bin/yta, so no rewrite is needed here.
set -eu
ROOT="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
cd "$ROOT"
rm -rf dist
uv run --with pyinstaller pyinstaller --onefile --name yta \
    --distpath dist/bin --workpath build --specpath build \
    scripts/pyi_entry.py
cp clatch.json dist/clatch.json
mkdir -p dist/assets
cp assets/icon.png dist/assets/icon.png
[ -f THIRD_PARTY_NOTICES.md ] && cp THIRD_PARTY_NOTICES.md dist/THIRD_PARTY_NOTICES.md
chmod +x dist/bin/yta
printf '%s\n' "$ROOT/dist"
