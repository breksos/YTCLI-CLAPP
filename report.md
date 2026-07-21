# yta edge-case test report

**Date:** 2026-07-21 · **Version:** ytcli-clapp 0.1.0 (`858fc92`) · **Platform:** Windows 11, Python 3.13, yt-dlp 2026.7.4
**Method:** three batches (input parsing → content edges → state edges), run sequentially with 2–3 s spacing, small `-n` values, no `--refresh`, cache left warm. **Total YouTube requests: ~20. Rate-limit incidents: 0.**

> **Status update:** all four findings were fixed in **0.1.1** (classifier
> patterns for F2/F3/F4 with live re-verification against YouTube; `--` escape
> documented in `--help` and AGENTS.md for F1). The `YTA_CACHE_DIR`
> recommendation remains open.

## Verdict

The core contract held everywhere it was designed to: every failure produced exactly one parseable stderr line and a meaningful exit code, the cache self-healed from corruption, and concurrent writes didn't corrupt anything. **Four real defects found** — one CLI-parsing limitation and three error-classifier gaps. None are crashes; all degrade to the generic `unexpected` (exit 1) path, which still gives the agent a readable message but loses the "change strategy" signal the taxonomy exists for.

## Findings

### F1 — Video IDs starting with `-` are swallowed by the option parser · **medium**
`yta meta -wtIMTCHWuI` (a real video) → Typer treats the ID as an option → usage error, exit 2.
The escape hatch works: `yta meta -- -wtIMTCHWuI` → exit 0. But **nothing documents it** — not `--help`, not AGENTS.md — so an agent hitting a dash-leading ID (YouTube generates them; ~1/64 of IDs start with `-`) will conclude the video is un-fetchable or loop on bad syntax.
**Fix:** document `--` in the command help and AGENTS.md; optionally special-case args matching `^-[A-Za-z0-9_-]{10}$` before Typer parsing.

### F2 — Live streams fall through to `unexpected` · **medium**
`yta meta jfKfPfyJRdk` (24/7 live radio) → `error[unexpected]: … This live stream recording is not available.` exit 1.
Expected: a classified error telling the agent this is a live stream (skip, or explain there's no VOD/transcript).
**Fix:** classify `live stream recording is not available` (and `premieres in` / `live event will begin`) → `video-unavailable` or a dedicated hint ("live content has no transcript; skip").

### F3 — Nonexistent channel handle leaks a raw HTTP error · **medium**
`yta channel asdkjhqwlekjhzxcvmnb` → `error[unexpected]: … Unable to download API page: HTTP Error 404 …` exit 1.
The AGENTS.md gotcha ("guessed @handles can be wrong") covers *empty* channels, but a *nonexistent* handle bypasses the taxonomy entirely.
**Fix:** classify channel-tab 404 → `video-unavailable`-class error with the documented recovery hint (search the creator → `yta meta` a video → `channel_url`).

### F4 — "This video is not available" variant unclassified · **medium**
`yta comments e_04ZrNroTo` (CoComelon / kids video) → `error[unexpected]: … This video is not available` exit 1.
The classifier matches "video unavailable", "no longer available", "has been removed", "does not exist" — but not this exact phrasing (seen on kids-content restrictions).
**Fix:** add `"is not available"` to the unavailable patterns (order it after the live-stream pattern from F2, whose message also contains it).

## What passed (17 probes)

| Probe | Result |
|---|---|
| Bad ID / garbage input | exit 2 `usage`, clean hint ✓ |
| Empty query, `-n 0`, `-n -5` | exit 2, Typer bounds enforced ✓ |
| 11-char *word* (`notavalidid`) | treated as ID → exit 3 (correct but see note 1) |
| Unicode/emoji/RTL search query | exit 0, results returned ✓ |
| `youtu.be/<id>?t=120` | normalized, exit 0 ✓ |
| `music.youtube.com` URL | exit 0 ✓ |
| `watch?v=…&list=…` (playlist param) | extracts the *video*, no playlist explosion ✓ |
| Nonexistent video (`aaaaaaaaaaa`) | exit 3 `video-unavailable` ✓ |
| Bad `--lang xx` | exit 5 **listing available languages** ✓ |
| Auto-translated track (`-l tr`) | exit 6 `blocked` with the translate-yourself hint ✓ |
| Empty search results | `(no results)`, exit 0 ✓ |
| Comments (small n) | exit 0, stderr summary correct ✓ |
| **Corrupt cache file** | silently treated as miss, refetched, exit 0 ✓ |
| **Two simultaneous fetches, same video** | both exit 0, cache intact ✓ |
| Transcript `-o` / `-t` / `--json` | 86 lines consistent across all three forms; instant from cache ✓ |
| Transcript music-tag noise | `[♪♪♪]` present exactly as the AGENTS.md gotcha warns ✓ |
| `cache info` | correct path/counts ✓ |

Notes: (1) any 11-char `[A-Za-z0-9_-]` word is *by design* treated as a video ID — documented behavior, but agents should quote-and-URL when unsure. (2) A Korean title displayed mojibake **only** inside a PowerShell background job — yta's own UTF-8 output is correct; that's a PS job-stream artifact, not a bug.

## Rate-limit exposure

~20 requests over ~8 minutes, sequential, cache-warm. Zero 429/bot-check responses. The one exit-6 seen (translated track) is YouTube's *deliberate* anonymous-translation block, not rate limiting. The protocol used here (small `-n`, spacing, no `--refresh`, no `--full` sweeps) is safe to rerun.

## Not tested (honest gaps)

- **Age-restricted / members-only / private** videos — no known-stable test IDs at hand; the classifier patterns exist but are unverified against live responses.
- **Comments-disabled** confirmation — the kids-video probe died earlier (F4) before reaching the comments-disabled path itself.
- **Read-only/full-disk cache** — needs a `YTA_CACHE_DIR` override to test safely (currently hardcoded to `~/.yta`; also wanted for sandboxed agents — open-issues list).
- **Clapp lifecycle edges** — daemon kill during serve, double `clatch run`, `clatch stop` mid-fetch (needs interactive daemon work).
- **Very large outputs** (>1 MiB comments to stdout) — context-flooding behavior is agent-side discipline, not CLI-side.

## Recommended fix order

1. **F2+F3+F4 together** — one small `errors.py` patch (three patterns + tests), directly restores the taxonomy's value.
2. **F1 documentation** — one line in `--help` epilog + AGENTS.md ("IDs starting with `-`: use `yta meta -- <id>`").
3. `YTA_CACHE_DIR` env override — unlocks the untested cache cases *and* helps sandboxed agents.
