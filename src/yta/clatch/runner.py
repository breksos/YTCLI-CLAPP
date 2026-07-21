"""`yta app` — the headless Clatch app process.

yta has no GUI: the CLI does its own work (fetch, cache, print), so there is
no live state to sync and nothing to draw. This process exists only to
satisfy the Clapp v1 instance contract: bootstrap, connect to the control
pipe, app.register, answer app.ping, exit on app.shutdown.

The wired/standalone decision table mirrors the template's main.swift exactly:
- wired + no control addr        -> fatal ("Clatch launch missing control pipe")
- wired + pipe/register failure  -> fatal (a wired launch REQUIRES a register)
- standalone + no addr           -> idle (the CLATCH_STANDALONE dev hatch)
- standalone + dev pipe failure  -> warn, continue standalone (idle)
"""

from __future__ import annotations

import os
import sys
import threading

from . import appinfo
from .bootstrap import clatch_init
from .control_pipe import ClatchEnvError, ControlPipe


def _idle_standalone(reason: str) -> None:
    """The headless stand-in for the template's GUI-only standalone mode."""
    print(f"{appinfo.CLI} app: {reason}; idling — Ctrl+C to exit.", file=sys.stderr)
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        pass


def run_app() -> None:
    clatch_init(appinfo.ID)  # exits/relaunches unless wired or standalone

    wired = os.environ.get("CLATCH_INSTANCE_TOKEN") is not None

    try:
        pipe = ControlPipe.from_env(
            app_id=appinfo.ID,
            protocol_version=appinfo.PROTOCOL_VERSION,
            signals=appinfo.SIGNALS,
        )
    except ClatchEnvError as e:
        print(f"{appinfo.CLI}: control pipe: {e}", file=sys.stderr)
        sys.exit(1)
    except OSError as e:
        if wired:
            print(f"{appinfo.CLI}: control pipe: {e}", file=sys.stderr)
            sys.exit(1)
        _idle_standalone(f"dev control pipe unreachable ({e}); continuing standalone")
        return

    if pipe is None:
        if wired:
            print(f"{appinfo.CLI}: Clatch launch missing control pipe", file=sys.stderr)
            sys.exit(1)
        _idle_standalone("standalone (no CLATCH_CONTROL_ADDR)")
        return

    if not pipe.register():
        if wired:
            sys.exit(1)  # Clapp v1: a wired launch REQUIRES a successful register
        _idle_standalone("dev control pipe rejected the register; continuing standalone")
        return

    pipe.serve()  # blocks until app.shutdown or the launcher closes the socket
