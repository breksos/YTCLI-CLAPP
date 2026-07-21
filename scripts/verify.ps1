# Verify the clapp on Windows: sync env, run the test suite (control-pipe
# conformance included), smoke the CLI, and validate the manifest if clatch
# is on PATH. The Python analog of the template's `npm run verify`.
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Push-Location $root
try {
    uv sync
    if ($LASTEXITCODE -ne 0) { throw "uv sync failed" }
    uv run pytest -q
    if ($LASTEXITCODE -ne 0) { throw "tests failed" }
    uv run yta --version
    if ($LASTEXITCODE -ne 0) { throw "CLI smoke failed" }
    if (Get-Command clatch -ErrorAction SilentlyContinue) {
        clatch validate $root
        if ($LASTEXITCODE -ne 0) { throw "clatch validate failed" }
    } else {
        Write-Host "clatch not on PATH - skipped manifest validation"
    }
    Write-Host "verify: OK"
} finally {
    Pop-Location
}
