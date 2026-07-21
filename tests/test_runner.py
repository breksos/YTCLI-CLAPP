"""The wired/standalone decision table of `yta app` (runner.run_app).

Mirrors the clapp-template's main.swift exactly:
- wired + no control addr        -> fatal
- wired + pipe/register failure  -> fatal
- standalone + no addr           -> idle
- standalone + dev pipe failure  -> warn, idle
"""

import pytest

from yta.clatch import runner
from yta.clatch.appinfo import ID


@pytest.fixture()
def idle_calls(monkeypatch):
    calls = []
    monkeypatch.setattr(runner, "_idle_standalone", lambda reason: calls.append(reason))
    return calls


def _wire(monkeypatch):
    monkeypatch.setenv("CLATCH_INSTANCE_TOKEN", "tok")
    monkeypatch.setenv("CLATCH_APP_ID", ID)


def _standalone(monkeypatch):
    monkeypatch.delenv("CLATCH_INSTANCE_TOKEN", raising=False)
    monkeypatch.setenv("CLATCH_STANDALONE", "1")


class _FakePipe:
    def __init__(self, register_ok):
        self._ok = register_ok
        self.served = False

    def register(self):
        return self._ok

    def serve(self):
        self.served = True


def _patch_from_env(monkeypatch, outcome):
    """outcome: a _FakePipe, None, or an exception instance to raise."""

    def fake_from_env(**kwargs):
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    monkeypatch.setattr(runner.ControlPipe, "from_env", fake_from_env)


def test_wired_without_addr_is_fatal(monkeypatch, idle_calls, capsys):
    _wire(monkeypatch)
    monkeypatch.delenv("CLATCH_CONTROL_ADDR", raising=False)
    with pytest.raises(SystemExit) as e:
        runner.run_app()
    assert e.value.code == 1
    assert "missing control pipe" in capsys.readouterr().err
    assert not idle_calls


def test_wired_connect_failure_is_fatal(monkeypatch, idle_calls):
    _wire(monkeypatch)
    _patch_from_env(monkeypatch, ConnectionRefusedError("refused"))
    with pytest.raises(SystemExit) as e:
        runner.run_app()
    assert e.value.code == 1
    assert not idle_calls


def test_wired_register_rejection_is_fatal(monkeypatch, idle_calls):
    _wire(monkeypatch)
    _patch_from_env(monkeypatch, _FakePipe(register_ok=False))
    with pytest.raises(SystemExit) as e:
        runner.run_app()
    assert e.value.code == 1
    assert not idle_calls


def test_wired_happy_path_serves(monkeypatch, idle_calls):
    _wire(monkeypatch)
    pipe = _FakePipe(register_ok=True)
    _patch_from_env(monkeypatch, pipe)
    runner.run_app()
    assert pipe.served
    assert not idle_calls


def test_standalone_without_addr_idles(monkeypatch, idle_calls):
    _standalone(monkeypatch)
    monkeypatch.delenv("CLATCH_CONTROL_ADDR", raising=False)
    runner.run_app()
    assert len(idle_calls) == 1


def test_standalone_dev_pipe_unreachable_idles(monkeypatch, idle_calls):
    _standalone(monkeypatch)
    _patch_from_env(monkeypatch, ConnectionRefusedError("no launcher listening"))
    runner.run_app()
    assert len(idle_calls) == 1


def test_standalone_dev_pipe_rejection_idles(monkeypatch, idle_calls):
    _standalone(monkeypatch)
    _patch_from_env(monkeypatch, _FakePipe(register_ok=False))
    runner.run_app()
    assert len(idle_calls) == 1
