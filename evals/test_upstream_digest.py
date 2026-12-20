import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

import test_upstream


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import upstream_digest as digest


class UpstreamDigestTests(unittest.TestCase):
    def setUp(self):
        self.fixture = test_upstream.UpstreamTests()
        self.addCleanup(self.fixture.doCleanups)
        self.fixture.setUp()
        self.sources = {row["id"]: (row["repository"], row["ref"])
                        for row in self.fixture.manifest["sources"]}
        self.enterContext(patch.object(digest, "SOURCES", self.sources))

    def report(self, *, omit=()):
        result = self.fixture.run_checker(omit=omit)
        self.assertEqual(result.returncode, bool(omit), result.stderr)
        return json.loads(result.stdout)

    def test_clean_and_unrelated_changes_leave_issue_alone(self):
        request = Mock()
        for change in (False, True):
            if change:
                self.fixture.write(self.fixture.cursor, "other-plugin/skills/example/SKILL.md", "Unrelated\n")
                self.fixture.commit(self.fixture.cursor)
            report = self.report()
            self.assertIn("No changes requiring review.", digest.render_summary(report))
            digest.publish_digest(digest.render_digest(report), request)
        request.assert_not_called()

    def test_new_skill_and_support_file_remain_visible_and_safe(self):
        candidate = "skills/new `@everyone <b>\u202e"
        self.fixture.write(self.fixture.matt, f"{candidate}/SKILL.md", "# Fetched Markdown\n")
        self.fixture.write(self.fixture.matt, "skills/shared/references/guide.md", "Changed\n")
        sha = self.fixture.commit(self.fixture.matt)
        report = self.report()
        report["sources"][0]["newSkills"][0]["url"] = "https://attacker.invalid"
        report["mappings"][0]["diffUrl"] = "https://attacker.invalid"
        body = digest.render_digest(report)
        self.assertIn("## Tracked skills", body)
        self.assertIn("`grill`", body)
        self.assertIn("`docs`", body)
        self.assertIn("`references/guide.md`", body)
        self.assertIn("## Upstream discoveries", body)
        self.assertIn(f"...{sha}", body)
        self.assertIn(f"/tree/{sha}/skills/new%20%60%40everyone%20%3Cb%3E%E2%80%AE", body)
        self.assertIn(r"`skills/new \u0060\u0040everyone \u003cb\u003e\u202e`", body)
        for unsafe in ("@everyone", "\u202e", "<b>", "attacker.invalid", "Fetched Markdown"):
            self.assertNotIn(unsafe, body)

    def test_publish_is_idempotent_across_pages_states_and_unrelated_commits(self):
        self.fixture.write(self.fixture.matt, "skills/new/SKILL.md", "A candidate\n")
        self.fixture.write(self.fixture.matt, "skills/new/scripts/helper.sh", "exit 0\n")
        self.fixture.commit(self.fixture.matt)
        body = digest.render_digest(self.report())
        spoof = {"user": {"login": "somebody"}, "body": body}
        pull_request = {"user": {"login": digest.BOT}, "body": body, "pull_request": {}}
        issue = {"user": {"login": digest.BOT}, "body": body.replace("\n", "\r\n"),
                 "number": 17, "state": "closed"}
        request = Mock(side_effect=[[spoof, pull_request], {}])
        digest.publish_digest(body, request)
        request.assert_any_call("POST", "", {"title": "Upstream skills digest", "body": body})
        self.fixture.write(self.fixture.matt, "README.md", "Unrelated edit\n")
        self.fixture.commit(self.fixture.matt)
        repeat = digest.render_digest(self.report())
        request = Mock(side_effect=[[spoof] * 100, [issue]])
        digest.publish_digest(repeat, request)
        self.assertEqual([call.args[:2] for call in request.call_args_list], [
            ("GET", "?state=all&per_page=100&page=1"),
            ("GET", "?state=all&per_page=100&page=2"),
        ])
        self.fixture.write(self.fixture.matt, "skills/new/scripts/helper.sh", "exit 17\n")
        new_sha = self.fixture.commit(self.fixture.matt)
        changed = digest.render_digest(self.report())
        self.assertIn(f"/tree/{new_sha}/skills/new", changed)
        request = Mock(side_effect=[[issue], {}])
        digest.publish_digest(changed, request)
        request.assert_any_call("PATCH", "/17", {"body": changed, "state": "open"})

    def test_output_never_follows_symlinks_or_replaces_files(self):
        report = self.report()
        target = self.fixture.root / "target"
        target.mkdir()
        directory_link = self.fixture.root / "directory-link"
        directory_link.symlink_to(target, target_is_directory=True)
        with self.assertRaises(OSError):
            digest.write_report(directory_link, report)
        self.assertEqual(list(target.iterdir()), [])

        output = self.fixture.root / "output"
        output.mkdir()
        file_link = output / "report.json"
        destination = target / "unrelated.json"
        destination.write_text("keep\n", encoding="utf-8")
        file_link.symlink_to(destination)
        with self.assertRaises(FileExistsError):
            digest.write_report(output, report)
        self.assertEqual(destination.read_text(encoding="utf-8"), "keep\n")

        # A file created just after the empty-directory check must also be rejected.
        with patch.object(digest.os, "listdir", return_value=[]):
            with self.assertRaises(FileExistsError):
                digest.write_report(output, report)
        self.assertEqual(destination.read_text(encoding="utf-8"), "keep\n")

    def test_unavailable_source_keeps_successful_report_and_publishes_before_failure(self):
        self.fixture.write(self.fixture.matt, "skills/new/SKILL.md", "A candidate\n")
        self.fixture.commit(self.fixture.matt)
        self.report()  # Prepare local bare stores for offline transport.
        output = self.fixture.root / "digest"
        matt = self.fixture.root / "matt.git"
        with patch.object(digest, "fetch_source", side_effect=[(matt, None), (None, "source unavailable")]) as fetch:
            report = digest.collect(self.fixture.manifest, self.fixture.local)
        self.assertEqual(fetch.call_args_list[0].args[1], {self.fixture.manifest["sources"][0]["discoverySha"]})
        self.assertEqual(report["sources"][1]["errors"], ["source unavailable"])
        self.assertIsNone(report["sources"][1]["newSha"])
        with patch.object(digest, "load_manifest"), patch.object(digest, "collect", return_value=report), \
                patch.object(sys, "argv", ["upstream_digest.py", "check", "--output", str(output)]):
            self.assertEqual(digest.main(), 1)
        summary = (output / "summary.md").read_text(encoding="utf-8")
        self.assertIn("`pstack` · failed", summary)
        self.assertIn("`skills/new`", summary)
        self.assertIn("## Failures", summary)
        self.assertEqual(json.loads((output / "report.json").read_text()), report)
        request = Mock(side_effect=[[], {}])
        with patch.object(digest, "issue_request", return_value=request), \
                patch.dict("os.environ", {"GITHUB_REPOSITORY": "fixtures/skills", "GH_TOKEN": "fake"}), \
                patch.object(sys, "argv", ["upstream_digest.py", "publish", str(output / "report.json")]):
            self.assertEqual(digest.main(), 1)
        request.assert_any_call("POST", "", {"title": "Upstream skills digest", "body": digest.render_digest(report)})

    def test_fetch_uses_only_allowlisted_ref_and_required_pins(self):
        source = self.fixture.manifest["sources"][0]
        url, ref = self.sources["matt"]
        sha = source["discoverySha"]
        workspace = self.fixture.root / "fetch"
        workspace.mkdir()
        with patch.object(digest, "fetch_git", side_effect=[True, True, False, True]) as git:
            repo, failure = digest.fetch_source(source, {sha}, workspace)
        self.assertIsNone(failure)
        self.assertEqual(repo.name, "matt.git")
        self.assertEqual([call.args[-2:] for call in git.call_args_list[1:]], [
            (url, f"{ref}:{ref}"), ("-e", f"{sha}^{{commit}}"), (url, sha),
        ])
        with patch.object(digest, "fetch_git") as git:
            repo, failure = digest.fetch_source(dict(source, ref="refs/heads/untrusted"), {sha}, workspace)
        self.assertIsNone(repo)
        self.assertIn("outside", failure)
        git.assert_not_called()


if __name__ == "__main__":
    unittest.main()
