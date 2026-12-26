"""A gateway that no messaging platform feeds warms its turn machinery after the first page.

A desktop waits for this start: the warm-up is seconds of CPU that delayed READY and its first page.
A turn that arrives before the delay runs the warm-up and waits for it.
"""
from __future__ import annotations

import asyncio
import threading
import types

import pytest

from gateway import run as gateway_run
from gateway import run_startup
from gateway.config import Platform
from gateway.run_startup import GatewayStartupMixin


class _Runner(GatewayStartupMixin):
    def __init__(self, platforms=None, secondary=None):
        self.config = types.SimpleNamespace(multiplex_profiles=False, platforms=platforms or {})
        self.adapters = {}
        self._profile_adapters = {"b": secondary or {}}
        self._startup_restore_tasks = []
        self._startup_restore_queue = []
        self._startup_restore_in_progress = True


@pytest.fixture
def warmed(monkeypatch):
    calls: list[int] = []
    monkeypatch.setattr(gateway_run, "_warm_turn_machinery_sync", lambda: calls.append(1) or 1)
    monkeypatch.setattr("agent.turn_preload.finish_boot_warmup", lambda: None)
    monkeypatch.setattr(run_startup, "_TURN_WARMUP_DELAY_SECONDS", 60)
    return calls


def _on(platform):
    return {platform: types.SimpleNamespace(enabled=True)}


def test_the_boot_does_not_wait_for_it_without_messaging(warmed):
    async def drive():
        runner = _Runner()
        assert not runner._messaging_connected()
        runner._defer_startup_warmup()
        await runner._finish_startup_restore()
        assert runner._startup_restore_in_progress is False  # the gate is open...
        assert warmed == []  # ...and nothing was warmed for it
    asyncio.run(drive())


def test_concurrent_early_turns_wait_for_a_single_warmup(monkeypatch, warmed):
    release, done = threading.Event(), []

    def _slow():
        release.wait(30)
        warmed.append(1)
        return 1

    monkeypatch.setattr(gateway_run, "_warm_turn_machinery_sync", _slow)

    async def _turn(runner):
        await runner._warm_before_turn()
        done.append(len(warmed))

    async def drive():
        runner = _Runner()
        runner._defer_startup_warmup()
        turns = [asyncio.ensure_future(_turn(runner)) for _ in range(3)]
        await asyncio.sleep(0.1)
        assert done == []  # no turn started on a cold machinery
        release.set()
        await asyncio.wait_for(asyncio.gather(*turns), 10)
        await _turn(runner)  # a later turn costs nothing

    try:
        asyncio.run(drive())
    finally:
        release.set()
    assert done == [1, 1, 1, 1]


def test_it_runs_by_itself_after_the_delay(monkeypatch, warmed):
    monkeypatch.setattr(run_startup, "_TURN_WARMUP_DELAY_SECONDS", 0)

    async def drive():
        runner = _Runner()
        runner._defer_startup_warmup()
        await asyncio.wait_for(runner._startup_warmup_timer, 10)
    asyncio.run(drive())
    assert warmed == [1]


@pytest.mark.parametrize("runner", [
    lambda: _Runner(platforms=_on(Platform.TELEGRAM)),
    lambda: _Runner(secondary={Platform.TELEGRAM: object()}),  # known only once the profiles are up
])
def test_a_messaging_platform_still_gets_a_warm_gate(warmed, runner):
    async def drive():
        gateway = runner()
        assert gateway._messaging_connected()
        gateway._defer_startup_warmup()  # the secondary case: deferred before its adapter was known
        await gateway._finish_startup_restore()
        assert warmed == [1]
    asyncio.run(drive())


def test_the_local_adapter_is_not_a_messaging_platform():
    assert not _Runner(platforms=_on(Platform.LOCAL), secondary={Platform.LOCAL: object()})._messaging_connected()
