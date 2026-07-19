"""Golden-case tests for the claude-grep CLI.

Runs the real script as a subprocess against a tiny committed JSONL fixture
store (tests/fixtures/store). Covers first-prompt detection, AND/OR ranking,
the --json output schema, and exit codes 0/1/2.

Requires ripgrep (`rg`) on PATH, same as the tool itself.
"""
import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "scripts" / "claude-grep"
STORE = Path(__file__).resolve().parent / "fixtures" / "store"


def run(*args):
    """Invoke the CLI against the fixture store. Returns (returncode, stdout, stderr)."""
    cmd = [sys.executable, str(SCRIPT), "--root", str(STORE), "--include-current", *args]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    return proc.returncode, proc.stdout, proc.stderr


def run_json(*args):
    code, out, err = run(*args, "--json")
    return code, json.loads(out), err


@unittest.skipIf(shutil.which("rg") is None, "ripgrep (rg) not on PATH")
class ClaudeGrepTests(unittest.TestCase):
    def test_first_prompt_detection_skips_command_wrapper(self):
        # sessionAAAA's first user event is a <command-name> wrapper; the first
        # GENUINE prompt is the second user line.
        code, results, _ = run_json("auth", "refactor")
        self.assertEqual(code, 0)
        self.assertEqual(len(results), 1)
        rec = results[0]
        self.assertEqual(rec["session_id"], "sessionAAAA")
        self.assertEqual(
            rec["first_prompt"],
            "help me plan the auth refactor for the login service",
        )
        # Title comes from the summary line, not the first prompt.
        self.assertEqual(rec["title"], "auth refactor planning")

    def test_and_ranking_requires_all_terms(self):
        # AND is the default: only sessionAAAA contains BOTH "auth" and "refactor".
        # sessionBBBB has refactor but no auth; sessionCCCC has auth but no refactor.
        code, results, _ = run_json("auth", "refactor")
        self.assertEqual(code, 0)
        ids = [r["session_id"] for r in results]
        self.assertEqual(ids, ["sessionAAAA"])

    def test_or_ranking_unions_terms(self):
        # --any: union of both term hits => all three fixture sessions.
        code, results, _ = run_json("auth", "refactor", "--any")
        self.assertEqual(code, 0)
        ids = {r["session_id"] for r in results}
        self.assertEqual(ids, {"sessionAAAA", "sessionBBBB", "sessionCCCC"})
        # Ranked by descending score.
        scores = [r["score"] for r in results]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_json_output_schema(self):
        code, results, _ = run_json("auth")
        self.assertEqual(code, 0)
        self.assertTrue(results)
        expected_keys = {
            "session_id",
            "title",
            "first_prompt",
            "cwd",
            "project",
            "first_date",
            "last_date",
            "resume",
            "file",
            "score",
            "term_counts",
        }
        for rec in results:
            self.assertTrue(expected_keys.issubset(rec.keys()))
            self.assertIsInstance(rec["term_counts"], dict)
            self.assertIn("auth", rec["term_counts"])
            self.assertIsInstance(rec["score"], int)
            self.assertTrue(rec["resume"].endswith(f"claude --resume {rec['session_id']}")
                            or "claude --resume" in rec["resume"])

    def test_exit_code_0_on_match(self):
        code, _, _ = run("auth")
        self.assertEqual(code, 0)

    def test_exit_code_1_on_no_match(self):
        code, out, _ = run("zzz_no_such_term_zzz", "--json")
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(out), [])

    def test_exit_code_2_on_bad_date(self):
        code, _, err = run("auth", "--since", "not-a-date")
        self.assertEqual(code, 2)
        self.assertIn("--since", err)

    def test_exit_code_2_on_missing_root(self):
        cmd = [
            sys.executable,
            str(SCRIPT),
            "--root",
            str(STORE / "does_not_exist"),
            "auth",
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        self.assertEqual(proc.returncode, 2)


if __name__ == "__main__":
    unittest.main()
