"""Unit tests for .github/scripts/adr-status-guard.

Run from the repository root:

    python3 -m unittest discover -s .github/scripts/tests -v

Every test builds a small git repository with one accepted ADR (0001) on `main`, and
runs the script on a branch, the way CI does.
"""

import pathlib
import subprocess
import sys
import tempfile
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parent.parent / "adr-status-guard"
OLD = "0001-call-inventory-directly"
NEW = "0002-introduce-an-event-bus"


def adr(status, supersedes="[]", body="Because.", date="2026-11-20"):
    return (
        f"---\ntitle: A decision\nstatus: {status}\ndate: {date}\n"
        f"supersedes: {supersedes}\n---\n\n{body}\n"
    )


class AdrStatusGuardTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = pathlib.Path(tmp.name)
        self.git("init", "-q", "-b", "main")
        self.commit({OLD: adr("accepted")})
        self.git("switch", "-q", "-c", "change")

    def git(self, *args):
        config = ["-c", "user.name=test", "-c", "user.email=test@example.com", "-c", "commit.gpgsign=false"]
        subprocess.run(["git", *config, *args], cwd=self.repo, check=True, capture_output=True)

    def commit(self, adrs):
        """Write (or with None, delete) the ADRs and commit them."""
        directory = self.repo / "docs/architecture/decisions"
        directory.mkdir(parents=True, exist_ok=True)
        for name, text in adrs.items():
            path = directory / f"{name}.md"
            path.unlink() if text is None else path.write_text(text, encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", "change")

    def propose_on_main(self):
        self.git("switch", "-q", "main")
        self.commit({NEW: adr("proposed", f"[{OLD}]")})
        self.git("switch", "-q", "-C", "change")

    def run_script(self, *args):
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args], cwd=self.repo, capture_output=True, text=True
        )

    def assert_passes(self):
        result = self.run_script("main")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def assert_fails(self, *messages):
        result = self.run_script("main")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertEqual(len(result.stdout.splitlines()), len(messages), result.stdout)
        for message in messages:
            self.assertIn(message, result.stdout)

    def test_no_adr_change_passes(self):
        self.commit({})
        self.assert_passes()

    def test_new_proposed_adr_passes(self):
        self.commit({NEW: adr("proposed", f"[{OLD}]")})
        self.assert_passes()

    def test_self_accepted_adr_fails(self):
        self.commit({NEW: adr("accepted", f"[{OLD}]"), OLD: adr("superseded")})
        self.assert_fails("has to arrive as 'proposed', this one is 'accepted'", "'accepted' -> 'superseded'")

    def test_accepting_in_a_later_commit_of_the_same_pull_request_fails(self):
        self.commit({NEW: adr("proposed")})
        self.commit({NEW: adr("accepted")})
        self.assert_fails("has to arrive as 'proposed'")

    def test_accepting_an_earlier_proposal_passes(self):
        self.propose_on_main()
        self.commit({NEW: adr("accepted", f"[{OLD}]"), OLD: adr("superseded")})
        self.assert_passes()

    def test_supersedes_as_a_block_list_passes(self):
        self.propose_on_main()
        self.commit({NEW: adr("accepted", f"\n  - {OLD}"), OLD: adr("superseded")})
        self.assert_passes()

    def test_superseded_by_an_unrelated_adr_fails(self):
        self.propose_on_main()
        self.commit({NEW: adr("accepted", "[]"), OLD: adr("superseded")})
        self.assert_fails("no ADR that supersedes it was accepted here")

    def test_flipping_an_accepted_adr_fails(self):
        self.commit({OLD: adr("deprecated")})
        self.assert_fails("'accepted' -> 'deprecated'")

    def test_deleting_an_adr_fails(self):
        self.commit({OLD: None})
        self.assert_fails("never deleted")

    def test_renaming_an_adr_fails(self):
        self.commit({OLD: None, "0001-renamed": adr("accepted")})
        self.assert_fails("never deleted", "has to arrive as 'proposed'")

    def test_status_in_the_body_is_ignored(self):
        self.commit({NEW: adr("accepted", body="status: proposed")})
        self.assert_fails("this one is 'accepted'")

    def test_unknown_base_is_an_error(self):
        self.assertEqual(self.run_script("no-such-rev").returncode, 2)

    def test_status_only_accepts_status_and_date(self):
        self.propose_on_main()
        self.commit({NEW: adr("accepted", f"[{OLD}]", date="2026-12-01"), OLD: adr("superseded")})
        self.assertEqual(self.run_script("--status-only", "main").returncode, 0)

    def test_status_only_rejects_other_edits(self):
        self.propose_on_main()
        for name, change in {
            "body": {NEW: adr("accepted", f"[{OLD}]", body="Something else.")},
            "supersedes": {NEW: adr("accepted", "[]")},
            "text without status": {OLD: adr("accepted", body="Rewritten.")},
            "new ADR": {"0003-another": adr("proposed")},
            "no ADR": {},
        }.items():
            with self.subTest(name):
                self.git("switch", "-q", "-C", "change", "main")
                self.commit(change)
                self.assertEqual(self.run_script("--status-only", "main").returncode, 1)


if __name__ == "__main__":
    unittest.main()
