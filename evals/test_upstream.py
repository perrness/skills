import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


CHECKER = Path(__file__).resolve().parents[1] / "scripts" / "check_upstream.py"


class UpstreamTests(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.root = Path(workspace.name)
        self.git_env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        self.git_env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
        self.local = self.root / "local"
        self.matt = self.root / "matt"
        self.cursor = self.root / "cursor"
        for repo in (self.local, self.matt, self.cursor):
            repo.mkdir()
            self.git(repo, "init", "-b", "main")
        for item in ("grill", "docs", "personal"):
            self.write(self.local, f"{item}/SKILL.md", f"Local {item}\n")
        self.commit(self.local)
        self.write(self.matt, "skills/grill/SKILL.md", "Upstream interview\n")
        self.write(self.matt, "skills/docs/SKILL.md", "Upstream docs\n")
        self.write(self.matt, "skills/shared/SKILL.md", "Shared process\n")
        self.write(self.matt, "skills/shared/references/guide.md", "Before\n")
        self.write(self.matt, "skills/shared/scripts/helper.sh", "exit 42\n")
        self.write(self.matt, "skills/obsolete/SKILL.md", "Obsolete\n")
        self.write(self.matt, "skills/discovery-only/SKILL.md", "Discovery only\n")
        matt_sha = self.commit(self.matt)
        self.write(self.cursor, "pstack/skills/no-prose/SKILL.md", "No prose\n")
        cursor_sha = self.commit(self.cursor)

        def source(name, repo, root, sha):
            return dict(id=name, repository=f"https://github.com/fixtures/{repo}",
                        ref="refs/heads/main", root=root, discoverySha=sha)

        def mapping(name, source_id, dirs, local, mode, sha):
            return dict(id=name, source=source_id, upstreamDirs=dirs,
                        localDestination=local, mode=mode, reviewedSha=sha)

        self.manifest = {
            "version": 1,
            "sources": [source("matt", "matt", "skills", matt_sha),
                        source("pstack", "cursor", "pstack", cursor_sha)],
            "mappings": [
                mapping("grill", "matt", ["skills/grill", "skills/shared"], "grill", "adapted", matt_sha),
                mapping("docs", "matt", ["skills/docs", "skills/shared"], "docs", "adapted", matt_sha),
                mapping("obsolete", "matt", ["skills/obsolete"], None, "watch-only", matt_sha),
                mapping("no-prose", "pstack", ["pstack/skills/no-prose"], None, "watch-only", cursor_sha),
                mapping("personal", None, [], "personal", "personal", None),
            ],
        }

    def git(self, repo, *args):
        return subprocess.check_output(
            ["git", "-C", str(repo), "-c", "user.name=Fixture",
             "-c", "user.email=fixture@example.invalid", "-c", "commit.gpgsign=false", *args],
            text=True, stderr=subprocess.PIPE, env=self.git_env,
        ).strip()

    @staticmethod
    def write(repo, name, contents):
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(contents)

    def commit(self, repo):
        self.git(repo, "add", "--all")
        self.git(repo, "commit", "-m", "fixture")
        return self.git(repo, "rev-parse", "HEAD")

    def run_checker(self, *, omit=(), human=False, save_manifest=True):
        manifest = self.root / "manifest.json"
        if save_manifest:
            manifest.write_text(json.dumps(self.manifest))
        args = [sys.executable, "-B", str(CHECKER), "--manifest", str(manifest),
                "--local-root", str(self.local)]
        if not human:
            args.append("--json")
        for name, repo in (("matt", self.matt), ("pstack", self.cursor)):
            if name not in omit:
                bare = self.root / f"{name}.git"
                if bare.exists():
                    self.git(bare, "fetch", str(repo), "refs/heads/main:refs/heads/main")
                else:
                    self.git(self.root, "clone", "--bare", str(repo), str(bare))
                args.extend(("--repo", f"{name}={bare}"))
        return subprocess.run(args, capture_output=True, text=True)

    def test_identical_runs_read_nothing_into_baselines_or_skills(self):
        original = (self.local / "grill/SKILL.md").read_bytes()
        manifest = self.root / "manifest.json"
        manifest.write_text(json.dumps(self.manifest, indent=2) + "\n")
        original_manifest = manifest.read_bytes()
        self.write(self.matt, "skills/new-candidate/SKILL.md", "Discovery\n")
        new_sha = self.commit(self.matt)
        first = self.run_checker(save_manifest=False)
        self.assertEqual(manifest.read_bytes(), original_manifest)
        repeat = self.run_checker(save_manifest=False)
        self.assertEqual((first.returncode, repeat.returncode), (0, 0))
        self.assertEqual(first.stdout, repeat.stdout)
        self.assertEqual(manifest.read_bytes(), original_manifest)
        self.assertEqual((self.local / "grill/SKILL.md").read_bytes(), original)
        self.assertEqual(self.git(self.local, "status", "--porcelain"), "")
        report = json.loads(first.stdout)
        self.assertEqual(report["version"], 1)
        self.assertEqual(report["localSha"], self.git(self.local, "rev-parse", "HEAD"))
        self.assertEqual(report["errors"], [])
        self.assertEqual(report["sources"][0]["newSha"], new_sha)
        self.assertEqual(report["sources"][0]["oldSha"], self.manifest["sources"][0]["discoverySha"])
        self.assertEqual(report["sources"][0]["newSkills"][0]["path"], "skills/new-candidate")
        self.assertEqual(report["mappings"][0]["status"], "unchanged")
        self.assertEqual(report["mappings"][0]["localStatus"], "clean")

    def test_first_review_is_distinct_from_an_unchanged_mapping(self):
        self.manifest["mappings"][0]["reviewedSha"] = None
        result = self.run_checker()
        self.assertEqual(result.returncode, 0, result.stderr)
        mapping = json.loads(result.stdout)["mappings"][0]
        self.assertEqual(mapping["status"], "first-review")
        self.assertIsNone(mapping["oldSha"])
        self.assertEqual(mapping["directories"][0]["files"][0]["status"], "added")

    def test_reference_change_affects_each_mapping_and_local_edits_are_separate(self):
        self.write(self.matt, "skills/shared/references/guide.md", "After\n")
        sha = self.commit(self.matt)
        self.write(self.local, "docs/SKILL.md", "Uncommitted edit\n")
        self.write(self.local, "docs/references/local.md", "Untracked reference\n")
        result = self.run_checker()
        self.assertEqual(result.returncode, 0, result.stderr)
        grill, docs, *_ = json.loads(result.stdout)["mappings"]
        self.assertEqual(grill["status"], "changed")
        self.assertEqual(docs["status"], "changed")
        self.assertEqual(grill["newSha"], sha)
        self.assertEqual(grill["directories"][1], docs["directories"][1])
        changed, = grill["directories"][1]["files"]
        self.assertEqual(changed["path"], "references/guide.md")
        self.assertEqual(changed["status"], "modified")
        self.assertNotEqual(changed["oldOid"], changed["newOid"])
        self.assertEqual(grill["localStatus"], "clean")
        self.assertEqual(docs["localStatus"], "edited")
        self.assertEqual([item["path"] for item in docs["localChanges"]],
                         ["SKILL.md", "references/local.md"])
        human = self.run_checker(human=True)
        self.assertIn("modified 'references/guide.md'", human.stdout)
        self.assertIn(sha, human.stdout)

    def test_mode_only_changes_and_local_edits_with_unchanged_upstream(self):
        (self.matt / "skills/shared/scripts/helper.sh").chmod(0o755)
        self.commit(self.matt)
        self.write(self.local, "personal/SKILL.md", "Local changes only\n")
        result = self.run_checker()
        self.assertEqual(result.returncode, 0, result.stderr)
        grill, _, _, no_prose, personal = json.loads(result.stdout)["mappings"]
        change, = grill["directories"][1]["files"]
        self.assertEqual(change["oldOid"], change["newOid"])
        self.assertEqual((change["oldMode"], change["newMode"]), ("100644", "100755"))
        self.assertEqual(no_prose["status"], "unchanged")
        self.assertEqual(personal["status"], "personal")
        self.assertEqual(personal["localStatus"], "edited")

    def test_exact_move_delete_and_discovery_exclude_other_plugins(self):
        (self.matt / "skills/grill").rename(self.matt / "skills/interview")
        (self.matt / "skills/discovery-only").rename(self.matt / "skills/still-discovery-only")
        shutil.rmtree(self.matt / "skills/obsolete")
        self.write(self.matt, "skills/example #new/SKILL.md", "Candidate\n")
        sha = self.commit(self.matt)
        self.write(self.cursor, "other-plugin/skills/outside/SKILL.md", "Unrelated\n")
        self.commit(self.cursor)
        result = self.run_checker()
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        matt, pstack = report["sources"]
        grill, _, obsolete, no_prose, _ = report["mappings"]
        self.assertEqual(grill["status"], "moved")
        self.assertEqual(grill["directories"][0]["movedTo"], "skills/interview")
        self.assertEqual(obsolete["status"], "deleted")
        self.assertIn(sha, matt["diffUrl"])
        self.assertEqual(matt["newSkills"], [
            {"path": "skills/example #new",
             "url": f"https://github.com/fixtures/matt/tree/{sha}/skills/example%20%23new",
             "treeOid": self.git(self.matt, "rev-parse", "HEAD:skills/example #new")},
        ])
        self.assertEqual(matt["movedSkills"], [
            {"path": "skills/discovery-only", "movedTo": "skills/still-discovery-only"},
            {"path": "skills/grill", "movedTo": "skills/interview"},
        ])
        self.assertEqual(matt["deletedSkills"], ["skills/obsolete"])
        self.assertEqual(pstack["newSkills"], [])
        self.assertNotEqual(pstack["oldSha"], pstack["newSha"])
        self.assertEqual(no_prose["status"], "unchanged")

    def test_unavailable_mapping_and_source_do_not_hide_successful_results(self):
        self.manifest["mappings"][0]["reviewedSha"] = "f" * 40
        self.manifest["sources"][0]["discoverySha"] = "e" * 40
        self.git(self.matt, "branch", "f" * 40)
        self.write(self.matt, "skills/shared/references/guide.md", "After\n")
        self.commit(self.matt)
        result = self.run_checker(omit={"pstack"})
        self.assertEqual(result.returncode, 1)
        report = json.loads(result.stdout)
        grill, docs, _, no_prose, _ = report["mappings"]
        self.assertEqual(grill["status"], "error")
        self.assertIn("unresolved revision", grill["errors"][0])
        self.assertEqual(docs["status"], "changed")
        self.assertEqual(no_prose["status"], "error")
        self.assertIsNone(no_prose["newSha"])
        self.assertIn("unresolved revision", report["sources"][0]["errors"][0])
        self.assertTrue(report["errors"])

    def test_identical_deleted_trees_make_a_move_ambiguous(self):
        shutil.copytree(self.matt / "skills/obsolete", self.matt / "skills/duplicate")
        reviewed = self.commit(self.matt)
        self.manifest["sources"][0]["discoverySha"] = reviewed
        self.manifest["mappings"][2]["reviewedSha"] = reviewed
        (self.matt / "skills/obsolete").rename(self.matt / "skills/replacement")
        shutil.rmtree(self.matt / "skills/duplicate")
        self.commit(self.matt)

        result = self.run_checker()
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        source = report["sources"][0]
        self.assertEqual(source["deletedSkills"], ["skills/duplicate", "skills/obsolete"])
        self.assertEqual(source["movedSkills"], [])
        self.assertEqual([item["path"] for item in source["newSkills"]], ["skills/replacement"])
        self.assertEqual(report["mappings"][2]["status"], "deleted")

    def test_non_utf8_git_path_reports_source_failure(self):
        def raw_git(*args, data=None):
            return subprocess.check_output(
                ["git", "-C", str(self.matt), "-c", "user.name=Fixture",
                 "-c", "user.email=fixture@example.invalid", "-c", "commit.gpgsign=false", *args],
                input=data, env=self.git_env,
            )

        blob = raw_git("rev-parse", "HEAD:skills/grill/SKILL.md").strip()
        children = raw_git("ls-tree", "-z", "HEAD:skills")
        skill_root = raw_git("mktree", "-z", data=children + b"100644 blob " + blob + b"\tbad-\xff\0")
        root = raw_git("mktree", "-z", data=b"040000 tree " + skill_root.strip() + b"\tskills\0")
        commit = raw_git("commit-tree", root.decode().strip(), "-p", "HEAD", "-m", "raw Git path")
        raw_git("update-ref", "refs/heads/main", commit.decode().strip())
        result = self.run_checker()
        self.assertEqual(result.returncode, 1, result.stderr)
        matt, pstack = json.loads(result.stdout)["sources"]
        self.assertIn("non-UTF-8 Git path", matt["errors"][0])
        self.assertEqual(pstack["errors"], [])


if __name__ == "__main__":
    unittest.main()
