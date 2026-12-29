import json
import subprocess
import tempfile
import unittest
from pathlib import Path

SWEEP = Path(__file__).resolve().parents[1] / "sweep.sh"


def row(item_id, status, *, closed=None, reason=None):
    header = dict(id=item_id, status=status, lane="fixture", capability="balanced",
                  effort="medium", raised="2026-12-29", closed=closed, reason=reason)
    return f"@docket {json.dumps(header)}\n[{item_id}] Preserve the original prose.\n"


class DocketTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name)
        subprocess.run(["git", "init", "-q", self.repo], check=True)
        (self.repo / "_waystone.chloeai").write_text("#CHLOEAI:1\n---\norient: Test\n---\n")
        (self.repo / ".repo-manager").mkdir()

    def sweep(self, text):
        (self.repo / ".repo-manager/DOCKET.chloeai").write_text("DOCKET_HEADERS=1\n" + text)
        return subprocess.run(
            ["bash", SWEEP, "--json", "--fail-on=docket-filing", self.repo],
            capture_output=True, text=True, check=False,
        )

    def test_valid_machine_headers_pass(self):
        result = self.sweep(
            "# OPEN\n" + row("D-01", "OPEN") +
            "# BLOCKED\n" + row("D-02", "BLOCKED", reason="Wy needs to confirm") +
            "# CLOSED\n" + row("D-03", "CLOSED", closed="2026-12-29", reason="Fixture complete")
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("3 row(s) have valid headers", result.stdout)

    def test_missing_and_misfiled_headers_and_missing_closure_fail(self):
        result = self.sweep(
            "# OPEN\n" + row("D-01", "BLOCKED", reason="A different dependency") +
            "[D-02] Missing header.\n" +
            "# CLOSED\n" + row("D-03", "CLOSED", closed="2026-02-31")
        )
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        checks = json.loads(result.stdout)["checks"]
        failures = [c["message"] for c in checks if c["status"] == "fail" and c["category"] == "docket-filing"]
        for fragment in ("disagrees", "missing @docket", "valid closed date", "requires a reason"):
            self.assertTrue(any(fragment in message for message in failures), failures)


if __name__ == "__main__":
    unittest.main()
