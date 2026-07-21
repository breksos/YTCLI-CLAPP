"""clatch_init — the Steam `RestartAppIfNecessary` equivalent (Bootstrap.swift port).

Call it FIRST THING in `app` mode, before any app work:

- wired (CLATCH_INSTANCE_TOKEN present) -> continue; a mismatched
  CLATCH_APP_ID is a hard error.
- standalone (CLATCH_STANDALONE=1) -> continue with no launcher (dev hatch).
- neither -> relaunch the *installed* copy through `clatch run <id>` and exit.

The launch command must never scrub CLATCH_* from the environment, or the
loop guard breaks.
"""

from __future__ import annotations

import os
import subprocess
import sys

from . import appinfo


def clatch_init(app_id: str) -> None:
    env = os.environ

    # 1) Wired: Clatch spawned us and injected identity.
    if env.get("CLATCH_INSTANCE_TOKEN") is not None:
        if env.get("CLATCH_APP_ID") != app_id:
            print(
                f"{appinfo.CLI}: identity mismatch — "
                f"CLATCH_APP_ID={env.get('CLATCH_APP_ID')!r} != {app_id!r}",
                file=sys.stderr,
            )
            sys.exit(1)
        return  # continue: connect + app.register next

    # 2) Standalone dev hatch: run without a launcher.
    if env.get("CLATCH_STANDALONE") == "1":
        return

    # 3) Not wired: relaunch the INSTALLED copy through Clatch and exit.
    clatch = env.get("CLATCH_BIN") or "clatch"
    try:
        if os.name == "nt":
            # Windows has no true exec(); run the launcher and mirror its exit.
            sys.exit(subprocess.call([clatch, "run", app_id]))
        os.execvp(clatch, [clatch, "run", app_id])
    except FileNotFoundError:
        pass
    print(
        f"{appinfo.CLI}: could not reach Clatch (`{clatch}` not found). "
        f"Install this app through Clatch and launch it with: clatch run {app_id}",
        file=sys.stderr,
    )
    sys.exit(1)
