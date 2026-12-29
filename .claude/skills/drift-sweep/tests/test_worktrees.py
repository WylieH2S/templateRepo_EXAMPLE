"""Exercise drift-sweep through its CLI against disposable Git layouts."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

SWEEP = Path(__file__).resolve().parents[1] / "sweep.sh"


class WorktreeSweep(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.env = {
            "HOME": str(self.root),
            "PATH": os.environ["PATH"],
            "GIT_CONFIG_NOSYSTEM": "1",
            "LC_ALL": "C",
        }
        self.fleet = self.root / "fleet"
        self.ordinary = self.fleet / "ordinary"
        self.linked = self.fleet / "linked tree"
        self.ordinary.mkdir(parents=True)
        self.git("init", "-q", "-b", "main")
        self.seed(self.ordinary)
        self.git("add", ".")
        self.git("-c", "user.name=fixture", "-c", "user.email=fixture@localhost",
                 "commit", "-qm", "clean fixture")
        self.git("worktree", "add", "-q", "--detach", str(self.linked))

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.ordinary, env=self.env, check=True)

    def seed(self, directory):
        (directory / "STARTUP_AI.chloeai").touch()
        for name in ("CLAUDE.md", "AGENTS.md"):
            (directory / name).write_text("| Glob | Authority |\n")

    def sweep(self, target, expected_exit, *args):
        result = subprocess.run(["bash", SWEEP, *args, target], cwd=self.root,
                                env=self.env, capture_output=True, text=True)
        self.assertEqual(result.returncode, expected_exit, result.stdout + result.stderr)
        return result

    def test_checkout_gates(self):
        clean_checks = {}
        for checkout in (self.ordinary, self.linked):
            clean = json.loads(self.sweep(checkout, 0, "--json").stdout)
            checks = clean["checks"]
            self.assertEqual(clean["failures"], 0)
            self.assertIn(("working-tree", "pass", "working tree healthy (0 lines, 0 files)"),
                          [(c["category"], c["status"], c["message"]) for c in checks])
            self.assertIn("untracked-docs", [c["category"] for c in checks if c["status"] == "pass"])
            self.assertFalse(any("not a git repo" in c["message"].lower() for c in checks))
            clean_checks[checkout] = [(c["category"], c["status"]) for c in checks]

            (checkout / "HANDOFF.md").touch()
            dirty = json.loads(self.sweep(checkout, 1, "--json", "--fail-on=untracked-docs").stdout)
            self.assertEqual(dirty["exit_failures"], 1)
            self.assertEqual([c for c in dirty["checks"] if c["status"] == "fail"], [
                {"category": "untracked-docs", "status": "fail", "message": "untracked: HANDOFF.md"}
            ])
        self.assertEqual(clean_checks[self.ordinary], clean_checks[self.linked])

    def test_fleet_and_container(self):
        (self.linked / "HANDOFF.md").touch()
        report = self.sweep(self.fleet, 1, "--fleet", "--quiet", "--fail-on=untracked-docs")
        self.assertIn("Repos visited: 2", report.stdout)
        self.assertIn("Gated failures (exit 1): linked tree\n", report.stdout)
        refused = self.sweep(self.fleet, 2)
        self.assertIn("contains 2 git repos", refused.stderr)

    def test_outside_git(self):
        outside = self.root / "outside"
        outside.mkdir()
        self.seed(outside)
        (outside / "HANDOFF.md").touch()
        checks = json.loads(self.sweep(outside, 0, "--json").stdout)["checks"]
        self.assertTrue(any(c["category"] == "working-tree" and c["status"] == "warn"
                            and "Not a git repo" in c["message"] for c in checks))
        self.assertFalse(any(c["category"] == "untracked-docs" for c in checks))
        (outside / "CLAUDE.md").unlink()
        report = self.sweep(outside, 1, "--fail-on=claude-md")
        self.assertIn("CLAUDE.md missing", report.stdout)


if __name__ == "__main__":
    unittest.main()
