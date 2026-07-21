"""The Clatch<->App CONTROL PIPE — Python port of the template's ControlPipe.swift.

Clatch is the SERVER; the app connects back to the injected
CLATCH_CONTROL_ADDR and identifies itself with `app.register`. Framing is
JSON-RPC 2.0, length-prefixed: a 4-byte big-endian length + a UTF-8 body.

Clatch owns this channel. The app only: registers, answers `app.ping`,
optionally emits `app.signal` when the user acts (yta declares no signals),
and exits on `app.shutdown`. Clapp v1 requires a successful register — the
control socket's lifetime IS the instance's liveness (socket closed = app
gone, no polling).

A signal's TYPE (run / context / buffered) is fixed by its declaration in
clatch.json (`connector.signals`), never chosen at emission: the envelope
carries only {name, seq, payload, target}.
"""

from __future__ import annotations

import json
import os
import socket
import struct
import sys
import threading
import uuid
from typing import Iterable, Optional

from . import appinfo

MAX_FRAME = 1_048_576


class ClatchEnvError(RuntimeError):
    """The wired launch environment (CLATCH_*) is present but malformed."""


def _connect(addr: str):
    """Connect to the control address.

    AF_UNIX where the platform supports it (macOS, Linux; some Windows
    builds). On Windows, a `\\\\.\\pipe\\...` address is opened through the
    named-pipe filesystem namespace.
    """
    if addr.startswith("\\\\.\\pipe\\"):
        return open(addr, "r+b", buffering=0)
    if hasattr(socket, "AF_UNIX"):
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)  # type: ignore[attr-defined]
        s.connect(addr)
        return s
    raise ClatchEnvError(f"unsupported control address on this platform: {addr}")


class _Conn:
    """Uniform write/read-exact over a socket or a file-like duplex pipe."""

    def __init__(self, raw):
        self.raw = raw
        self._is_socket = isinstance(raw, socket.socket)

    def write(self, data: bytes) -> None:
        if self._is_socket:
            self.raw.sendall(data)
        else:
            self.raw.write(data)

    def read_exact(self, n: int) -> Optional[bytes]:
        out = b""
        while len(out) < n:
            chunk = self.raw.recv(n - len(out)) if self._is_socket else self.raw.read(n - len(out))
            if not chunk:
                return None
            out += chunk
        return out

    def close(self) -> None:
        try:
            self.raw.close()
        except OSError:
            pass


class ControlPipe:
    def __init__(
        self,
        conn,
        *,
        app_id: str,
        instance_id: str,
        instance_token: str,
        protocol_version: int,
        signals: Iterable[str] = (),
    ):
        self._conn = _Conn(conn)
        self._app_id = app_id
        self._instance_id = instance_id
        self._instance_token = instance_token
        self._protocol_version = protocol_version
        self._signals = list(signals)
        self._seq = 0
        self._write_lock = threading.Lock()
        self.on_shutdown = None  # optional callable, invoked on app.shutdown

    @classmethod
    def from_env(
        cls,
        *,
        app_id: str,
        protocol_version: int,
        signals: Iterable[str] = (),
    ) -> Optional["ControlPipe"]:
        """Build a pipe from the CLATCH_* environment.

        Returns None when CLATCH_CONTROL_ADDR is absent (standalone: no
        launcher is listening). Raises ClatchEnvError when the wired env is
        present but malformed — a wired launch must not silently degrade.
        """
        env = os.environ
        addr = env.get("CLATCH_CONTROL_ADDR", "")
        if not addr:
            return None
        if env.get("CLATCH_INSTANCE_TOKEN") is not None:
            if env.get("CLATCH_APP_ID") != app_id:
                raise ClatchEnvError(
                    f"CLATCH_APP_ID={env.get('CLATCH_APP_ID')!r} does not match {app_id!r}"
                )
            instance_id = env.get("CLATCH_INSTANCE_ID", "")
            instance_token = env.get("CLATCH_INSTANCE_TOKEN", "")
            version = env.get("CLATCH_PROTOCOL_VERSION", "")
            if not instance_id or not instance_token or not version.isdigit():
                raise ClatchEnvError("incomplete CLATCH_* environment for a wired launch")
        else:
            # Hand-wired standalone pipe (dev only): an addr with no token.
            instance_id = str(uuid.uuid4())
            instance_token = ""
        # Declare the major WE target (from the manifest), so the launcher's
        # version check can actually reject a mismatch — don't echo its env.
        return cls(
            _connect(addr),
            app_id=app_id,
            instance_id=instance_id,
            instance_token=instance_token,
            protocol_version=protocol_version,
            signals=signals,
        )

    # MARK: lifecycle

    def register(self) -> bool:
        """Send app.register and await the launcher's verdict."""
        self._send(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "app.register",
                "params": {
                    "appId": self._app_id,
                    "instanceId": self._instance_id,
                    "instanceToken": self._instance_token,
                    "protocolVersion": self._protocol_version,
                    "pid": os.getpid(),
                    "signals": self._signals,
                },
            }
        )
        msg = self._read_message()
        if msg is None or msg.get("id") != 1:
            print(f"{appinfo.CLI}: Clatch register failed: no response", file=sys.stderr)
            return False
        if "result" in msg:
            return True
        error = msg.get("error") or {}
        print(
            f"{appinfo.CLI}: Clatch register failed: {error.get('message', 'rejected')}",
            file=sys.stderr,
        )
        return False

    def serve(self) -> None:
        """Blocking read loop: answer app.ping, return on app.shutdown or when
        the launcher closes the socket (launcher gone = instance over)."""
        while True:
            msg = self._read_message()
            if msg is None:
                break
            if not self._handle(msg):
                break
        self._conn.close()

    def emit_signal(self, name: str, target: Iterable[str] = (), payload: Optional[dict] = None) -> None:
        """Fire-and-forget notice to the agent (unused by yta — no signals
        declared — kept for forks). Empty target = broadcast. Like the Swift
        original's `guard fd >= 0`, a dead pipe drops the signal silently."""
        self._seq += 1
        try:
            self._send(
                {
                    "jsonrpc": "2.0",
                    "method": "app.signal",
                    "params": {
                        "name": name,
                        "seq": self._seq,
                        "payload": payload or {},
                        "target": list(target),
                    },
                }
            )
        except (OSError, ValueError):
            pass  # fire-and-forget: the launcher being gone must not crash the app

    # MARK: framing

    def _send(self, obj: dict) -> None:
        body = json.dumps(obj, separators=(",", ":")).encode("utf-8")
        with self._write_lock:
            self._conn.write(struct.pack(">I", len(body)) + body)

    def _read_message(self) -> Optional[dict]:
        head = self._conn.read_exact(4)
        if head is None:
            return None
        (length,) = struct.unpack(">I", head)
        if not 0 < length <= MAX_FRAME:
            return None
        body = self._conn.read_exact(length)
        if body is None:
            return None
        try:
            msg = json.loads(body)
        except ValueError:
            return None
        return msg if isinstance(msg, dict) else None

    # MARK: dispatch

    def _handle(self, msg: dict) -> bool:
        """Returns False when the serve loop should stop."""
        method = msg.get("method")
        if method is None:
            return True  # a response to something we sent; ignore
        msg_id = msg.get("id")
        if method == "app.ping":
            if msg_id is not None:
                self._reply(msg_id, {"ok": True})
        elif method == "app.shutdown":
            if msg_id is not None:
                self._reply(msg_id, {"ok": True})
            if self.on_shutdown is not None:
                self.on_shutdown()
            return False
        # app.focusChanged and anything unknown: ignore
        return True

    def _reply(self, msg_id, result: dict) -> None:
        self._send({"jsonrpc": "2.0", "id": msg_id, "result": result})
