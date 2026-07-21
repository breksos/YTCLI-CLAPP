#!/usr/bin/env sh
# Verify the clapp (macOS/Linux): sync env, run the test suite, smoke the CLI,
# and validate the manifest if clatch is on PATH.
set -eu
ROOT="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
cd "$ROOT"
uv sync
uv run pytest -q
uv run yta --version
if command -v clatch >/dev/null 2>&1; then
    clatch validate "$ROOT"
else
    echo "clatch not on PATH - skipped manifest validation"
fi
echo "verify: OK"
