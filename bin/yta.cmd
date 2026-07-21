@echo off
rem Dev entrypoint (Windows): run the yta CLI from this repo via uv.
rem Inside dist\ this wrapper is replaced by the packaged yta.exe (scripts\package.ps1).
uv run --project "%~dp0.." yta %*
