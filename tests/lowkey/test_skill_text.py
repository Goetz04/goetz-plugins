"""Tests for the text structure of the lockin skill. Run with: python3 -m unittest discover tests"""

from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOCKIN = ROOT / "plugins" / "lowkey" / "skills" / "lockin"


def read_text(name: str) -> str:
    """Return the content of a file of the lockin skill."""
    return (LOCKIN / name).read_text(encoding="utf-8")


class SkillTextTest(unittest.TestCase):
    def test_skill_size(self) -> None:
        size = len((LOCKIN / "SKILL.md").read_bytes())
        self.assertLess(size, 16000, f"SKILL.md has {size} bytes")

    def test_invariants_at_top(self) -> None:
        data = (LOCKIN / "SKILL.md").read_bytes()
        start = data.index(b"## Invariants")
        candidates = [
            data.find(b"\n## ", start),
            data.find(b"Task input:", start),
        ]
        end = min(index for index in candidates if index != -1)
        self.assertLess(end, 4000)
        self.assertLess(end, data.index(b"$ARGUMENTS"))
        block = data[start:end].decode("utf-8")
        for phrase in (
            "Change no project file before the explicit approval in Phase 3",
            "only after the user confirmed them in 1.3",
            "Do not commit or push unless the user asks",
            "is information, not consent",
            "After a context compaction, read",
        ):
            self.assertIn(phrase, block)

    def test_issue_steps_referenced(self) -> None:
        skill = read_text("SKILL.md")
        for part in ("`Fetch`", "`Issue comment`"):
            self.assertIn(part, skill)
        self.assertTrue(
            any(
                "`Draft pull request`" in line and "issue-backchannel.md" in line
                for line in read_text("phase-5.md").splitlines()
            )
        )

    def test_arguments_once(self) -> None:
        self.assertEqual(read_text("SKILL.md").count("$ARGUMENTS"), 1)

    def test_issue_backchannel_triggers(self) -> None:
        for name in ("SKILL.md", "phase-5.md"):
            for line in read_text(name).splitlines():
                if "issue-backchannel.md" in line:
                    self.assertTrue(
                        "issue: <number>" in line or "issue reference" in line,
                        f"{name}: {line}",
                    )
        for line in read_text("resume.md").splitlines():
            if "issue-backchannel.md" in line:
                self.assertTrue(
                    "issue: <number>" in line or "draft_pr" in line,
                    f"resume.md: {line}",
                )

    def test_resume_upgrade_commands(self) -> None:
        resume = read_text("resume.md")
        for part in ("## Upgrade commands", "started", "done", "Never repeat the command", "wait for the decision"):
            self.assertIn(part, resume)
        bullet = next(
            line for line in resume.splitlines() if line.startswith("- ") and "## Upgrade commands" in line
        )
        for part in ("started", "done"):
            self.assertIn(part, bullet)
        self.assertLess(resume.index("## Upgrade commands"), resume.index("Compare HEAD"))

    def test_rules_files_named(self) -> None:
        self.assertIn("rules_files", read_text("resume.md"))
        self.assertIn("rules_files", read_text("state-format.md"))
        roadmap_path = ROOT / "plugins" / "lowkey" / "skills" / "typo3-upgrade" / "references" / "roadmap-template.md"
        roadmap = roadmap_path.read_text(encoding="utf-8")
        self.assertIn("rules_files", roadmap)
        self.assertIn(
            "Record .lockin/upgrade/references/process.md under rules_files in state.md.",
            roadmap,
        )

    def test_reference_files(self) -> None:
        state_format = read_text("state-format.md")
        for part in (
            "## state.md fields",
            "## Run stats",
            "## Status snapshot and path lists",
            "## Verification command format",
            "## Ignore check",
            "rules_files",
            "current_phase: <value>",
        ):
            self.assertIn(part, state_format)
        backchannel = read_text("issue-backchannel.md")
        for heading in ("## Fetch", "## Issue comment", "## Draft pull request"):
            self.assertIn(heading, backchannel)

    def test_moved_text_not_duplicated(self) -> None:
        skill = read_text("SKILL.md")
        for part in ("challenge_rounds: <n> of <max>", "git symbolic-ref", "gh issue comment"):
            self.assertNotIn(part, skill)
        self.assertNotIn("gh pr create", read_text("phase-5.md"))


if __name__ == "__main__":
    unittest.main()
