"""Tests for the lockin usage script. Run with: python3 -m unittest discover tests"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "lockin_usage.py"
PROJECT = Path(__file__).resolve().parent / "fixtures" / "lockin_usage" / "project"

# msg_1 to msg_8; msg_2 has two records. The pre-run, <synthetic> and sidechain records do not count.
A_API_CALLS = 8
# msg_1: input 100 + cache creation 100 + cache read 1000
A_CONTEXT_START = 1200
# msg_8: 100 + 100 + 8000
A_CONTEXT_END = 8200
# 1000 + 2000 + ... + 8000
A_CACHE_READS = 36000
A_PHASES = {
    "before-challenger": 3000,  # msg_1, msg_2
    "challenge": 7000,  # msg_3, msg_4
    "implement": 11000,  # msg_5, msg_6
    "review-and-after": 15000,  # msg_7, msg_8
}
A_SUBAGENTS = [
    # impl1: 1 call (400); impl2: 2 calls (500, 600), one of them over two records
    {"type": "lowkey:lockin-implementer", "model": "claude-haiku-test", "agents": 2, "api_calls": 3, "cache_reads": 1500},
    # 100 + 200
    {"type": "lowkey:lockin-plan-challenger", "model": "claude-opus-test", "agents": 1, "api_calls": 2, "cache_reads": 300},
    {"type": "lowkey:lockin-reviewer", "model": "claude-sonnet-test", "agents": 1, "api_calls": 1, "cache_reads": 700},
]
# session-c msg_p2
C_CHALLENGE_READS = 2000

MARKER = "<command-name>/lowkey:lockin</command-name>"


def run_usage(*args: str) -> subprocess.CompletedProcess[str]:
    """Run the usage script with the current interpreter."""
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )


def prompt(text: str) -> dict:
    """Return a human user record."""
    return {"type": "user", "message": {"content": text}}


def call(message_id: str, cache_reads: int, content: list | None = None) -> dict:
    """Return an assistant record of one API call."""
    return {
        "type": "assistant",
        "message": {
            "id": message_id,
            "model": "claude-opus-test",
            "usage": {"cache_read_input_tokens": cache_reads},
            "content": content or [],
        },
    }


class LockinUsageTest(unittest.TestCase):
    def usage_json(self, path: Path) -> dict:
        """Run the script with --json and return the parsed result."""
        result = run_usage(str(path), "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def usage_of_records(self, records: list[dict]) -> list[dict]:
        """Write the records to a temporary session and return its runs."""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "session.jsonl"
            path.write_text("".join(json.dumps(record) + "\n" for record in records), encoding="utf-8")
            return self.usage_json(path)["runs"]

    def test_project_directory(self) -> None:
        result = self.usage_json(PROJECT)
        self.assertEqual([(run["session"], run["run"]) for run in result["runs"]], [("session-a", 1), ("session-c", 1)])
        run = result["runs"][0]
        self.assertEqual(run["args"], "--lite Example task")
        self.assertEqual(run["started"], "2026-12-01T10:00:00Z")
        self.assertEqual(
            run["main"],
            {
                "api_calls": A_API_CALLS,
                "context_start": A_CONTEXT_START,
                "context_end": A_CONTEXT_END,
                "cache_reads": A_CACHE_READS,
                "cache_reads_by_phase": A_PHASES,
            },
        )
        self.assertEqual(run["subagents"], A_SUBAGENTS)
        self.assertEqual(result["unmatched_subagents"], 1)
        self.assertEqual(result["skipped_lines"], 1)

    def test_records_of_one_message_count_once(self) -> None:
        # The exact numbers also prove that the pre-run, <synthetic> and sidechain records do not count.
        main_usage = self.usage_json(PROJECT)["runs"][0]["main"]
        self.assertEqual(sum(main_usage["cache_reads_by_phase"].values()), main_usage["cache_reads"])
        self.assertEqual(main_usage["api_calls"], A_API_CALLS)

    def test_session_without_run(self) -> None:
        path = PROJECT / "session-b.jsonl"
        result = run_usage(str(path))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("No lockin run found.", result.stdout)
        self.assertEqual(self.usage_json(path)["runs"], [])

    def test_single_file_matches_directory(self) -> None:
        single = self.usage_json(PROJECT / "session-a.jsonl")
        self.assertEqual(single["runs"], self.usage_json(PROJECT)["runs"][:1])

    def test_missing_path(self) -> None:
        result = run_usage(str(PROJECT / "missing.jsonl"))
        self.assertEqual(result.returncode, 2)
        self.assertTrue(result.stderr)

    def test_pasted_command(self) -> None:
        runs = self.usage_json(PROJECT / "session-c.jsonl")["runs"]
        self.assertEqual(len(runs), 1)
        self.assertTrue(runs[0]["args"].startswith("--lite Pasted task"), runs[0]["args"])
        self.assertEqual(runs[0]["main"]["cache_reads_by_phase"]["challenge"], C_CHALLENGE_READS)

    def test_two_runs_in_one_file(self) -> None:
        runs = self.usage_of_records(
            [prompt(MARKER), call("a", 100), call("b", 200), prompt(MARKER), call("c", 400)]
        )
        self.assertEqual([run["run"] for run in runs], [1, 2])
        self.assertEqual([run["main"]["api_calls"] for run in runs], [2, 1])
        self.assertEqual([run["main"]["cache_reads"] for run in runs], [300, 400])

    def test_adjacent_prompts_are_one_run(self) -> None:
        runs = self.usage_of_records([prompt(MARKER), prompt(MARKER), call("a", 100), call("b", 200)])
        self.assertEqual(len(runs), 1)
        self.assertEqual(runs[0]["main"]["api_calls"], 2)

    def test_skill_call_and_expansion_are_one_run(self) -> None:
        skill = {"type": "tool_use", "id": "toolu_skill", "name": "Skill", "input": {"skill": "lowkey:lockin"}}
        runs = self.usage_of_records(
            [call("before", 100), call("skill", 200, [skill]), prompt(MARKER), call("last", 400)]
        )
        self.assertEqual(len(runs), 1)
        self.assertEqual(runs[0]["main"]["api_calls"], 2)
        self.assertEqual(runs[0]["main"]["cache_reads"], 600)

    def test_harness_records_open_no_run(self) -> None:
        meta = {**prompt(MARKER), "isMeta": True}
        summary = {**prompt("Summary:\n/lowkey:lockin --lite Earlier task"), "isCompactSummary": True}
        notification = prompt("<task-notification>\nReport quotes " + MARKER + "\n</task-notification>")
        runs = self.usage_of_records(
            [prompt(MARKER), call("a", 100), meta, call("b", 200), summary, call("c", 400), notification, call("d", 800)]
        )
        self.assertEqual(len(runs), 1)
        self.assertEqual(runs[0]["main"]["api_calls"], 4)
        self.assertEqual(runs[0]["main"]["cache_reads"], 1500)

    def test_text_output(self) -> None:
        result = run_usage(str(PROJECT))
        self.assertEqual(result.returncode, 0, result.stderr)
        for phase in A_PHASES:
            self.assertIn(phase, result.stdout)
        self.assertIn("unmatched subagents: 1", result.stdout)


if __name__ == "__main__":
    unittest.main()
