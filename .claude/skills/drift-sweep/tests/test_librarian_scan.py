import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
SCAN = SKILL / "librarian-scan.py"
SWEEP = SKILL / "sweep.sh"


class LibrarianScanTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.manager = self.root / "manager"
        self.project = self.root / "project"
        self.claude = self.root / "claude"
        for repo in (self.manager, self.project):
            subprocess.run(["git", "init", "-q", repo], check=True)
        self.store = self.manager / ".repo-manager/memories/records"
        self.store.mkdir(parents=True)
        manifest = self.manager / ".repo-manager/fleet_manifest.yaml"
        manifest.write_text(
            f'repositories:\n  - name: repoManager\n    path: "{self.manager}"\n'
            f'  - name: project\n    path: "{self.project}"\n\nworkspace_links: []\n'
        )
        self.card = self.project / "_waystone.chloeai"
        self.card.write_text("#CHLOEAI:1\n---\norient: Test\n---\n")
        (self.manager / "_waystone.chloeai").write_text("#CHLOEAI:1\n---\norient: Test\n---\n")
        self.stage(self.manager)
        self.stage(self.project)

    def stage(self, repo):
        subprocess.run(["git", "-C", repo, "add", "."], check=True)

    def record(self, memory_id, state):
        path = self.store / f"{memory_id}.json"
        path.write_text(json.dumps({
            "id": memory_id, "state": state, "relationship_waystone": "project/_waystone.chloeai",
            "created_at": "2020-01-01T00:00:00Z", "statement": "must never reach report",
        }))
        return path

    def run_scan(self, *args):
        command = ["python3", SCAN, self.manager] if not args else ["bash", SWEEP, *args, self.manager]
        return subprocess.run(command, text=True, capture_output=True,
                              env={**os.environ, "CLAUDE_CONFIG_DIR": str(self.claude)}, check=False)

    def test_clean_census_emits_dated_empty_receipt(self):
        result = self.run_scan("--librarian", "--quiet", "--fail-on=librarian-scan")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertRegex(result.stdout, r"\d{4}-\d\d-\d\dT\S+ \S+ EMPTY; 2/2 local repos, 2 cards")
        self.assertIn("0 findings, 0 unavailable inputs", result.stdout)

    def test_deleted_record_soft_fails_and_can_be_explicitly_gated(self):
        self.card.write_text("#CHLOEAI:1\n---\nmemories:\n  - 'mem-deleted' # state\n---\n")
        record = self.record("mem-deleted", "ratified")
        self.stage(self.manager)
        self.assertIn(" EMPTY;", self.run_scan().stdout)
        record.unlink()
        result = self.run_scan("--librarian", "--json", "--fail-on=librarian-scan")
        self.assertEqual(result.returncode, 0, result.stderr)
        checks = json.loads(result.stdout)["checks"]
        self.assertIn(("dangling-memory-id", "warn"), [(row["category"], row["status"]) for row in checks])
        gated = self.run_scan("--fail-on=dangling-memory-id", "--quiet")
        self.assertEqual(gated.returncode, 1, gated.stdout)
        self.assertIn("names unavailable mem-deleted", gated.stdout)

    def test_orphan_age_and_unlinked_directory(self):
        self.record("mem-waiting", "provisional")
        self.stage(self.manager)
        (self.claude / "projects/test-key/memory").mkdir(parents=True)
        result = self.run_scan()
        for category in ("orphan-record", "provisional-staleness", "unsymlinked-project-key"):
            self.assertIn(f"warn|{category}|", result.stdout)
        self.assertNotIn("must never reach report", result.stdout)

    def test_unterminated_card_frontmatter_is_incomplete(self):
        self.card.write_text("#CHLOEAI:1\n---\norient: Missing closing marker\n")
        self.assertIn(" INCOMPLETE;", self.run_scan().stdout)

    def test_missing_store_and_invalid_card_are_incomplete(self):
        self.store.rmdir()
        self.card.write_text("#CHLOEAI:1\n---\nmemories: [mem-unknown]\n---\n")
        result = self.run_scan()
        self.assertIn(" INCOMPLETE;", result.stdout)
        self.assertIn("portable memory store unavailable", result.stdout)
        self.assertIn("card or memories list could not be read", result.stdout)
        self.assertNotIn("dangling-memory-id", result.stdout)


if __name__ == "__main__":
    unittest.main()
