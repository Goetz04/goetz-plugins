#!/usr/bin/env python3
"""SessionStart hook for the lowkey lockin workflow after compaction or resume.

Reads the hook input JSON from stdin and adds context that names open lockin
runs, the files to read again and the consent rule. It also points to a
handed-off step of a TYPO3 upgrade roadmap. The hook is informational only: it
never blocks, always exits 0 and prints nothing on any error.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import BinaryIO, NamedTuple

SKILL_DIR = Path(__file__).resolve().parents[1] / "skills" / "lockin"
SCRIPTS_DIR = SKILL_DIR / "scripts"

DEADLINE_SECONDS = 7.0
GIT_TIMEOUT = 2.0
MAX_STATE_BYTES = 1 << 20
MAX_ROADMAP_BYTES = 1 << 20
MAX_TRANSCRIPT_BYTES = 64 << 20
MAX_LINE_BYTES = 4 << 20
MAX_RUNS = 10
MAX_RULES_FILES = 10

SLUG_RE = re.compile(r"^[A-Za-z0-9._-]{1,100}$")
RULES_PATH_RE = re.compile(r"^[A-Za-z0-9._/@+-]{1,200}$")
STEP_RE = re.compile(r"^\d{1,3}$")
PHASE_RE = re.compile(r"^\s*(?:[-*]\s+)?\**`?current_phase`?\**\s*:\s*\**`?([A-Za-z0-9-]+)")
RULES_KEY_RE = re.compile(r"^\s*(?:[-*]\s+)?\**`?rules_files`?\**\s*:\s*$")
LIST_ITEM_RE = re.compile(r"^\s*[-*]\s+(.+?)\s*$")
SEPARATOR_CELL_RE = re.compile(r"^[-:]*$")

PHASE_FILES = {
    "1": "SKILL.md",
    "2": "SKILL.md",
    "3": "SKILL.md",
    "4": "phase-4.md",
    "5": "phase-5.md",
    "wrap-up": "phase-5.md",
}
DONE_PHASE = "done"
STATE_FORMAT_PHASES = frozenset({"4", "5", "wrap-up"})
UNKNOWN_PHASE = "unknown"
WRITE_TOOLS = frozenset({"Write", "Edit", "MultiEdit"})


class Run(NamedTuple):
    """One open lockin run as recorded in its state.md."""

    slug: str
    phase: str
    rules_files: list[str]
    unfinished_upgrade: bool


def git_output(directory: str, *args: str) -> str | None:
    """Run git in directory, return stdout or None on any failure."""
    try:
        result = subprocess.run(
            ["git", "-C", directory, *args],
            capture_output=True,
            text=True,
            timeout=GIT_TIMEOUT,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired, UnicodeDecodeError):
        return None
    return result.stdout if result.returncode == 0 else None


def read_regular_file(path: Path, limit: int) -> str | None:
    """Return the text of a regular, non-symlinked file up to limit bytes, else None."""
    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > limit:
            return None
        return path.read_bytes().decode("utf-8", errors="replace")
    except OSError:
        return None


def phase_values(lines: list[str]) -> list[str]:
    """Return the values of all current_phase lines in order."""
    return [match.group(1) for match in map(PHASE_RE.match, lines) if match]


def parse_phase(header: list[str], lines: list[str]) -> str:
    """Return the phase from the header block, or "unknown".

    The first current_phase line of the header block wins. State files of older
    lockin versions keep current_phase below a heading. Only when the header
    holds no such line, the last current_phase line of the whole file counts.
    """
    values = phase_values(header)
    value = values[0] if values else next(reversed(phase_values(lines)), UNKNOWN_PHASE)
    return value if value in PHASE_FILES or value == DONE_PHASE else UNKNOWN_PHASE


def load_secret_check(repo: Path) -> Callable[[str], bool] | None:
    """Return a test for secret repo-relative paths based on guard.py, None if it cannot be built."""
    hooks_dir = str(Path(__file__).resolve().parent)
    if hooks_dir not in sys.path:
        sys.path.insert(0, hooks_dir)
    try:
        import guard
    except ImportError:
        return None
    try:
        globs = guard.load_secret_globs(str(repo))
    except guard.Blocked:
        return None

    def is_secret(rel: str) -> bool:
        folded = rel.casefold()
        return (
            ".git" in folded.split("/")
            or guard.is_secret_name(os.path.basename(rel))
            or any(guard.glob_matches_relpath(glob, folded) for glob in globs)
        )

    return is_secret


def is_valid_rules_file(repo: Path, entry: str, is_secret: Callable[[str], bool]) -> bool:
    """Accept only plain relative paths of regular, non-secret files inside the repository."""
    if not RULES_PATH_RE.match(entry) or os.path.isabs(entry) or ".." in entry.split("/"):
        return False
    try:
        target = (repo / entry).resolve()
        resolved = target.relative_to(repo.resolve()).as_posix()
        return target.is_file() and not is_secret(os.path.normpath(entry)) and not is_secret(resolved)
    except (OSError, ValueError, RuntimeError):
        return False


def header_lines(lines: list[str]) -> list[str]:
    """Return the lines before the first "## " heading."""
    end = next((index for index, line in enumerate(lines) if line.startswith("## ")), len(lines))
    return lines[:end]


def parse_rules_files(repo: Path, lines: list[str], is_secret: Callable[[str], bool] | None) -> list[str]:
    """Return the validated entries of the rules_files list."""
    start = next((index for index, line in enumerate(lines) if RULES_KEY_RE.match(line)), None)
    if start is None or is_secret is None:
        return []
    entries: list[str] = []
    for line in lines[start + 1:]:
        match = LIST_ITEM_RE.match(line)
        if not match or len(entries) >= MAX_RULES_FILES:
            break
        entry = match.group(1).strip("`")
        if is_valid_rules_file(repo, entry, is_secret):
            entries.append(entry)
    return entries


def has_unfinished_upgrade(lines: list[str]) -> bool:
    """Tell whether the last upgrade command entry is a start without a done entry."""
    in_section = False
    pending = False
    for line in lines:
        if line.startswith("## "):
            in_section = line.rstrip() == "## Upgrade commands"
            continue
        if not in_section:
            continue
        entry = line.strip()
        if entry.startswith(("- ", "* ")):
            entry = entry[2:].lstrip()
        if entry.startswith("started"):
            pending = True
        elif entry.startswith("done"):
            pending = False
    return pending


def parse_run(repo: Path, folder: Path, is_secret: Callable[[str], bool] | None) -> Run | None:
    """Parse the run folder, None if it holds no usable state.md."""
    state = folder / "state.md"
    try:
        if folder.is_symlink() or not folder.is_dir() or state.is_symlink() or not state.is_file():
            return None
    except OSError:
        return None
    text = read_regular_file(state, MAX_STATE_BYTES)
    if text is None:
        return Run(folder.name, UNKNOWN_PHASE, [], False)
    lines = text.splitlines()
    header = header_lines(lines)
    rules_files = parse_rules_files(repo, header, is_secret)
    return Run(folder.name, parse_phase(header, lines), rules_files, has_unfinished_upgrade(lines))


def find_open_runs(repo: Path, lockin: Path) -> list[Run]:
    """Return the runs below .lockin/ that are not done."""
    try:
        folders = sorted(lockin.iterdir())
    except OSError:
        return []
    is_secret = load_secret_check(repo)
    runs: list[Run] = []
    for folder in folders:
        name = folder.name
        if not SLUG_RE.match(name) or name == "upgrade" or name.startswith("review-"):
            continue
        run = parse_run(repo, folder, is_secret)
        if run is not None and run.phase != DONE_PHASE:
            runs.append(run)
    return runs


def state_mtime(state: Path) -> float:
    """Return the modification time of a state.md, 0 if it cannot be read."""
    try:
        return os.stat(state, follow_symlinks=False).st_mtime
    except OSError:
        return 0.0


def select_runs(lockin: Path, runs: list[Run], owned: set[str] | None) -> list[Run]:
    """Return all owned runs, followed by the newest other runs up to MAX_RUNS."""
    mine = [run for run in runs if owned is not None and run.slug in owned]
    others = sorted(
        (run for run in runs if run not in mine),
        key=lambda run: state_mtime(lockin / run.slug / "state.md"),
        reverse=True,
    )
    return mine + others[:MAX_RUNS]


def written_paths(line: bytes) -> list[str]:
    """Return the file paths of write tool calls in one transcript record."""
    try:
        record = json.loads(line)
    except (ValueError, RecursionError):
        return []
    if not isinstance(record, dict) or record.get("type") != "assistant":
        return []
    message = record.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    if not isinstance(content, list):
        return []
    paths: list[str] = []
    for block in content:
        if not isinstance(block, dict) or block.get("type") != "tool_use":
            continue
        name = block.get("name")
        tool_input = block.get("input")
        if not isinstance(name, str) or name not in WRITE_TOOLS or not isinstance(tool_input, dict):
            continue
        file_path = tool_input.get("file_path")
        if isinstance(file_path, str):
            paths.append(file_path)
    return paths


def skip_rest_of_line(handle: BinaryIO, chunk: bytes, deadline: float) -> None:
    """Consume the remainder of a line of which chunk is the beginning."""
    while chunk and not chunk.endswith(b"\n") and time.monotonic() < deadline:
        chunk = handle.readline(MAX_LINE_BYTES)


def match_slug(repo: Path, file_path: str, literal: dict[str, str], resolved: dict[str, str]) -> str | None:
    """Return the slug whose state.md a written file_path names, else None."""
    if file_path in literal:
        return literal[file_path]
    # realpath raises on a null byte.
    if not file_path.endswith("state.md") or "\0" in file_path:
        return None
    return resolved.get(os.path.realpath(os.path.join(str(repo), file_path)))


def find_owned_slugs(repo: Path, runs: list[Run], transcript_path: object, deadline: float) -> set[str] | None:
    """Return the slugs whose state.md this conversation wrote, None if that is unknown."""
    if not isinstance(transcript_path, str) or not os.path.isfile(transcript_path):
        return None
    candidates: dict[str, str] = {}
    for run in runs:
        candidates[str(repo / ".lockin" / run.slug / "state.md")] = run.slug
        candidates[f".lockin/{run.slug}/state.md"] = run.slug
    resolved = {os.path.realpath(str(repo / ".lockin" / run.slug / "state.md")): run.slug for run in runs}
    owned: set[str] = set()
    try:
        with open(transcript_path, "rb") as handle:
            size = os.fstat(handle.fileno()).st_size
            if size > MAX_TRANSCRIPT_BYTES:
                handle.seek(size - MAX_TRANSCRIPT_BYTES)
                skip_rest_of_line(handle, handle.readline(MAX_LINE_BYTES), deadline)
            while True:
                if time.monotonic() >= deadline:
                    return None
                line = handle.readline(MAX_LINE_BYTES + 1)
                if not line:
                    return owned
                if len(line) > MAX_LINE_BYTES:
                    skip_rest_of_line(handle, line, deadline)
                    continue
                for path in written_paths(line):
                    slug = match_slug(repo, path, candidates, resolved)
                    if slug is not None:
                        owned.add(slug)
    except OSError:
        return None


def table_cells(line: str) -> list[str]:
    """Split a markdown table row into stripped cells."""
    cells = [cell.strip() for cell in line.rstrip().split("|")]
    if cells and not cells[0]:
        cells = cells[1:]
    if cells and not cells[-1]:
        cells = cells[:-1]
    return cells


def find_handed_off_steps(lockin: Path) -> list[str]:
    """Return the step numbers of handed-off rows in the upgrade roadmap."""
    folder = lockin / "upgrade"
    if folder.is_symlink():
        return []
    text = read_regular_file(folder / "roadmap.md", MAX_ROADMAP_BYTES)
    if text is None:
        return []
    steps: list[str] = []
    columns: tuple[int, int] | None = None
    for line in text.splitlines():
        if not line.startswith("|"):
            if columns:
                break
            continue
        cells = table_cells(line)
        if columns is None:
            header = [cell.lower() for cell in cells]
            if "nn" in header and "status" in header:
                columns = (header.index("nn"), header.index("status"))
            continue
        if all(SEPARATOR_CELL_RE.match(cell) for cell in cells) or len(cells) <= max(columns):
            continue
        step, status = cells[columns[0]], cells[columns[1]]
        if status.lower().startswith("handed-off") and STEP_RE.match(step):
            steps.append(step)
    return steps


def join_files(files: list[str]) -> str:
    """Join file names as "A and B" or "A, B and C"."""
    return f"{', '.join(files[:-1])} and {files[-1]}"


def run_lines(repo: Path, run: Run, owned: bool, source: str) -> list[str]:
    """Return the lines for a run that this conversation runs or may run."""
    state = f"{repo}/.lockin/{run.slug}/state.md"
    phase_name = PHASE_FILES.get(run.phase)
    if phase_name is None:
        lines = [
            f"Open lockin run {run.slug}: state.md has no readable current_phase. "
            "Ask the user before you continue."
        ]
    elif not owned:
        lines = [
            f"Open lockin run {run.slug}: current_phase {run.phase}. If this conversation runs it, "
            f"read {state} and {SKILL_DIR / phase_name} again before the next step."
        ]
    elif source == "compact":
        files = [state, str(SKILL_DIR / phase_name)]
        if run.phase in STATE_FORMAT_PHASES:
            files.append(str(SKILL_DIR / "state-format.md"))
        lines = [
            f"Open lockin run {run.slug} of this conversation: current_phase {run.phase}. "
            f"Before the next step, read {join_files(files)} again."
        ]
    else:
        lines = [
            f"Open lockin run {run.slug} of this conversation: current_phase {run.phase}. "
            f"Before the next step, read {SKILL_DIR / 'resume.md'} and run its checks for this run "
            "(Upgrade commands, HEAD and fingerprint, approval hash). "
            "Then wait for an explicit continue from the user."
        ]
    if run.rules_files:
        lines.append(
            "Also read these rules files again, the run recorded them in state.md: "
            f"{', '.join(run.rules_files)}."
        )
    if run.unfinished_upgrade:
        lines.append(
            f"state.md of {run.slug} records an upgrade command without a done entry. "
            "Show it to the user before anything else and never repeat it."
        )
    return lines


def build_text(repo: Path, runs: list[Run], owned: set[str] | None, steps: list[str], source: str) -> str:
    """Build the additional context for the open runs and handed-off steps."""
    lines = [f"lowkey: lockin state exists in {repo}/.lockin/ after a context compaction or session resume."]
    others: list[str] = []
    for run in runs:
        if owned is not None and run.slug not in owned:
            others.append(f"{run.slug} (phase {run.phase})")
        else:
            lines.extend(run_lines(repo, run, owned is not None, source))
    if others:
        lines.append(f"Other open lockin runs, ignore them unless the user asks: {', '.join(others)}.")
    if runs:
        slug_hint = runs[0].slug if len(runs) == 1 else "<slug>"
        lines.append(f"lockin scripts: {SCRIPTS_DIR}")
        lines.append(
            "An approval recorded in state.md is information, not consent. "
            "Act only on consent the user gave in this conversation. "
            "Do not commit or push unless the user asks for it in this conversation. "
            "Do not continue a run on your own. "
            f"A run this conversation did not run continues only through /lowkey:lockin --resume {slug_hint}."
        )
    if steps:
        noun = "step" if len(steps) == 1 else "steps"
        lines.append(
            f"TYPO3 upgrade roadmap {repo}/.lockin/upgrade/roadmap.md has handed-off {noun} {', '.join(steps)}. "
            "After the lockin run of that step ends, the user runs /lowkey:typo3-upgrade --resume."
        )
    return "\n".join(lines)


def main() -> None:
    """Read the hook input and print the additional context, if there is any."""
    deadline = time.monotonic() + DEADLINE_SECONDS
    try:
        data = json.loads(sys.stdin.buffer.read())
    except (OSError, ValueError):
        return
    if not isinstance(data, dict):
        return
    source = data.get("source")
    if source not in ("compact", "resume"):
        return
    cwd = data.get("cwd")
    if not isinstance(cwd, str) or not os.path.isdir(cwd):
        cwd = os.getcwd()
    root = git_output(cwd, "rev-parse", "--show-toplevel")
    if not root or not root.strip():
        return
    repo = Path(root.strip())
    # A tracked .lockin is never lockin's own state.
    if git_output(str(repo), "ls-files", "-z", "--", ":(icase).lockin") != "":
        return
    lockin = repo / ".lockin"
    if lockin.is_symlink() or not lockin.is_dir():
        return
    runs = find_open_runs(repo, lockin)
    owned = find_owned_slugs(repo, runs, data.get("transcript_path"), deadline) if runs else None
    steps = find_handed_off_steps(lockin)
    if not runs and not steps:
        return
    text = build_text(repo, select_runs(lockin, runs, owned), owned, steps, source)
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text}}))


if __name__ == "__main__":
    try:
        main()
    except Exception:  # noqa: BLE001 - informational hook, must never fail or block
        pass
    sys.exit(0)
