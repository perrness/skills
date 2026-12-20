"""Exercise the generator and a disposable project through their CLIs."""

from contextlib import contextmanager, redirect_stderr, redirect_stdout
import errno
import io
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch


ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "create-verification"
FIXTURE = ROOT / "evals/fixtures/create-verification"


class CreateVerificationTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name).resolve()
        self.repo = self.base / "project"
        self.repo.mkdir()
        self.home = self.base / "personal"
        self.env = {**os.environ, "HOME": str(self.home),
                    "CODEX_HOME": str(self.home / "custom-codex"),
                    "COPILOT_HOME": str(self.home / "custom-copilot")}
        self.index = SKILL / "fixtures/features.json"
        self.target = self.home / ".agents/skills/verify-notes-cli"

    def command(self, script, *args):
        return subprocess.run(
            [sys.executable, script, *args], cwd=self.repo, text=True, capture_output=True,
            env=self.env, timeout=15,
        )

    def generate(self, *args, index=None, repo=None):
        return self.command(SKILL / "scripts/generate.py", index or self.index,
                            "--repo", repo or self.repo, *args)

    def assert_success(self, result):
        self.assertEqual(result.returncode, 0, result.stderr)

    def generate_with_fault(self, operation, replacement):
        generator = SKILL / "scripts/generate.py"
        arguments = [str(generator), str(self.index), "--repo", str(self.repo),
                     "--skills-dir", str(self.target.parent), "--apply"]
        stderr = io.StringIO()
        with patch.object(sys, "argv", arguments), patch.object(os, operation, replacement):
            with redirect_stdout(io.StringIO()), redirect_stderr(stderr), self.assertRaises(SystemExit) as error:
                runpy.run_path(str(generator), run_name="__main__")
        self.assertEqual(error.exception.code, 1)
        return stderr.getvalue()

    def test_personal_preview_apply_and_repeat(self):
        preview = self.generate()
        self.assert_success(preview)
        self.assertIn('"surface": "cli"', preview.stdout)
        self.assertIn('"cleanup"', preview.stdout)
        self.assertIn(str(self.target), preview.stdout)
        self.assertFalse(self.home.exists())
        self.assert_success(self.generate("--apply"))
        self.assertEqual({file.name for file in self.target.iterdir()}, {"features.json", "SKILL.md"})
        index = json.loads((self.target / "features.json").read_text())
        self.assertTrue(all(journey["status"] == "unverified" for journey in index["journeys"]))
        recipe = self.target / "SKILL.md"
        self.assertIn("name: verify-notes-cli", recipe.read_text())
        previous = recipe.stat().st_mtime_ns
        second = self.generate("--apply")
        self.assert_success(second)
        self.assertIn("Already generated", second.stdout)
        self.assertEqual(recipe.stat().st_mtime_ns, previous)
        self.assertEqual(list(self.repo.iterdir()), [])

    def test_preserves_edited_recipe_and_blocks_links(self):
        self.assert_success(self.generate("--apply"))
        recipe = self.target / "SKILL.md"
        recipe.write_text("Hand-edited recipe")
        for flags in ([], ["--apply"]):
            result = self.generate(*flags)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Conflict", result.stderr)
            self.assertEqual(recipe.read_text(), "Hand-edited recipe")
        recipe.unlink()
        outside = self.base / "outside"
        outside.write_text("Independent file")
        recipe.symlink_to(outside)
        self.assertNotEqual(self.generate("--apply").returncode, 0)
        self.assertTrue(recipe.is_symlink())
        self.assertEqual(outside.read_text(), "Independent file")

    def test_failed_second_write_leaves_no_skill_and_allows_retry(self):
        real_fdopen = os.fdopen
        writes = []

        @contextmanager
        def fdopen(fd, mode):
            with real_fdopen(fd, mode) as stream:
                writes.append(mode)
                if len(writes) == 2:
                    def fail_after_partial_write(content):
                        stream.write(content[:20])
                        raise OSError(errno.ENOSPC, "Simulated disk full")

                    yield Mock(write=fail_after_partial_write)
                else:
                    yield stream

        stderr = self.generate_with_fault("fdopen", fdopen)
        self.assertIn("Simulated disk full", stderr)
        self.assertEqual(writes, ["wb", "wb"])
        self.assertEqual(list(self.target.parent.iterdir()), [])

        self.assert_success(self.generate("--apply"))
        self.assertIn("name: verify-notes-cli", (self.target / "SKILL.md").read_text())
        self.assertEqual(list(self.target.parent.iterdir()), [self.target])

    def test_interrupted_publication_preserves_partial_output_until_moved_aside(self):
        real_link = os.link
        destinations = []

        def link(source, destination, **kwargs):
            destinations.append(destination)
            if len(destinations) == 2:
                raise OSError(errno.ENOSPC, "Simulated publication failure")
            return real_link(source, destination, **kwargs)

        stderr = self.generate_with_fault("link", link)
        self.assertEqual(destinations, ["features.json", "SKILL.md"])
        self.assertIn("Publication stopped", stderr)
        self.assertIn(str(self.target), stderr)
        self.assertIn("Inspect the partial output", stderr)
        self.assertEqual(list(self.target.parent.iterdir()), [self.target])
        self.assertEqual(list(self.target.iterdir()), [self.target / "features.json"])
        partial_index = (self.target / "features.json").read_bytes()
        self.assertEqual(json.loads(partial_index), json.loads(self.index.read_text()))

        repeat = self.generate("--apply")
        self.assertNotEqual(repeat.returncode, 0)
        self.assertIn("Conflict", repeat.stderr)
        self.assertEqual(list(self.target.iterdir()), [self.target / "features.json"])
        self.assertEqual((self.target / "features.json").read_bytes(), partial_index)

        saved = self.target.rename(self.base / "saved-partial-output")
        self.assert_success(self.generate("--apply"))
        self.assertIn("name: verify-notes-cli", (self.target / "SKILL.md").read_text())
        self.assertEqual((saved / "features.json").read_bytes(), partial_index)

    def test_default_personal_scope_reports_native_skill_conflicts(self):
        for native in (".codex", ".copilot", "custom-codex", "custom-copilot"):
            with self.subTest(native=native):
                recipe = self.home / native / "skills/verify-notes-cli/SKILL.md"
                recipe.parent.mkdir(parents=True)
                recipe.write_text("Native recipe")
                for flags in ([], ["--apply"]):
                    result = self.generate(*flags)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(str(recipe.parent), result.stderr)
                    self.assertIn("unique project slug", result.stderr)
                    self.assertEqual(recipe.read_text(), "Native recipe")
                    self.assertFalse(self.target.parent.exists())
                self.assert_success(self.generate("--skills-dir", self.base / "explicit"))
                recipe.unlink()
                recipe.parent.rmdir()

    def test_team_location_and_unsafe_scopes(self):
        checkout = self.base / "generic"
        generator = checkout / "create-verification/scripts/generate.py"
        generator.parent.mkdir(parents=True)
        shutil.copyfile(SKILL / "scripts/generate.py", generator)
        (checkout / "scripts").mkdir()
        (checkout / "scripts/link.py").touch()
        for args, repo in (
            (["--skills-dir", self.repo / "personal"], self.repo),
            (["--skills-dir", checkout / "private"], self.repo),
            (["--team"], checkout),
            (["--skills-dir", str(self.base / "unused/../verify")], self.repo),
        ):
            with self.subTest(args=args, repo=repo):
                result = self.command(generator, self.index, "--repo", repo, "--apply", *args)
                self.assertNotEqual(result.returncode, 0)
        self.assertFalse((checkout / "private").exists())
        self.assertFalse((checkout / ".agents").exists())
        (self.repo / ".agents").symlink_to(self.base / "absent", target_is_directory=True)
        self.assertNotEqual(self.generate("--apply", "--team").returncode, 0)
        self.assertFalse((self.base / "absent").exists())
        (self.repo / ".agents").unlink()
        self.assert_success(self.generate("--apply", "--team"))
        self.assertTrue((self.repo / ".agents/skills/verify-notes-cli/SKILL.md").is_file())
        self.assertFalse(self.home.exists())

    def test_map_rejects_path_escape_and_unobserved_success(self):
        source = json.loads(self.index.read_text())
        invalid = self.base / "invalid.json"
        for path, value in (
            (("project",), "../escape"),
            (("checks", "add-note", "cwd"), "../escape"),
            (("journeys", 0, "artifacts"), ["/private/escape"]),
            (("journeys", 0, "status"), "passed"),
            (("journeys", 0, "checkNames"), ["unknown"]),
            (("journeys", 1, "id"), source["journeys"][0]["id"]),
        ):
            with self.subTest(path=path):
                copy = json.loads(json.dumps(source))
                parent = copy
                for key in path[:-1]:
                    parent = parent[key]
                parent[path[-1]] = value
                invalid.write_text(json.dumps(copy))
                self.assertNotEqual(self.generate("--apply", index=invalid).returncode, 0)
                self.assertFalse(self.home.exists())

    def test_reviewed_commands_remain_inert(self):
        index = self.base / "reviewed.json"
        source = json.loads(self.index.read_text())
        sentinel = self.base / "executed"
        source["checks"]["add-note"]["argv"] = [
            sys.executable, "-c", f"open({str(sentinel)!r}, 'w').close()"
        ]
        index.write_text(json.dumps(source))
        self.assert_success(self.generate(index=index))
        self.assert_success(self.generate("--apply", index=index))
        self.assertFalse(sentinel.exists())

    def test_ui_and_api_maps_preview_without_setup(self):
        for surface in ("ui", "api"):
            with self.subTest(surface=surface):
                index = self.base / f"{surface}.json"
                data = json.loads(self.index.read_text())
                data["setup"]["surface"] = surface
                index.write_text(json.dumps(data))
                result = self.generate(index=index)
                self.assert_success(result)
                self.assertIn(f'"surface": "{surface}"', result.stdout)
                self.assertFalse(self.home.exists())

    def test_cli_demo_records_readiness_visible_result_and_cleanup(self):
        sentinel = self.repo / "keep"
        sentinel.write_text("keep")
        for name, flags, expected in (
            ("complete", [], "passed"),
            ("second", [], "passed"),
            ("blocked", ["--python", self.base / "missing"], "blocked"),
            ("failed", ["--force-failure"], "failed"),
        ):
            with self.subTest(name=name):
                run = self.base / name
                result = self.command(FIXTURE / "verify.py", run, *flags)
                self.assertEqual(result.returncode, 0 if expected == "passed" else 1, result.stderr)
                evidence = json.loads((run / "evidence.json").read_text())
                self.assertEqual(evidence["status"], expected)
                self.assertEqual({file.name for file in run.iterdir()}, {"evidence.json"})
                if expected == "blocked":
                    self.assertIn("unavailable", evidence["blocker"])
                    self.assertEqual(evidence["steps"], [])
                else:
                    self.assertEqual(evidence["steps"][0]["stdout"], "ready\n")
                    self.assertEqual(evidence["steps"][2]["stdout"], "Pack lunch\n" if expected == "passed" else "")
                    self.assertTrue(evidence["cleaned"])
                self.assertEqual(sentinel.read_text(), "keep")
        self.assertEqual(list(self.repo.iterdir()), [sentinel])


if __name__ == "__main__":
    unittest.main()
