import json
import subprocess
import sys
from pathlib import Path

import pytest

HOOKS = Path(__file__).parent.parent / "hooks"
SCRIPT = str(HOOKS / "screenshot_reminder.py")
sys.path.insert(0, str(HOOKS))
import screenshot_reminder as hook  # noqa: E402


def payload(shots, session="s1", agent_id=None, agent_type=None):
    data = {
        "session_id": session,
        "hook_event_name": "PostToolUse",
        "tool_name": "mcp__claude-in-chrome__browser_batch",
        "tool_input": {"actions": [{"name": "computer", "input": {"action": "zoom"}}] * shots},
    }
    if agent_id:
        data.update(agent_id=agent_id, agent_type=agent_type)
    return json.dumps(data).encode("utf-8")


def text(out):
    return json.loads(out)["hookSpecificOutput"]["additionalContext"]


def test_only_screenshots_and_zooms_are_counted():
    batch = {"actions": [{"name": "computer", "input": {"action": a}}
                         for a in ("screenshot", "zoom", "wait", "left_click")]}
    assert hook.count_shots("mcp__claude-in-chrome__browser_batch", batch) == 2
    assert hook.count_shots("mcp__claude-in-chrome__computer", {"action": "screenshot"}) == 1
    assert hook.count_shots("mcp__claude-in-chrome__computer", {"action": "key"}) == 0


def test_main_session_reminded_every_ten(tmp_path):
    outs = [hook.run(payload(1), tmp_path) for _ in range(20)]
    assert [i + 1 for i, o in enumerate(outs) if o] == [10, 20]
    assert json.loads(outs[9])["hookSpecificOutput"]["hookEventName"] == "PostToolUse"


@pytest.mark.parametrize("kind,first", [("scan-reader", 80), ("evidence-verifier", 40)])
def test_agent_thresholds(kind, first):
    assert hook.reminder(f"rodovid-agent:{kind}", first - 1, first)
    assert hook.reminder(kind, first, first + 19) is None
    assert hook.reminder(kind, first + 19, first + 20)
    assert hook.reminder(kind, 0, first - 1) is None


def test_batch_jumping_over_threshold_reminds_once(tmp_path):
    reader = dict(agent_id="a1", agent_type="rodovid-agent:scan-reader")
    assert hook.run(payload(78, **reader), tmp_path) == ""
    assert "Лишилося" in text(hook.run(payload(5, **reader), tmp_path))
    assert hook.run(payload(1, **reader), tmp_path) == ""


def test_sessions_and_agents_counted_separately(tmp_path):
    hook.run(payload(9), tmp_path)
    assert hook.run(payload(9, session="s2"), tmp_path) == ""
    assert hook.run(payload(9, agent_id="a1", agent_type="rodovid-agent:scan-reader"), tmp_path) == ""
    assert hook.run(payload(1), tmp_path) != ""


def test_two_agents_of_one_type_counted_separately(tmp_path):
    kind = "rodovid-agent:evidence-verifier"
    assert hook.run(payload(39, agent_id="a1", agent_type=kind), tmp_path) == ""
    assert hook.run(payload(39, agent_id="a2", agent_type=kind), tmp_path) == ""
    assert hook.run(payload(1, agent_id="a1", agent_type=kind), tmp_path) != ""


def test_other_agents_never_reminded():
    assert hook.reminder("rodovid-agent:source-scout", 0, 500) is None


def test_agent_without_type_is_not_the_main_session(tmp_path):
    assert hook.run(payload(50, agent_id="a1"), tmp_path) == ""


@pytest.mark.parametrize("raw", [b"", b"not json", b"[]", b'{"tool_input": null}', b"\xff\xfe"])
def test_broken_input_is_silent(raw, tmp_path):
    assert hook.run(raw, tmp_path) == ""


def test_corrupt_state_restarts_from_zero(tmp_path):
    hook.run(payload(3), tmp_path)
    for f in tmp_path.iterdir():
        f.write_bytes(b"\x00garbage")
    assert hook.run(payload(9), tmp_path) == ""
    assert hook.run(payload(1), tmp_path) != ""


def test_unusable_state_dir_is_silent(tmp_path):
    blocked = tmp_path / "file"
    blocked.write_text("x")
    assert hook.run(payload(50), blocked) == ""


def test_script_exits_zero_on_garbage():
    r = subprocess.run([sys.executable, SCRIPT], input=b"garbage", capture_output=True)
    assert (r.returncode, r.stdout, r.stderr) == (0, b"", b"")
