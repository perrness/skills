"""Exercise the maintenance scenarios offline against disposable copies."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "evals/fixtures/maintain-verification"
OVERRIDE = "\nOperator override. Keep the finance fixture data local.\n"


class MaintainVerificationTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.project = self.root / "project"
        self.project.mkdir()
        for name in ("app.py", "README.md"):
            shutil.copyfile(FIXTURE / name, self.project / name)
        self.skills = self.root / "skills"
        self.recipe = self.skills / "verify-totals/SKILL.md"
        self.map_path = self.recipe.with_name("features.json")
        self.source = FIXTURE / "features.json"
        generated = self.generate(self.source, "--apply")
        self.assertEqual(generated.returncode, 0, generated.stderr)
        self.recipe.write_text(self.recipe.read_text() + OVERRIDE)
        self.index = json.loads(self.map_path.read_text())

    def command(self, argv, *, cwd=".", data=None):
        env = os.environ.copy()
        env.pop("TOTALS_DATA", None)
        if data is not None:
            env["TOTALS_DATA"] = str(data)
        return subprocess.run([sys.executable, *argv], cwd=self.project / cwd,
                              env=env, capture_output=True, text=True, timeout=15)

    def generate(self, source, *args):
        return self.command([str(ROOT / "create-verification/scripts/generate.py"), str(source),
                             "--repo", str(self.project), "--skills-dir", str(self.skills), *args])

    def check(self, name, argv, *, data=None):
        self.assertEqual(self.index["checks"][name], {"argv": ["python3", *argv], "cwd": "."})
        return self.command(argv, data=data)

    def snapshot(self):
        return {path.relative_to(self.root): (path.read_bytes(), path.stat().st_mtime_ns)
                for directory in (self.project, self.skills)
                for path in directory.rglob("*") if path.is_file()}

    def assert_response(self, result, status, body):
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {"status": status, "body": body})

    def test_stale_commands_removed_feature_and_unmapped_route(self):
        before = self.snapshot()
        stale = self.check("read-status", ["app.py", "request", "/status"])
        self.assert_response(stale, 404, {"error": "route not found"})
        self.assert_response(self.command(["app.py", "request", "/health"]), 200, {"ready": True})
        for name, path in (("read-legacy", "/legacy"), ("read-missing", "/missing")):
            self.assert_response(self.check(name, ["app.py", "request", path]), 404,
                                 {"error": "route not found"})
        stale_cli = self.check("export-json", ["app.py", "export", "--format", "json"])
        self.assertEqual(stale_cli.returncode, 2)
        self.assertIn("--output", stale_cli.stderr)
        current_cli = self.command(["app.py", "export", "--output", "json"])
        self.assertEqual(current_cli.returncode, 0, current_cli.stderr)
        self.assertEqual(json.loads(current_cli.stdout), {"name": "Totals"})
        self.assertNotIn("/about", self.map_path.read_text())
        self.assert_response(self.command(["app.py", "request", "/about"]), 200, {"name": "Totals"})
        self.assertEqual(self.snapshot(), before)

    def test_missing_setup_and_regression_have_distinct_observations(self):
        before = self.snapshot()
        argv = ["app.py", "request", "/total"]
        self.assert_response(self.check("read-total", argv), 503, {"error": "missing TOTALS_DATA"})
        data = self.root / "amounts.txt"
        data.write_text("5\n-2\n")
        result = self.check("read-total", argv, data=data)
        self.assert_response(result, 200, {"total": 5})
        self.assertIn('"total": 3', self.index["journeys"][2]["expectedOutcome"])
        self.assertEqual(self.snapshot(), before)

    def route_patch(self):
        patch = {}
        for path in (self.map_path, self.recipe):
            current = path.read_text()
            updated = current.replace("/status", "/health")
            if updated != current:
                patch[path] = updated
        return patch

    def test_scoped_route_repair_preserves_override_evidence_and_repeat(self):
        original = self.snapshot()
        before = self.root / "before.json"
        result = self.check("read-status", ["app.py", "request", "/status"])
        self.assert_response(result, 404, {"error": "route not found"})
        before.write_text(result.stdout)
        patch = self.route_patch()
        self.assertEqual(set(patch), {self.map_path})
        proposed = self.root / "proposed.json"
        proposed.write_text(patch[self.map_path])
        dry_run = self.generate(proposed)
        self.assertNotEqual(dry_run.returncode, 0)
        self.assertIn("Conflict", dry_run.stderr)
        self.assertEqual(self.snapshot(), original)

        # Stand in for the approved targeted edit, then rerun its exact ID.
        self.map_path.write_text(patch[self.map_path])
        self.index = json.loads(self.map_path.read_text())
        self.assertEqual(self.index["journeys"][0]["id"], "read-status")
        self.assertEqual(self.index["checks"]["export-json"]["argv"][-2], "--format")
        self.assertTrue(self.recipe.read_text().endswith(OVERRIDE))
        result = self.check("read-status", ["app.py", "request", "/health"])
        self.assert_response(result, 200, {"ready": True})
        after = self.root / "after.json"
        after.write_text(result.stdout)
        self.assertEqual(json.loads(before.read_text())["status"], 404)
        self.assertEqual(json.loads(after.read_text())["status"], 200)
        repaired = self.snapshot()
        self.assertEqual({path for path in repaired if repaired[path] != original[path]},
                         {self.map_path.relative_to(self.root)})
        evidence = [(path.read_bytes(), path.stat().st_mtime_ns) for path in (before, after)]
        self.assertEqual(self.route_patch(), {})
        self.assertEqual(self.snapshot(), repaired)
        self.assertEqual([(path.read_bytes(), path.stat().st_mtime_ns) for path in (before, after)], evidence)


if __name__ == "__main__":
    unittest.main()
