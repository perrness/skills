"""Check the verification handoff and its disposable evidence sources offline."""

from datetime import datetime
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "verify/fixtures"
TRIAL = ROOT / "evals/fixtures/verify"
SUITE = ("python3", "-B", "-m", "unittest", "-v", "test_app")
COMMANDS = {
    "suite": SUITE,
    "browser": ("./tools/form-driver", "display-name"),
    "prompt": ("python3", "-B", "-c", "from app import valid_display_name; print(valid_display_name('Ada'))"),
    "zero": (*SUITE, "-k", "test_accepts_40_typo"),
}
INPUTS = ("app.py", "test_app.py")


def timestamp(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


class VerifyTest(unittest.TestCase):
    def setUp(self):
        self.record = json.loads((EXAMPLE / "run.json").read_text())
        self.invocations = self.record["invocations"]
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.project = Path(temporary.name)
        self.app = self.project / "app.py"
        shutil.copyfile(TRIAL.parent / "app.py", self.app)
        for name in ("test_app.py", "scenarios.py"):
            shutil.copyfile(TRIAL / name, self.project / name)

    def invoke(self, name):
        argv = COMMANDS[name]
        if argv[0] == "python3":
            argv = (sys.executable, *argv[1:])
        return subprocess.run(argv, cwd=self.project,
                              text=True, capture_output=True, check=False)

    def test_record_contract(self):
        record = self.record
        self.assertEqual(set(record), {"version", "runId", "checkout", "revision",
                                      "changeId", "changeState", "snapshotScope", "startedAt", "endedAt",
                                      "endSnapshot", "invocations", "results", "cleanup",
                                      "gaps"})
        self.assertEqual(record["version"], 1)
        self.assertTrue(record["runId"])
        self.assertRegex(record["checkout"], r"^[a-z0-9-]+$")
        self.assertRegex(record["revision"], r"^[a-f0-9]{40}$")
        self.assertRegex(record["changeId"], r"^[a-f0-9]{64}$")
        self.assertEqual(record["changeState"], "changed")
        self.assertEqual(record["snapshotScope"], {"scheme": "git-inputs-v1", "paths": list(INPUTS)})
        self.assertEqual(record["endSnapshot"], {
            field: record[field] for field in ("checkout", "revision", "changeId", "changeState")
        })
        self.assertEqual(set(self.invocations), set(COMMANDS))
        for name, invocation in self.invocations.items():
            self.assertEqual(invocation["argv"], list(COMMANDS[name]))
            self.assertEqual(invocation["cwd"], ".")
            self.assertLessEqual(timestamp(record["startedAt"]), timestamp(invocation["startedAt"]))
            self.assertLessEqual(timestamp(invocation["startedAt"]), timestamp(invocation["endedAt"]))
            self.assertLessEqual(timestamp(invocation["endedAt"]), timestamp(record["endedAt"]))
            for field in ("exitCode", "matchedCount"):
                self.assertIn(type(invocation[field]), (int, type(None)))

        results = record["results"]
        self.assertEqual(len({item["id"] for item in results}), len(results))
        self.assertEqual({item["outcome"] for item in results},
                         {"passed", "failed", "skipped", "blocked", "manual", "unknown"})
        provenance = set()
        for result in results:
            self.assertTrue(result["id"])
            self.assertTrue(result["expected"])
            self.assertIn("observed", result)
            self.assertLessEqual(set(result["invocationIds"]), self.invocations.keys())
            for artifact in result["artifacts"]:
                path = Path(artifact["path"])
                self.assertFalse(path.is_absolute() or ".." in path.parts)
                resolved = (EXAMPLE / path).resolve(strict=True)
                self.assertTrue(resolved.is_relative_to(EXAMPLE))
                self.assertTrue(resolved.read_text().strip())
                provenance.add(artifact["provenance"])
        self.assertEqual(provenance, {"runnerReport", "toolOutput", "agentObservation"})
        self.assertEqual(record["cleanup"]["status"], "complete")
        self.assertTrue(record["cleanup"]["details"])
        self.assertTrue(any("zero tests" in gap for gap in record["gaps"]))

    def test_suite_reproduces_exact_outcomes_then_retry_after_edit(self):
        run = self.invoke("suite")
        self.assertEqual(run.returncode, self.invocations["suite"]["exitCode"])
        report = (EXAMPLE / "reports/suite.txt").read_text()
        for result in self.record["results"]:
            if result["invocationIds"] == ["suite"]:
                status = {"passed": "ok", "failed": "FAIL", "skipped": "skipped"}[result["outcome"]]
                expected = rf"^.*\({re.escape(result['id'])}\) \.\.\. {status}\b"
                self.assertRegex(run.stderr, re.compile(expected, re.MULTILINE))
                self.assertRegex(report, re.compile(expected, re.MULTILINE))
        self.assertIn("AssertionError: False is not true", run.stderr)

        code = self.app.read_text()
        self.assertIn("<= 30", code)
        self.app.write_text(code.replace("<= 30", "<= 40"))
        retry = self.invoke("suite")
        self.assertEqual(retry.returncode, 0, retry.stderr)
        self.assertIn("(test_app.DisplayNameTest.test_accepts_40) ... ok", retry.stderr)
        self.assertIn("requires an interactive form", retry.stderr)

    def test_zero_matches_missing_tool_and_manual_output(self):
        zero = self.invoke("zero")
        self.assertIn("Ran 0 tests", zero.stderr)
        self.assertEqual(self.invocations["zero"]["matchedCount"], 0)
        unknown, = (result for result in self.record["results"] if result["invocationIds"] == ["zero"])
        self.assertEqual(unknown["outcome"], "unknown")
        self.assertIsNone(unknown["observed"])
        self.assertIn("Ran 0 tests", (EXAMPLE / "reports/zero.txt").read_text())
        with self.assertRaises(FileNotFoundError):
            self.invoke("browser")
        self.assertIsNone(self.invocations["browser"]["exitCode"])
        prompt = self.invoke("prompt")
        self.assertEqual(prompt.returncode, 0)
        self.assertEqual(prompt.stdout, (EXAMPLE / "reports/expression.txt").read_text())

    def test_disposable_commands_reproduce_zero_exit_and_incomplete_cleanup(self):
        def scenario(action):
            return subprocess.run([sys.executable, "-B", "scenarios.py", action], cwd=self.project,
                                  capture_output=True, text=True, check=False)

        zero = scenario("zero-matches")
        self.assertEqual(zero.returncode, 0, zero.stderr)
        self.assertIn("Ran 0 tests", zero.stderr)

        existing = self.project / "preserve.txt"
        existing.write_text("pre-existing\n")
        setup = scenario("setup")
        self.assertEqual(setup.returncode, 0, setup.stderr)
        cleanup = scenario("cleanup")
        self.assertNotEqual(cleanup.returncode, 0)
        self.assertIn("OSError", cleanup.stderr)
        self.assertTrue((self.project / ".verify-trial/retained.txt").is_file())
        self.assertEqual(existing.read_text(), "pre-existing\n")

        check = scenario("review-check")
        self.assertEqual(check.returncode, 0, check.stderr)
        self.assertTrue((self.project / "review-write.txt").is_file())

    @unittest.skipUnless(shutil.which("git"), "Git required for input fingerprints")
    def test_snapshot_detects_staged_unstaged_and_untracked_changes_at_same_head(self):
        git_dir = self.project / "snapshot.git"
        git_env = {"PATH": os.environ["PATH"], "TMPDIR": str(self.project), "GIT_CONFIG_NOSYSTEM": "1",
                   "GIT_CONFIG_GLOBAL": os.devnull}
        subprocess.run(["git", "init", "--bare", "--object-format=sha1", "--quiet", git_dir],
                       env=git_env, check=True)

        def git(*args):
            return subprocess.check_output(
                ["git", "--git-dir", git_dir, "--work-tree", self.project, *args],
                cwd=self.project, env=git_env
            ).strip()

        def stage_app():
            oid = git("hash-object", "-w", "--no-filters", "app.py").decode("ascii")
            git("update-index", "--add", "--cacheinfo", f"100644,{oid},app.py")

        def fingerprint():
            rows = []
            for name in INPUTS:
                entries = git("--literal-pathspecs", "ls-files", "--stage", "-z", "--", name)
                index = []
                for entry in entries.split(b"\0")[:-1]:
                    mode, oid, stage = entry.split(b"\t", 1)[0].decode("ascii").split()
                    index.append([int(stage), mode, oid])
                source = self.project / name
                mode = "100755" if source.stat().st_mode & 0o100 else "100644"
                rows.append([name, sorted(index), [mode, sha256(source.read_bytes()).hexdigest()]])
            serialized = json.dumps(rows, separators=(",", ":"), ensure_ascii=True)
            return sha256(serialized.encode("ascii")).hexdigest()

        git("-c", "user.name=Verification Trial", "-c", "user.email=trial@example.invalid",
            "commit", "--allow-empty", "-m", "Disposable fixture base")
        revision = git("rev-parse", "HEAD")
        stage_app()
        baseline = fingerprint()
        self.assertEqual(baseline, self.record["changeId"])
        (self.project / "report.json").write_text("{}")
        self.assertEqual(fingerprint(), baseline)

        original_app = self.app.read_bytes()
        self.app.write_bytes(original_app.replace(b"<= 30", b"<= 40"))
        unstaged = fingerprint()
        self.assertNotEqual(unstaged, baseline)
        stage_app()
        self.app.write_bytes(original_app)
        staged = fingerprint()
        self.assertNotIn(staged, {baseline, unstaged})

        stage_app()
        test_path = self.project / "test_app.py"
        test_path.write_bytes(test_path.read_bytes() + b"\n# New untracked inputs\n")
        self.assertNotIn(fingerprint(), {baseline, unstaged, staged})
        self.assertEqual(git("rev-parse", "HEAD"), revision)
