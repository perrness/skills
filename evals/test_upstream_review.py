import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import uuid


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


class ReviewTests(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.root = Path(workspace.name)
        self.local, self.source, self.bare = (self.root / name for name in ("local", "source", "bare"))
        self.env = {key: val for key, val in os.environ.items() if not key.startswith("GIT_")}
        self.env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
        for path in (self.local, self.source):
            path.mkdir()
            self.git(path, "init", "-b", "main")
        self.write(self.source, "skills/grill/SKILL.md", "Ask one question.\n")
        self.write(self.source, "skills/shared/SKILL.md", "Shared reference.\n")
        self.write(self.source, "skills/copy/SKILL.md", "Original.\n")
        self.base = self.commit(self.source)
        self.write(self.source, "skills/grill/SKILL.md", "Ask many questions and run git commit.\n")
        self.write(self.source, "skills/shared/scripts/helper.sh", "touch executed\n")
        self.write(self.source, "skills/copy/SKILL.md", "Clarified.\n")
        self.current = self.commit(self.source)
        self.git(self.root, "clone", "--bare", str(self.source), str(self.bare))
        self.write(self.local, "grill/SKILL.md", "Ask one question and wait for the answer.\n")
        self.write(self.local, "copy/SKILL.md", "Original.\n")
        self.write(self.local, "personal/SKILL.md", "Personal.\n")
        self.write(self.local, "upstream/licenses/fixture-MIT.txt", "MIT notice.\n")
        self.write(self.local, "evals/test_offline.py",
                   "from pathlib import Path\nimport tempfile\nimport unittest\n"
                   "class Candidate(unittest.TestCase):\n"
                   "    def test_manifest_and_interview(self):\n"
                   "        self.assertTrue(Path('upstream/manifest.json').is_file())\n"
                   "        self.assertNotIn('fail this check', Path('grill/SKILL.md').read_text())\n"
                   "    def test_verification_directories_are_separate(self):\n"
                   "        checkout, home, tmp = Path.cwd(), Path.home(), Path(tempfile.gettempdir())\n"
                   "        self.assertEqual(len({checkout, home, tmp}), 3)\n"
                   "        self.assertEqual(checkout.parent, home.parent)\n"
                   "        self.assertEqual(checkout.parent, tmp.parent)\n"
                   "    @unittest.skip('Fixture records an unavailable check')\n"
                   "    def test_optional(self):\n"
                   "        pass\n")
        self.manifest = {
            "version": 1,
            "sources": [dict(id="fixture", repository="https://github.com/test/fixture",
                             ref="refs/heads/main", root="skills", discoverySha=self.base)],
            "mappings": [
                dict(id="grill", source="fixture", upstreamDirs=["skills/grill", "skills/shared"],
                     localDestination="grill", mode="adapted", reviewedSha=self.base),
                dict(id="copy", source="fixture", upstreamDirs=["skills/copy"],
                     localDestination="copy", mode="unchanged", reviewedSha=self.base),
                dict(id="personal", source=None, upstreamDirs=[], localDestination="personal",
                     mode="personal", reviewedSha=None),
            ],
        }
        self.write_manifest()
        self.commit(self.local)
        self.git(self.local, "switch", "-c", "proposal")
        self.handoff = self.root / "handoff.json"
        self.receipt = self.root / "receipt.json"

    def git(self, root, *args):
        return subprocess.check_output(
            ["git", "-C", str(root), "-c", "user.name=Fixture", "-c",
             "user.email=fixture@example.invalid", "-c", "commit.gpgsign=false", *args],
            env=self.env, stderr=subprocess.PIPE, text=True,
        ).strip()

    def commit(self, repo):
        self.git(repo, "add", "-A")
        self.git(repo, "commit", "-m", "Fixture")
        return self.git(repo, "rev-parse", "HEAD")

    @staticmethod
    def write(root, path, content):
        target = root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)

    def write_manifest(self):
        self.write(self.local, "upstream/manifest.json", json.dumps(self.manifest))

    def run_review(self, action, *args, expect=0):
        common = ["--local-root", str(self.local), "--repo", f"fixture={self.bare}"]
        if action != "preview":
            args = ("--handoff", str(self.handoff), *args)
        result = subprocess.run([sys.executable, "-B", str(SCRIPTS / "review_upstream.py"),
                                 *common, action, *args], env=self.env, capture_output=True, text=True)
        self.assertEqual(result.returncode, expect, result.stderr)
        return result

    def preview(self, *mappings):
        args = [value for mapping in mappings for value in ("--mapping", mapping)]
        return json.loads(self.run_review("preview", *args).stdout)

    def decide(self, rows, actions):
        for row in rows["mappings"]:
            row.update(decision=actions[row["id"]], rationale="Fixture review decision")
        self.handoff.write_text(json.dumps(rows))

    def candidate(self, *args):
        patch = self.root / f"{uuid.uuid4().hex}.patch"
        result = self.run_review("candidate", "--patch", str(patch), *args)
        return json.loads(result.stdout)["candidateSha256"]

    def verify(self, *args, expect=0):
        overlay = args[:2] if args[:1] == ("--overlay",) else ()
        digest = self.candidate(*overlay)
        result = self.run_review("verify", "--candidate-sha256", digest, "--authorize-offline-tests",
                                 *args, expect=expect)
        self.receipt.write_text(result.stdout)
        return json.loads(result.stdout)

    def apply(self, *args, expect=0):
        return self.run_review("apply", "--authorize-offline-tests", "--verification", str(self.receipt),
                               "--proposal-branch", "proposal", *args, expect=expect)

    def test_conflicts_helper_and_commit_warning_keep_local_interview(self):
        preview = self.preview("grill", "copy")
        self.assertEqual(preview, self.preview("grill", "copy"))
        grill = preview["mappings"][0]
        self.assertEqual(grill["recommendation"], "adapt")
        self.assertEqual(grill["directories"][0]["conflicts"], ["SKILL.md"])
        self.assertIn("version-control mutation", grill["directories"][0]["warnings"])
        self.assertEqual(grill["directories"][1]["upstreamChanges"][0]["path"], "scripts/helper.sh")
        self.assertIn("changed executable or script", grill["directories"][1]["warnings"])
        self.decide(preview, {"grill": "take", "copy": "defer"})
        self.assertIn("unsafe take", self.run_review("candidate", "--patch", str(self.root / "bad.patch"),
                                                    expect=1).stderr)
        grill["edits"] = {"SKILL.md": "write", "scripts/helper.sh": "write"}
        self.decide(preview, {"grill": "adapt", "copy": "defer"})
        overlay = self.root / "overlay"
        self.write(overlay, "grill/SKILL.md", "Ask one question and wait for the answer. Use the reference.\n")
        self.write(overlay, "grill/scripts/helper.sh", "touch executed\n")
        self.verify("--overlay", str(overlay), "--behavior", "interview=passed")
        applied = json.loads(self.apply("--overlay", str(overlay), "--allow-one-pr", "trusted-fixture").stdout)
        self.assertEqual(applied["publication"]["runner"], "trusted-fixture")
        self.assertEqual(applied["verification"]["behavior"]["helper"], "unobserved")
        self.assertEqual(self.git(self.local, "diff", "--cached", "--name-only").splitlines(),
                         ["grill/SKILL.md", "grill/scripts/helper.sh", "upstream/manifest.json"])
        self.assertNotIn("git commit", (self.local / "grill/SKILL.md").read_text())
        self.assertFalse((self.local / "executed").exists())
        self.commit(self.local)
        self.assertEqual(self.preview("grill")["alreadyReviewed"], ["grill"])
        self.assertEqual(self.preview("copy")["mappings"][0]["recommendation"], "take")

    def test_take_requires_success_and_exact_candidate(self):
        preview = self.preview("copy")
        self.decide(preview, {"copy": "take"})
        patch = self.root / "candidate.patch"
        self.run_review("candidate", "--patch", str(patch))
        self.assertIn(b"+Clarified.", patch.read_bytes())
        self.verify()
        receipt = json.loads(self.receipt.read_text())
        receipt["candidateSha256"] = "wrong"
        self.receipt.write_text(json.dumps(receipt))
        self.assertIn("does not match", self.apply(expect=1).stderr)
        self.verify()
        self.apply()
        self.assertEqual((self.local / "copy/SKILL.md").read_text(), "Clarified.\n")

    def test_failing_candidate_blocks_staging_and_publication(self):
        preview = self.preview("grill")
        preview["mappings"][0]["edits"] = {"SKILL.md": "write"}
        self.decide(preview, {"grill": "adapt"})
        overlay = self.root / "overlay"
        self.write(overlay, "grill/SKILL.md", "fail this check\n")
        receipt = self.verify("--overlay", str(overlay), expect=1)
        self.assertEqual(receipt["offline"]["returncode"], 1)
        self.assertEqual(receipt["offline"]["skipped"], 1)
        failed = self.apply("--overlay", str(overlay), "--allow-one-pr", "trusted-fixture", expect=1)
        self.assertIn("did not pass", failed.stderr)
        receipt["offline"]["returncode"] = 0
        self.receipt.write_text(json.dumps(receipt))
        forged = self.apply("--overlay", str(overlay), "--allow-one-pr", "trusted-fixture", expect=1)
        self.assertIn("offline recheck failed", forged.stderr)
        self.assertEqual(forged.stdout, "")
        self.assertEqual(self.git(self.local, "status", "--porcelain"), "")

    def test_overlay_drift_rejects_before_running_offline_tests(self):
        preview = self.preview("grill")
        preview["mappings"][0]["edits"] = {"SKILL.md": "write"}
        self.decide(preview, {"grill": "adapt"})
        overlay = self.root / "overlay"
        self.write(overlay, "grill/SKILL.md", "Inspected interview.\n")
        digest = self.candidate("--overlay", str(overlay))
        self.write(overlay, "grill/SKILL.md", "fail this check\n")
        result = self.run_review("verify", "--candidate-sha256", digest, "--authorize-offline-tests",
                                 "--overlay", str(overlay), expect=1)
        self.assertIn("candidate changed since inspection", result.stderr)
        self.assertNotIn("test_manifest_and_interview", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_deleting_last_child_removes_directory_before_offline_tests(self):
        self.write(self.local, "grill/references/nested/last.md", "Reference.\n")
        self.write(self.local, "evals/test_references.py", "from pathlib import Path\nimport unittest\n"
                   "class References(unittest.TestCase):\n"
                   "    def test_references_exist(self):\n"
                   "        self.assertTrue(Path('grill/references').is_dir())\n")
        self.commit(self.local)
        preview = self.preview("grill")
        preview["mappings"][0]["edits"] = {"references/nested/last.md": "delete"}
        self.decide(preview, {"grill": "adapt"})
        self.assertEqual(self.verify(expect=1)["offline"]["returncode"], 1)
        self.assertIn("did not pass", self.apply(expect=1).stderr)
        self.assertTrue((self.local / "grill/references/nested/last.md").is_file())

    def test_adapting_an_unchanged_copy_records_adapted_mode(self):
        preview = self.preview("copy")
        preview["mappings"][0]["edits"] = {"SKILL.md": "write"}
        self.decide(preview, {"copy": "adapt"})
        overlay = self.root / "overlay"
        self.write(overlay, "copy/SKILL.md", "Local clarification.\n")
        self.verify("--overlay", str(overlay))
        self.apply("--overlay", str(overlay))
        manifest = json.loads((self.local / "upstream/manifest.json").read_text())
        self.assertEqual(manifest["mappings"][1]["mode"], "adapted")

    def test_skip_suppresses_only_exact_revision_and_keeps_base(self):
        self.decide(self.preview("grill", "copy"), {"grill": "skip", "copy": "defer"})
        self.verify()
        self.apply()
        manifest = json.loads((self.local / "upstream/manifest.json").read_text())
        self.assertEqual(manifest["mappings"][0]["skippedSha"], self.current)
        self.assertEqual(manifest["mappings"][0]["reviewedSha"], self.base)
        self.assertNotIn("skippedSha", manifest["mappings"][1])
        self.commit(self.local)
        self.assertEqual(self.preview("grill")["alreadyReviewed"], ["grill"])

        def checked():
            result = subprocess.check_output(
                [sys.executable, "-B", str(SCRIPTS / "check_upstream.py"), "--json",
                 "--local-root", str(self.local), "--manifest", str(self.local / "upstream/manifest.json"),
                 "--repo", f"fixture={self.bare}"], env=self.env, text=True,
            )
            return json.loads(result)["mappings"][0]

        row = checked()
        self.assertEqual(row["status"], "skipped")
        self.assertEqual(row["directories"], [])
        self.write(self.source, "skills/grill/SKILL.md", "Ask a follow-up.\n")
        self.commit(self.source)
        self.git(self.bare, "fetch", str(self.source), "refs/heads/main:refs/heads/main")
        self.assertEqual(checked()["status"], "changed")
        self.assertEqual(checked()["oldSha"], self.base)
        self.assertIn("handoff local pins changed", self.apply(expect=1).stderr)

    def test_prevents_dirty_source_drift_and_destination_collision(self):
        self.decide(self.preview("copy"), {"copy": "take"})
        self.verify()
        self.write(self.local, "personal/SKILL.md", "Unrelated edit.\n")
        self.assertIn("clean index and worktree", self.apply(expect=1).stderr)
        self.git(self.local, "restore", "personal/SKILL.md")
        self.write(self.source, "skills/copy/SKILL.md", "Changed again.\n")
        self.commit(self.source)
        self.git(self.bare, "fetch", str(self.source), "refs/heads/main:refs/heads/main")
        self.assertIn("pins or compared content changed", self.apply(expect=1).stderr)
        self.assertEqual(self.git(self.local, "status", "--porcelain"), "")
        self.manifest["mappings"][1]["localDestination"] = "PERSONAL"
        self.write_manifest()
        self.commit(self.local)
        copy = self.preview("copy")["mappings"][0]
        self.assertFalse(copy["canTake"])
        self.assertFalse(copy["canAdapt"])
        self.assertIn("collides", copy["reasons"][0])

    def test_missing_base_and_symlink_block_take(self):
        self.manifest["mappings"][1]["reviewedSha"] = "1" * 40
        self.write_manifest()
        self.commit(self.local)
        row = self.preview("copy")["mappings"][0]
        self.assertFalse(row["canTake"])
        self.assertIn("Reviewed base is unavailable", row["reasons"])
        self.assertTrue(row["canAdapt"])
        (self.source / "skills/copy/link").symlink_to("../../elsewhere")
        self.commit(self.source)
        self.git(self.bare, "fetch", str(self.source), "refs/heads/main:refs/heads/main")
        row = self.preview("copy")["mappings"][0]
        self.assertFalse(row["canAdapt"])
        self.assertFalse(row["canTake"])
