# Assemble the installable dist/ folder that `clatch validate` / `clatch install`
# consume: dist/{clatch.json, bin/yta.exe, assets/icon.png}. In dist the bin
# entry IS the compiled (PyInstaller) binary, not the dev wrapper, so the
# manifest's launch/cliBin are rewritten to point at yta.exe.
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Push-Location $root
try {
    if (Test-Path "$root\dist") { Remove-Item -Recurse -Force "$root\dist" }
    uv run --with pyinstaller pyinstaller --onefile --name yta `
        --distpath "$root\dist\bin" --workpath "$root\build" --specpath "$root\build" `
        "$root\scripts\pyi_entry.py"
    if ($LASTEXITCODE -ne 0) { throw "pyinstaller failed" }

    # Rewrite the manifest via Python: PS 5.1's ConvertTo-Json/Out-File emit a
    # UTF-8 BOM and mis-decode the source, both of which break `clatch validate`.
    uv run python -c @'
import json
m = json.load(open("clatch.json", encoding="utf-8"))
m["launch"]["windows"] = "bin/yta.exe"
m["connector"]["cliBin"] = "bin/yta.exe"
json.dump(m, open("dist/clatch.json", "w", encoding="utf-8"), indent=2, ensure_ascii=False)
'@
    if ($LASTEXITCODE -ne 0) { throw "manifest rewrite failed" }

    New-Item -ItemType Directory -Force "$root\dist\assets" | Out-Null
    Copy-Item "$root\assets\icon.png" "$root\dist\assets\icon.png"
    if (Test-Path "$root\THIRD_PARTY_NOTICES.md") {
        Copy-Item "$root\THIRD_PARTY_NOTICES.md" "$root\dist\THIRD_PARTY_NOTICES.md"
    }
    Write-Host "$root\dist"
} finally {
    Pop-Location
}
