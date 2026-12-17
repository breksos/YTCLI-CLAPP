# YTCLI-CLAPP

**yta** — the YouTube data-fetching CLI built for AI agents — packaged as a
**headless Clatch app** (a *clapp*).

YTCLI's original thesis was "the CLI is the agent's hands; the harness is a
separate project." Clatch *is* that harness: it installs the app, grants it to
an agent, and the agent operates the CLI in its shell. This repo completes the
pairing without adding a GUI, because yta is a pure analysis tool — there is
nothing visual to sync.

```
   agent ──`yta …` in its shell──▶  fetches YouTube data (transcripts, search,
                                    meta, comments, channels) → files/stdout
   Clatch ──`clatch run` launch──▶  `yta app` (headless): register on the
                                    control pipe, answer pings, exit on shutdown
```

## How it maps to the Clapp v1 contract

| Contract surface | In this repo |
|---|---|
| **Manifest** | [clatch.json](clatch.json) — id `com.brks.yta`, CLI `yta`, per-command grants, `signals: []` |
| **Control pipe** | [control_pipe.py](src/yta/clatch/control_pipe.py) — JSON-RPC 2.0, 4-byte big-endian length framing; `app.register` → `app.ping` → `app.shutdown` |
| **CLI** (mandatory) | the whole point: `yta --help` is the agent's manual |
| Bootstrap | [bootstrap.py](src/yta/clatch/bootstrap.py) — wired / `CLATCH_STANDALONE=1` dev hatch / relaunch via `clatch run` |
| GUI | **none, deliberately.** A clapp's GUI is optional; the contract floor is the CLI. `yta app` ([runner.py](src/yta/clatch/runner.py)) is a headless service that only keeps the instance contract. |
| Signals | none declared. No GUI means no user actions to report. (The transport still ships `emit_signal` for forks.) |

The transport is a Python port of the
[clapp-template](https://github.com/arfium/clatch)'s `Bootstrap.swift` +
`ControlPipe.swift`, which makes this clapp **cross-platform**: the manifest
carries `windows` / `macos` / `linux` launch entries and the core is pure
Python (the template's own advice — "a cross-platform app needs a portable
core").

## Quickstart

```sh
uv sync                 # install deps + the yta CLI (locked)
uv run yta --help       # the agent's manual
uv run yta search "some topic" -n 10

scripts/verify.ps1      # Windows: tests + CLI smoke + (if present) clatch validate
sh scripts/verify.sh    # macOS/Linux

# The headless app process (normally launched by Clatch):
CLATCH_STANDALONE=1 uv run yta app     # dev hatch: idles, Ctrl+C to exit

# Package for Clatch:
scripts/package.ps1     # Windows → dist/ with bin/yta.exe (PyInstaller)
sh scripts/package.sh   # macOS/Linux → dist/ with bin/yta
clatch install dist && clatch run com.brks.yta
clatch agent grant <agent-name> app:com.brks.yta
```

## Installing across platforms — read this before `clatch install`

**Always install from a packaged `dist/`, never from the repo folder.** The
repo's `bin/` holds dev wrappers that need `uv`; on Windows, a repo install
shims the POSIX `bin/yta` script, which `cmd.exe` cannot execute — the agent's
CLI silently breaks. The packaged `dist/` contains a self-contained PyInstaller
binary and a manifest pointing at it (`bin/yta.exe` on Windows).

PyInstaller does **not** cross-compile: build each platform's `dist/` on that
platform (`scripts/package.ps1` on Windows, `scripts/package.sh` on
macOS/Linux). For distribution, build per-OS `.clapp` depots with
`clatch pack dist` and attach them to a GitHub release; users then install the
asset for their OS.

Status: the Windows path is proven end-to-end (validate → install → wired
`clatch run` with a successful register → an agent driving the CLI). macOS and
Linux use the same transport the Swift template proved, but are not yet tested.

Codex-backend note: Codex's default sandbox blocks the onefile binary's
temp-dir extraction, `~/.yta` cache writes, and network. Either approve its
escalation prompts interactively, or run the agent with
`clatch agent config <name> mode agent-full-access`.

## Commands (the agent surface)

| Command | Purpose |
|---|---|
| `yta transcript <url\|id> [-l tr] [-t] [-o f.txt]` | Transcript, deduplicated, one line per cue |
| `yta search "<query>" -n 20 [--full]` | Search results, one line per video |
| `yta meta <url\|id>` | `key: value` metadata lines |
| `yta comments <url\|id> -n 200 [--sort top\|new]` | One comment per line, replies prefixed `> ` |
| `yta channel <url\|@handle> -n 50 [--full]` | Channel uploads, newest first |
| `yta cache info` / `yta cache clear` | Disk cache under `~/.yta/cache` |

All commands take `--json`, `-o FILE`, `--refresh`. Errors are one parseable
line on stderr with a meaningful exit code. See [AGENTS.md](AGENTS.md) for the
full operating manual (workflows, error taxonomy, gotchas).

## Layout

```
YTCLI-CLAPP/
├── clatch.json          the manifest (identity, launch, connector surface)
├── bin/yta, bin/yta.cmd dev entrypoints (uv run); replaced by the binary in dist/
├── assets/icon.png      generated placeholder (scripts/render_icon.py)
├── scripts/             verify.* · package.* · render_icon.py · pyi_entry.py
├── src/yta/             the YTCLI core, unchanged: cli · engine · cache · errors · transcript · vtt
│   └── clatch/          the clapp layer: appinfo · bootstrap · control_pipe · runner
└── tests/               vtt + errors (from YTCLI) + control-pipe & bootstrap conformance
```

## The one rule you can't skip

`clatch.json` and [appinfo.py](src/yta/clatch/appinfo.py) must agree on the app
**id**, the CLI **name**, and the **signal** vocabulary (here: none).
`clatch validate` checks the manifest; nothing checks that the Python matches
it — `scripts/verify.*` is your guard. To rename the app, edit both files plus
`bin/` and `pyproject.toml` (`[project.scripts]`).

> Built against the Clatch app-developer contract as documented by
> clapp-template (macOS reference implementation). The normative specs live in
> the Clatch repo under `reference/` — specs win.

## License

Apache-2.0 ([LICENSE](LICENSE)). The Clatch transport layer
(`src/yta/clatch/bootstrap.py`, `control_pipe.py`) is ported from the
Apache-2.0 clapp-template — see
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Related projects

- [YTCLI](https://github.com/breksos/YTCLI) — Standalone YouTube data CLI.
- [YTAGENT](https://github.com/breksos/YTAGENT) — Research agent that uses YTCLI to answer questions with cited videos.
