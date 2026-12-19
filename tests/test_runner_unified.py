"""Runner وExecutor محرّك واحد: نفس التحقق ونفس قواعد الحالة."""
from __future__ import annotations

import pytest

from kemet_ext import executor, server_runtime as sr

KEY = bytes(range(32))


def _executor(*, ok=True, tools=None):
    tools = tools or {"a": lambda **_: "تمام", "b": lambda **_: "تمام"}
    return executor.Executor(tools=tools, verifiers={name: (lambda out: ok) for name in tools})


def test_a_runner_can_use_the_executor():
    runner = sr.Runner(executor=_executor())
    job = runner.add("مهمة")
    runner.run_once(device_online=True, steps=["a"])
    assert job.status == "done" and job.verified_steps == ["a"]


def test_a_rejected_verification_pauses_through_the_executor():
    runner = sr.Runner(executor=_executor(ok=False))
    job = runner.add("مهمة")
    runner.run_once(device_online=True, steps=["a"])
    assert job.status == "paused" and job.verified_steps == []


def test_a_missing_tool_is_reported_not_silently_passed():
    runner = sr.Runner(executor=_executor(tools={"a": lambda **_: "تمام"}))
    job = runner.add("مهمة")
    runner.run_once(device_online=True, steps=["b"])
    assert job.status == "paused"


def test_a_runner_needs_either_an_executor_or_a_function():
    with pytest.raises(ValueError):
        sr.Runner()


def test_the_plain_function_path_still_works():
    runner = sr.Runner(execute=lambda job, step: True)
    job = runner.add("مهمة")
    runner.run_once(device_online=True, steps=["a"])
    assert job.status == "done"
