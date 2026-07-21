import os

import pytest

from yta.clatch import bootstrap
from yta.clatch.appinfo import ID as APP_ID


def test_wired_with_matching_id_continues(monkeypatch):
    monkeypatch.setenv("CLATCH_INSTANCE_TOKEN", "tok")
    monkeypatch.setenv("CLATCH_APP_ID", APP_ID)
    assert bootstrap.clatch_init(APP_ID) is None


def test_wired_with_mismatched_id_is_fatal(monkeypatch):
    monkeypatch.setenv("CLATCH_INSTANCE_TOKEN", "tok")
    monkeypatch.setenv("CLATCH_APP_ID", "com.other.app")
    with pytest.raises(SystemExit) as e:
        bootstrap.clatch_init(APP_ID)
    assert e.value.code == 1


def test_standalone_hatch_continues(monkeypatch):
    monkeypatch.delenv("CLATCH_INSTANCE_TOKEN", raising=False)
    monkeypatch.setenv("CLATCH_STANDALONE", "1")
    assert bootstrap.clatch_init(APP_ID) is None


def test_unwired_relaunches_through_clatch(monkeypatch):
    monkeypatch.delenv("CLATCH_INSTANCE_TOKEN", raising=False)
    monkeypatch.delenv("CLATCH_STANDALONE", raising=False)
    monkeypatch.delenv("CLATCH_BIN", raising=False)
    calls = {}

    if os.name == "nt":
        monkeypatch.setattr(
            bootstrap.subprocess, "call", lambda argv: calls.setdefault("argv", argv) and 0 or 0
        )
        with pytest.raises(SystemExit) as e:
            bootstrap.clatch_init(APP_ID)
        assert e.value.code == 0
    else:
        def fake_exec(prog, argv):
            calls["argv"] = argv
            raise SystemExit(0)  # execvp never returns on success

        monkeypatch.setattr(bootstrap.os, "execvp", fake_exec)
        with pytest.raises(SystemExit):
            bootstrap.clatch_init(APP_ID)

    assert calls["argv"] == ["clatch", "run", APP_ID]


def test_unwired_without_clatch_binary_is_fatal(monkeypatch):
    monkeypatch.delenv("CLATCH_INSTANCE_TOKEN", raising=False)
    monkeypatch.delenv("CLATCH_STANDALONE", raising=False)
    monkeypatch.setenv("CLATCH_BIN", "definitely-not-a-real-binary-12345")

    def missing(*a, **k):
        raise FileNotFoundError()

    monkeypatch.setattr(bootstrap.subprocess, "call", missing)
    monkeypatch.setattr(bootstrap.os, "execvp", missing, raising=False)
    with pytest.raises(SystemExit) as e:
        bootstrap.clatch_init(APP_ID)
    assert e.value.code == 1
