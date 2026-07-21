"""`yta app` — the headless Clatch app process.

yta has no GUI: the CLI does its own work (fetch, cache, print), so there is
no live state to sync and nothing to draw. This process exists only to
satisfy the Clapp v1 instance contract: bootstrap, connect to the control
pipe, app.register, answer app.ping, exit on app.shutdown.
"""

from __future__ import annotations

import sys
import threading

from . import appinfo
from .bootstrap import clatch_init
from .control_pipe import ClatchEnvError, ControlPipe


def run_app() -> None:
    clatch_init(appinfo.ID)  # exits/relaunches unless wired or standalone

    try:
        pipe = ControlPipe.from_env(
            app_id=appinfo.ID,
            protocol_version=appinfo.PROTOCOL_VERSION,
            signals=appinfo.SIGNALS,
        )
    except (ClatchEnvError, OSError) as e:
        print(f"{appinfo.CLI}: control pipe: {e}", file=sys.stderr)
        sys.exit(1)

    if pipe is None:
        # Standalone dev hatch: no launcher listening. Idle so the process
        # shape matches the wired one; Ctrl+C to exit.
        print(
            f"{appinfo.CLI} app: standalone (no CLATCH_CONTROL_ADDR); idling — Ctrl+C to exit.",
            file=sys.stderr,
        )
        try:
            threading.Event().wait()
        except KeyboardInterrupt:
            pass
        return

    if not pipe.register():
        sys.exit(1)  # Clapp v1: a wired launch REQUIRES a successful register

    pipe.serve()  # blocks until app.shutdown or the launcher closes the socket
