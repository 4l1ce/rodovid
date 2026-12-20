"""PostToolUse hook: remind a session or a reading agent to hand its work over.

Every screenshot stays in the context and makes each later step dearer. The
hook counts screenshots and zooms per session and per agent and adds a short
reminder when a threshold is crossed. It never blocks anything: on any error
it prints nothing and exits with 0.
"""
import json
import os
import re
import sys
import tempfile
from pathlib import Path

SHOT_ACTIONS = {"screenshot", "zoom"}

# agent type (None = main session) -> (first threshold, step, text)
RULES = {
    None: (10, 10, (
        "Many screenshots in the main session: every one makes each later step dearer. If this is "
        "searching, reading or verifying in an archive, hand it to an agent: index-searcher for online "
        "indexes, scan-reader for scans, evidence-verifier for a blind second reading. This does not "
        "apply to approved changes in the tree or to showing something to the person."
    )),
    "scan-reader": (80, 20, (
        "You have taken many screenshots. Finish the current scan, update the notes file and return "
        "the report with «Лишилося: …» for the unread images. Do not start another scan."
    )),
    "evidence-verifier": (40, 20, (
        "You have taken many screenshots. Finish the current entry and report which entries were "
        "not verified."
    )),
}


def count_shots(tool_name: str, tool_input: dict) -> int:
    """How many images (screenshot, zoom) one tool call asks for."""
    if tool_name.endswith("__browser_batch"):
        return sum(
            a["input"].get("action") in SHOT_ACTIONS
            for a in tool_input.get("actions", [])
            if a["name"].split("__")[-1] == "computer"
        )
    if tool_name.endswith("__computer"):
        return int(tool_input.get("action") in SHOT_ACTIONS)
    return 0


def reminder(agent_type: str | None, before: int, after: int) -> str | None:
    """Text to add when the count crossed a threshold; None otherwise."""
    kind = agent_type.removeprefix("rodovid-agent:") if agent_type is not None else None
    if kind not in RULES:
        return None
    first, step, text = RULES[kind]

    def crossed(count: int) -> int:
        return max(0, (count - first) // step + 1)

    return text if crossed(after) > crossed(before) else None


def _read_count(path: Path) -> int:
    try:
        return int(path.read_text(encoding="ascii"))
    except (OSError, ValueError):
        return 0


def _write_count(path: Path, count: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_text(str(count), encoding="ascii")
    os.replace(tmp, path)


def _run(raw: bytes, state_dir: Path) -> str:
    data = json.loads(raw)
    shots = count_shots(data["tool_name"], data["tool_input"])
    if not shots:
        return ""
    agent_id = data.get("agent_id")
    key = "__".join(re.sub(r"[^A-Za-z0-9_-]", "", str(x)) for x in (data["session_id"], agent_id or "main"))
    state = state_dir / key
    before = _read_count(state)
    _write_count(state, before + shots)
    text = reminder((data.get("agent_type") or "") if agent_id else None, before, before + shots)
    if not text:
        return ""
    return json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": text}})


def run(raw: bytes, state_dir: Path) -> str:
    """JSON for stdout, or an empty string. Never raises."""
    try:
        return _run(raw, state_dir)
    except Exception:  # a reminder must never break the research
        return ""


if __name__ == "__main__":
    sys.stdout.write(run(sys.stdin.buffer.read(), Path(tempfile.gettempdir()) / "rodovid-agent-hooks"))
