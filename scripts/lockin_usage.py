#!/usr/bin/env python3
"""Print the token use per lockin run from local Claude Code session transcripts.

Usage: python3 scripts/lockin_usage.py <path> [--json]

<path> is a session transcript (.jsonl) or a project directory with transcripts.

The cache reads of a main session are split into four phases. The keys name the
markers that start them:

before-challenger  covers Phase 1 and the plan writing of Phase 2
challenge          starts at the first challenger call
implement          starts at the first implementer call
review-and-after   starts at the first reviewer call and includes the wrap-up
                   and any follow-up work in the same session

Reads only, no network, no writes.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

PHASES = ("before-challenger", "challenge", "implement", "review-and-after")
CHALLENGER = "lowkey:lockin-plan-challenger"
IMPLEMENTER = "lowkey:lockin-implementer"
REVIEWER_PREFIX = "lowkey:lockin-reviewer"
SKILL_NAME = "lowkey:lockin"
COMMAND = "/lowkey:lockin"
COMMAND_MARKER = f"<command-name>{COMMAND}</command-name>"
ARGS_OPEN = "<command-args>"
ARGS_CLOSE = "</command-args>"
ARGS_LIMIT = 80
# Record flags of user records that the harness writes, never the user.
NOT_A_PROMPT_FLAGS = ("isSidechain", "isMeta", "isCompactSummary")
TASK_NOTIFICATION = "<task-notification>"


@dataclass
class Call:
    """One API call, merged from all records with the same message id."""

    position: int
    model: str = ""
    context: int = 0
    cache_reads: int = 0
    agents: dict[str, str] = field(default_factory=dict)  # tool_use id -> subagent type
    skill_start: bool = False
    skill_timestamp: str | None = None


@dataclass
class RunStart:
    """A place in a session that starts a lockin run."""

    position: int
    timestamp: str | None
    args: str


@dataclass
class Session:
    """The calls and run starts of one transcript file."""

    calls: list[Call]
    starts: list[RunStart]
    skipped_lines: int


@dataclass
class Subagent:
    """One subagent transcript with its meta data."""

    agent_type: str | None
    tool_use_id: str | None
    calls: list[Call]
    skipped_lines: int


def first_line(text: str) -> str:
    """Return the first line of the stripped text, cut to the args limit."""
    lines = text.strip().splitlines()
    return lines[0][:ARGS_LIMIT] if lines else ""


def as_count(value: object) -> int:
    """Return a token count, 0 for a missing or non-integer value."""
    return value if isinstance(value, int) else 0


def content_blocks(record: dict) -> list[dict]:
    """Return the top-level content blocks of a record."""
    message = record.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    if not isinstance(content, list):
        return []
    return [block for block in content if isinstance(block, dict)]


def prompt_text(record: dict) -> str | None:
    """Return the text of a human prompt record, None for every other record."""
    if record.get("type") != "user" or any(record.get(flag) is True for flag in NOT_A_PROMPT_FLAGS):
        return None
    message = record.get("message")
    if not isinstance(message, dict):
        return None
    if isinstance(message.get("content"), str):
        text = message["content"]
    else:
        blocks = content_blocks(record)
        if any(block.get("type") == "tool_result" for block in blocks):
            return None
        text = "\n".join(str(block.get("text", "")) for block in blocks if block.get("type") == "text")
    # Claude Code writes background agent results as user records; they may quote a command.
    return None if text.lstrip().startswith(TASK_NOTIFICATION) else text


def command_args(text: str) -> str | None:
    """Return the args of a lockin command in the prompt, None without a command."""
    if COMMAND_MARKER in text:
        _, opened, rest = text.partition(ARGS_OPEN)
        return first_line(rest.partition(ARGS_CLOSE)[0]) if opened else ""
    for line in text.splitlines():
        stripped = line.lstrip()
        if stripped.startswith(COMMAND):
            rest = stripped[len(COMMAND):]
            if not rest or rest[0].isspace():
                return first_line(rest)
    return None


def timestamp_of(record: dict) -> str | None:
    """Return the timestamp of a record if it has one."""
    value = record.get("timestamp")
    return value if isinstance(value, str) else None


def is_call_record(record: dict) -> bool:
    """Tell whether a record reports the usage of an API call."""
    message = record.get("message")
    return (
        record.get("type") == "assistant"
        and isinstance(message, dict)
        and isinstance(message.get("usage"), dict)
        and message.get("model") != "<synthetic>"
    )


def update_call(call: Call, record: dict) -> None:
    """Take the usage of this record and collect its Agent and Skill tool uses."""
    message = record["message"]
    usage = message["usage"]
    call.model = str(message.get("model") or "")
    call.cache_reads = as_count(usage.get("cache_read_input_tokens"))
    call.context = (
        as_count(usage.get("input_tokens"))
        + as_count(usage.get("cache_creation_input_tokens"))
        + call.cache_reads
    )
    for block in content_blocks(record):
        if block.get("type") != "tool_use":
            continue
        tool_input = block.get("input")
        if not isinstance(tool_input, dict):
            tool_input = {}
        if block.get("name") in ("Agent", "Task"):
            call.agents[str(block.get("id"))] = str(tool_input.get("subagent_type", ""))
        elif block.get("name") == "Skill" and tool_input.get("skill") == SKILL_NAME and not call.skill_start:
            call.skill_start = True
            call.skill_timestamp = timestamp_of(record)


def parse_transcript(path: Path, include_sidechain: bool) -> Session:
    """Read one transcript line by line and keep only calls and run starts."""
    calls: list[Call] = []
    calls_by_id: dict[str, Call] = {}
    starts: list[RunStart] = []
    skipped = 0
    with path.open(encoding="utf-8", errors="replace") as handle:
        for position, line in enumerate(handle):
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                record = None
            if not isinstance(record, dict):
                skipped += 1
                continue
            text = prompt_text(record)
            args = None if text is None else command_args(text)
            if args is not None:
                starts.append(RunStart(position, timestamp_of(record), args))
            if not is_call_record(record) or (record.get("isSidechain") is True and not include_sidechain):
                continue
            message_id = record["message"].get("id")
            call = calls_by_id.get(message_id) if isinstance(message_id, str) else None
            if call is None:
                call = Call(position)
                calls.append(call)
                if isinstance(message_id, str):
                    calls_by_id[message_id] = call
            update_call(call, record)
    if skipped:
        print(f"warning: {path}: skipped {skipped} invalid line(s)", file=sys.stderr)
    starts.extend(RunStart(call.position, call.skill_timestamp, "") for call in calls if call.skill_start)
    starts.sort(key=lambda start: start.position)
    return Session(calls, starts, skipped)


def parse_session(path: Path) -> Session:
    """Parse a main session transcript, without its sidechain records."""
    return parse_transcript(path, include_sidechain=False)


def read_meta(path: Path) -> tuple[str | None, str | None]:
    """Return agent type and tool_use id of a meta file, None for what is unreadable."""
    try:
        with path.open(encoding="utf-8", errors="replace") as handle:
            meta = json.load(handle)
    except (OSError, json.JSONDecodeError):
        return None, None
    if not isinstance(meta, dict):
        return None, None
    agent_type, tool_use_id = meta.get("agentType"), meta.get("toolUseId")
    if not isinstance(agent_type, str) or not isinstance(tool_use_id, str):
        return None, None
    return agent_type, tool_use_id


def parse_subagents(session_dir: Path) -> list[Subagent]:
    """Parse every subagent transcript of a session."""
    subagents = []
    for path in sorted((session_dir / "subagents").glob("agent-*.jsonl")):
        agent_type, tool_use_id = read_meta(path.with_name(f"{path.stem}.meta.json"))
        transcript = parse_transcript(path, include_sidechain=True)
        subagents.append(Subagent(agent_type, tool_use_id, transcript.calls, transcript.skipped_lines))
    return subagents


def split_runs(session: Session) -> list[tuple[RunStart, list[Call]]]:
    """Merge adjacent run starts and give every run its calls."""
    runs: list[RunStart] = []
    for start in session.starts:
        if runs and not any(runs[-1].position < call.position < start.position for call in session.calls):
            runs[-1].timestamp = runs[-1].timestamp or start.timestamp
            runs[-1].args = runs[-1].args or start.args
            continue
        runs.append(RunStart(start.position, start.timestamp, start.args))
    ends = [run.position for run in runs[1:]] + [float("inf")]
    return [
        (run, [call for call in session.calls if run.position <= call.position < end])
        for run, end in zip(runs, ends)
    ]


def marker_phase(subagent_type: str) -> str | None:
    """Return the phase that a subagent type starts, if it is a marker."""
    if subagent_type == CHALLENGER:
        return "challenge"
    if subagent_type == IMPLEMENTER:
        return "implement"
    if subagent_type.startswith(REVIEWER_PREFIX):
        return "review-and-after"
    return None


def cache_reads_by_phase(calls: list[Call]) -> dict[str, int]:
    """Add up the cache reads per phase; only the first call of each marker switches the phase."""
    totals = {phase: 0 for phase in PHASES}
    current = PHASES[0]
    started: set[str] = set()
    for call in calls:
        new_phases = {marker_phase(kind) for kind in call.agents.values()} - started
        for phase in PHASES:
            if phase in new_phases:
                current = phase
                started.add(phase)
        totals[current] += call.cache_reads
    return totals


def group_subagents(subagents: list[Subagent]) -> list[dict]:
    """Sum up agents, calls and cache reads per agent type and model."""
    groups: dict[tuple[str, str], dict] = {}
    for subagent in subagents:
        models: set[str] = set()
        for call in subagent.calls:
            key = (str(subagent.agent_type), call.model)
            group = groups.setdefault(
                key, {"type": key[0], "model": key[1], "agents": 0, "api_calls": 0, "cache_reads": 0}
            )
            if call.model not in models:
                models.add(call.model)
                group["agents"] += 1
            group["api_calls"] += 1
            group["cache_reads"] += call.cache_reads
    return [groups[key] for key in sorted(groups)]


def run_dict(name: str, number: int, start: RunStart, calls: list[Call], subagents: list[Subagent]) -> dict:
    """Build the result entry of one run."""
    return {
        "session": name,
        "run": number,
        "started": start.timestamp,
        "args": start.args,
        "main": {
            "api_calls": len(calls),
            "context_start": calls[0].context if calls else 0,
            "context_end": calls[-1].context if calls else 0,
            "cache_reads": sum(call.cache_reads for call in calls),
            "cache_reads_by_phase": cache_reads_by_phase(calls),
        },
        "subagents": group_subagents(subagents),
    }


def build_result(paths: list[Path]) -> dict:
    """Parse all sessions and return the result of every run."""
    result: dict = {"runs": [], "unmatched_subagents": 0, "skipped_lines": 0}
    for path in paths:
        session = parse_session(path)
        subagents = parse_subagents(path.with_suffix(""))
        result["skipped_lines"] += session.skipped_lines + sum(agent.skipped_lines for agent in subagents)
        matched = 0
        for number, (start, calls) in enumerate(split_runs(session), start=1):
            tool_use_ids = {tool_use_id for call in calls for tool_use_id in call.agents}
            own = [agent for agent in subagents if agent.tool_use_id in tool_use_ids]
            matched += len(own)
            result["runs"].append(run_dict(path.stem, number, start, calls, own))
        result["unmatched_subagents"] += len(subagents) - matched
    return result


def render_run(run: dict) -> list[str]:
    """Return the text lines of one run."""
    main_usage = run["main"]
    total = main_usage["cache_reads"]
    lines = [
        f"{run['session']}  run {run['run']}  started {run['started'] or 'unknown'}",
        f"  args: {run['args']}",
        f"  main session: {main_usage['api_calls']:,} API calls, "
        f"context {main_usage['context_start']:,} -> {main_usage['context_end']:,}",
        f"  cache reads main: {total:,}",
    ]
    for phase, reads in main_usage["cache_reads_by_phase"].items():
        share = 100 * reads / total if total else 0.0
        lines.append(f"    {phase:<18} {reads:>12,} {share:5.1f}%")
    lines.append("  subagents:")
    for group in run["subagents"]:
        lines.append(
            f"    {group['type']}  {group['model']}  agents {group['agents']:,}  "
            f"calls {group['api_calls']:,}  cache reads {group['cache_reads']:,}"
        )
    lines.append(f"  cache reads subagents: {sum(group['cache_reads'] for group in run['subagents']):,}")
    return lines


def render_text(result: dict) -> str:
    """Return the human readable form of the result."""
    if not result["runs"]:
        return "No lockin run found."
    text = "\n\n".join("\n".join(render_run(run)) for run in result["runs"])
    if result["unmatched_subagents"] > 0:
        text += f"\nunmatched subagents: {result['unmatched_subagents']}"
    return text


def session_paths(path: Path) -> list[Path]:
    """Return the transcripts behind a file or directory path."""
    if path.is_dir():
        paths = sorted((entry for entry in path.glob("*.jsonl") if entry.is_file()), key=lambda entry: entry.name)
        if not paths:
            raise FileNotFoundError(f"no .jsonl file in {path}")
        return paths
    if not path.is_file():
        raise FileNotFoundError(f"no such file or directory: {path}")
    return [path]


def main(argv: list[str]) -> int:
    """Run the command line tool and return its exit code."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("path", type=Path, help="session .jsonl file or project directory")
    parser.add_argument("--json", action="store_true", help="print the result as JSON")
    options = parser.parse_args(argv)
    try:
        result = build_result(session_paths(options.path))
    except OSError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2) if options.json else render_text(result))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
