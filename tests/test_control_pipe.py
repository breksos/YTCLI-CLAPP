"""Conformance tests for the Clatch<->App control pipe port.

A socketpair stands in for Clatch: one end is handed to ControlPipe, the
other is driven by the test as the launcher. Framing per the clapp spec:
JSON-RPC 2.0 body behind a 4-byte big-endian length prefix.
"""

import json
import socket
import struct
import threading

import pytest

from yta.clatch.appinfo import ID as APP_ID
from yta.clatch.control_pipe import ClatchEnvError, ControlPipe


def frame(obj) -> bytes:
    body = json.dumps(obj).encode("utf-8")
    return struct.pack(">I", len(body)) + body


def read_frame(sock: socket.socket) -> dict:
    head = b""
    while len(head) < 4:
        head += sock.recv(4 - len(head))
    (length,) = struct.unpack(">I", head)
    body = b""
    while len(body) < length:
        body += sock.recv(length - len(body))
    return json.loads(body)


def make_pipe():
    app_end, clatch_end = socket.socketpair()
    pipe = ControlPipe(
        app_end,
        app_id=APP_ID,
        instance_id="inst-1",
        instance_token="tok-1",
        protocol_version=1,
        signals=(),
    )
    return pipe, clatch_end


def test_register_sends_identity_and_accepts_result():
    pipe, clatch = make_pipe()
    seen = {}

    def launcher():
        msg = read_frame(clatch)
        seen.update(msg)
        clatch.sendall(frame({"jsonrpc": "2.0", "id": msg["id"], "result": {"ok": True}}))

    t = threading.Thread(target=launcher)
    t.start()
    assert pipe.register() is True
    t.join(timeout=5)

    assert seen["method"] == "app.register"
    params = seen["params"]
    assert params["appId"] == APP_ID
    assert params["instanceId"] == "inst-1"
    assert params["instanceToken"] == "tok-1"
    assert params["protocolVersion"] == 1
    assert params["signals"] == []
    assert isinstance(params["pid"], int)


def test_register_rejected_by_launcher():
    pipe, clatch = make_pipe()

    def launcher():
        msg = read_frame(clatch)
        clatch.sendall(
            frame({"jsonrpc": "2.0", "id": msg["id"], "error": {"code": -1, "message": "nope"}})
        )

    t = threading.Thread(target=launcher)
    t.start()
    assert pipe.register() is False
    t.join(timeout=5)


def test_ping_is_answered_and_shutdown_ends_serve():
    pipe, clatch = make_pipe()
    shutdown_seen = threading.Event()
    pipe.on_shutdown = shutdown_seen.set

    server = threading.Thread(target=pipe.serve)
    server.start()

    clatch.sendall(frame({"jsonrpc": "2.0", "id": 7, "method": "app.ping"}))
    pong = read_frame(clatch)
    assert pong["id"] == 7 and pong["result"] == {"ok": True}

    clatch.sendall(frame({"jsonrpc": "2.0", "id": 8, "method": "app.shutdown"}))
    ack = read_frame(clatch)
    assert ack["id"] == 8 and ack["result"] == {"ok": True}

    server.join(timeout=5)
    assert not server.is_alive()
    assert shutdown_seen.is_set()


def test_serve_ends_when_launcher_closes_socket():
    pipe, clatch = make_pipe()
    server = threading.Thread(target=pipe.serve)
    server.start()
    clatch.close()
    server.join(timeout=5)
    assert not server.is_alive()


def test_emit_signal_envelope():
    pipe, clatch = make_pipe()
    pipe.emit_signal("poke", target=["research"], payload={"k": "v"})
    msg = read_frame(clatch)
    assert msg["method"] == "app.signal"
    assert msg["params"] == {"name": "poke", "seq": 1, "payload": {"k": "v"}, "target": ["research"]}
    pipe.emit_signal("poke")
    assert read_frame(clatch)["params"]["seq"] == 2


def test_from_env_standalone_is_none(monkeypatch):
    monkeypatch.delenv("CLATCH_CONTROL_ADDR", raising=False)
    assert ControlPipe.from_env(app_id=APP_ID, protocol_version=1) is None


def test_from_env_rejects_wrong_app_id(monkeypatch):
    monkeypatch.setenv("CLATCH_CONTROL_ADDR", "ignored")
    monkeypatch.setenv("CLATCH_INSTANCE_TOKEN", "tok")
    monkeypatch.setenv("CLATCH_APP_ID", "com.other.app")
    with pytest.raises(ClatchEnvError):
        ControlPipe.from_env(app_id=APP_ID, protocol_version=1)


def test_from_env_rejects_incomplete_wired_env(monkeypatch):
    monkeypatch.setenv("CLATCH_CONTROL_ADDR", "ignored")
    monkeypatch.setenv("CLATCH_INSTANCE_TOKEN", "tok")
    monkeypatch.setenv("CLATCH_APP_ID", APP_ID)
    monkeypatch.delenv("CLATCH_INSTANCE_ID", raising=False)
    monkeypatch.delenv("CLATCH_PROTOCOL_VERSION", raising=False)
    with pytest.raises(ClatchEnvError):
        ControlPipe.from_env(app_id=APP_ID, protocol_version=1)
