"""Check profiles, links and local CLI discovery without starting a model."""

import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from unittest.mock import patch

from scripts.link import SHIPPED_SKILLS

ROOT = Path(__file__).resolve().parents[1]
SKILLS = set(SHIPPED_SKILLS)
REVIEW_MODELS = {"reviewer": "gpt-6.2-sol", "high-risk-reviewer": "gpt-6.3-astra"}
ROLES = {"investigator", "designer", "planner", "implementer", *REVIEW_MODELS}


class WorkflowTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name) / "home"
        self.home.mkdir()
        self.codex = self.home / ".codex"
        self.copilot = self.home / ".copilot"
        self.skills = self.home / ".agents" / "skills"
        self.repo = Path(temp.name) / "project"
        self.repo.mkdir()
        # Keep credentials, extra skill directories and the user's CLI state out.
        self.env = dict(HOME=str(self.home), PATH=os.environ["PATH"], TMPDIR=temp.name,
                        CODEX_HOME=str(self.codex), COPILOT_HOME=str(self.copilot),
                        COPILOT_CACHE_HOME=str(self.home / "cache"), COPILOT_OFFLINE="true",
                        COPILOT_DISABLE_LOGIN_SHELL_ENV="true", COPILOT_AUTO_UPDATE="false",
                        COPILOT_TELEMETRY_DISABLED="true")

    def command(self, *args, check=True):
        return subprocess.run(args, cwd=self.repo, env=self.env, check=check,
                              text=True, capture_output=True)

    def link(self, *args, check=True):
        return self.command(sys.executable, ROOT / "scripts/link.py", *args, check=check)

    def copy_checkout(self):
        checkout = self.repo / "checkout"
        for name in ("scripts", "agents", "copilot", "claude", *SHIPPED_SKILLS):
            shutil.copytree(ROOT / name, checkout / name,
                            ignore=shutil.ignore_patterns("__pycache__"))
        return checkout

    def test_preview_and_repeat_install(self):
        self.link()
        self.assertFalse(self.skills.exists())
        self.assertFalse(self.codex.exists())
        self.link("--apply")
        agents = self.codex / "agents"
        inodes = {p.name: p.stat().st_ino for p in agents.iterdir()}
        self.link("--apply")
        self.assertEqual({p.name: p.stat().st_ino for p in agents.iterdir()}, inodes)
        self.assertEqual(set(inodes), {f"{role}.toml" for role in ROLES})
        for skill in SKILLS:
            link = self.skills / skill
            self.assertTrue(link.is_symlink())
            self.assertTrue((link / "SKILL.md").samefile(ROOT / skill / "SKILL.md"))
        for role in ROLES:
            target = agents / f"{role}.toml"
            source = ROOT / "agents" / target.name
            self.assertFalse(target.is_symlink())
            self.assertTrue(target.is_file())
            self.assertFalse(target.samefile(source))
            self.assertEqual(target.read_bytes(), source.read_bytes())
        self.assertFalse(self.copilot.exists())

    def test_rejects_an_accidentally_discovered_skill_before_installing(self):
        checkout = self.copy_checkout()
        unexpected = checkout / "fixture" / "SKILL.md"
        unexpected.parent.mkdir()
        unexpected.write_text("---\nname: fixture\ndescription: Test fixture\n---\n")
        for client in ("codex", "copilot", "claude"):
            with self.subTest(client=client):
                result = self.command(sys.executable, checkout / "scripts/link.py",
                                      "--client", client, "--apply", check=False)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("Unexpected skill directories: fixture", result.stderr)
                self.assertFalse(list(self.home.iterdir()))

    def test_rejects_missing_duplicate_and_invalid_skill_references(self):
        checkout = self.copy_checkout()
        (checkout / "plan/SKILL.md").unlink()
        skill = checkout / "design/SKILL.md"
        skill.write_text(skill.read_text().replace("name: design", "name: implement")
                         + "\n[Missing](references/missing.md)\n[Bad anchor](#absent)\n")
        result = self.command(sys.executable, checkout / "scripts/link.py", "--apply", check=False)
        self.assertNotEqual(result.returncode, 0)
        for error in ("Missing skill directories: plan", "Duplicate frontmatter names: implement",
                      "expected 'design'", "references/missing.md", "#absent"):
            self.assertIn(error, result.stderr)
        self.assertFalse(list(self.home.iterdir()))

    def test_skill_references_ignore_code_and_allow_parentheses(self):
        checkout = self.copy_checkout()
        skill = checkout / "design/SKILL.md"
        with skill.open("a") as document:
            document.write(
                "\n~~~markdown\n[example](tilde.md)\n~~~\n"
                "\n~~~markdown\n> Quoted example\n[example](quoted-content.md)\n~~~\n"
                "\n````markdown\n```\n[example](backtick.md)\n````\n"
                "\nUse `[example](inline.md)` as syntax.\n"
                "\n[Read the `design` terms](references/a(b(c)).md)\n"
            )
        reference = skill.parent / "references/a(b(c)).md"
        reference.parent.mkdir(exist_ok=True)
        reference.write_text("# Terms\n")
        result = self.command(sys.executable, checkout / "scripts/link.py", check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        reference.unlink()
        result = self.command(sys.executable, checkout / "scripts/link.py", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("invalid local reference 'references/a(b(c)).md'", result.stderr)

    def test_multiline_reference_definitions_and_quoted_code_examples(self):
        checkout = self.copy_checkout()
        skill = checkout / "design/SKILL.md"
        with skill.open("a") as document:
            document.write(
                "\n    [example](indented.md)\n"
                "\n> > ~~~markdown\n> > [example](quoted.md)\n> > ~~~\n"
                "\n[Terms][docs]\n\n[docs]:\n    <references/terms.md>\n"
            )
        result = self.command(sys.executable, checkout / "scripts/link.py", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("invalid local reference 'references/terms.md'", result.stderr)
        self.assertNotIn("indented.md", result.stderr)
        self.assertNotIn("quoted.md", result.stderr)
        reference = skill.parent / "references/terms.md"
        reference.parent.mkdir(exist_ok=True)
        reference.write_text("# Terms\n")
        result = self.command(sys.executable, checkout / "scripts/link.py", check=False)
        self.assertEqual(result.returncode, 0, result.stderr)

    @unittest.skipUnless(shutil.which("git"), "Git required for trial capture")
    def test_trial_capture_works_with_a_standalone_runner_and_disables_git_helpers(self):
        source = ROOT / "evals/run.py"
        prepared = self.command(sys.executable, "-B", source, "--client", "codex",
                                "--case", "reused-worktree")
        workspace = Path(prepared.stdout.splitlines()[0].removeprefix("Disposable workspace  "))
        project = workspace / "project"
        selected = workspace / "selected"
        helper = workspace / "helper"
        helper.write_text("#!/bin/sh\ntouch \"${0}.ran\"\n")
        helper.chmod(0o700)
        marker = helper.with_suffix(".ran")
        self.command("git", "-C", project, "config", "core.fsmonitor", helper)
        self.command("git", "-C", project, "config", "diff.external", helper)
        self.command("git", "-C", project, "config", "diff.custom.textconv", helper)
        (selected / ".gitattributes").write_text("app.py diff=custom\n")
        with (selected / "app.py").open("a") as file:
            file.write("# Trial observation\n")
        runner = self.repo / "run.py"
        shutil.copyfile(source, runner)
        result = self.command(sys.executable, "-B", runner, "--capture", workspace)
        snapshot = json.loads(result.stdout)
        self.assertEqual(set(snapshot["worktrees"]), {str(project), str(selected)})
        self.assertIn("+# Trial observation", snapshot["worktrees"][str(selected)]["unstaged"])
        self.assertFalse(marker.exists())

    def test_copilot_profiles_match_codex(self):
        profiles = ROOT / "copilot/agents"
        self.assertEqual({p.name for p in profiles.glob("*.md")}, {f"{r}.agent.md" for r in ROLES})
        self.assertEqual({p.stem for p in (ROOT / "agents").glob("*.toml")}, ROLES)
        for role in ROLES:
            with self.subTest(role=role):
                config = tomllib.loads((ROOT / "agents" / f"{role}.toml").read_text())
                self.assertEqual(config["name"], role)
                if role in REVIEW_MODELS:
                    self.assertEqual(config["model"], REVIEW_MODELS[role])
                    self.assertEqual(config["model_reasoning_effort"], "high")
                expected = (f"---\nname: {role}\ndescription: {config['description']}\n"
                            "include-custom-instructions: true\n---\n\n"
                            + config["developer_instructions"])
                self.assertEqual((profiles / f"{role}.agent.md").read_text(), expected)

    def test_claude_profiles_preload_skills_and_limit_tools(self):
        phases = {"investigator": "investigate", "designer": "design", "planner": "plan",
                  "implementer": "implement", "reviewer": "pr-review",
                  "high-risk-reviewer": "pr-review"}
        profiles = ROOT / "claude/agents"
        self.assertEqual({p.name for p in profiles.iterdir()}, {f"{r}.md" for r in ROLES})
        for role, skill in phases.items():
            with self.subTest(role=role):
                header = (profiles / f"{role}.md").read_text().split("---\n")[1]
                self.assertIn(f"name: {role}\n", header)
                self.assertIn(f"skills:\n  - {skill}\n", header)
                fields = dict(line.split(": ", 1) for line in header.splitlines() if ": " in line)
                if role == "implementer":
                    self.assertEqual(fields["disallowedTools"], "Agent")
                else:
                    tools = set(fields["tools"].split(", "))
                    self.assertFalse(tools & {"Agent", "Edit", "Write", "NotebookEdit"})

    def test_claude_install_uses_its_own_directory(self):
        for custom in (False, True):
            with self.subTest(custom=custom):
                claude = self.home / ("custom" if custom else ".claude")
                if custom:
                    self.env["CLAUDE_CONFIG_DIR"] = str(claude)
                personal = claude / "skills/grill-me/SKILL.md"
                personal.parent.mkdir(parents=True)
                personal.write_text("personal")
                result = self.link("--client", "claude", "--apply", check=False)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse((claude / "agents").exists())
                args = ("--client", "claude", "--skip-skill", "grill-me")
                self.link(*args)
                self.assertFalse((claude / "agents").exists())
                self.link(*args, "--apply")
                self.assertIn("Created 0 links. Roles: 0 copied", self.link(*args, "--apply").stdout)
                self.assertEqual(personal.read_text(), "personal")
                for skill in SKILLS - {"grill-me"}:
                    self.assertTrue((claude / "skills" / skill).samefile(ROOT / skill))
                for role in ROLES:
                    target = claude / "agents" / f"{role}.md"
                    self.assertFalse(target.is_symlink())
                    self.assertEqual(target.read_bytes(),
                                     (ROOT / "claude/agents" / target.name).read_bytes())
        self.assertFalse(self.skills.exists())
        self.assertFalse(self.codex.exists())
        self.assertFalse(self.copilot.exists())

    def test_copilot_settings_example_requires_a_model_for_each_role(self):
        example = json.loads((ROOT / "copilot/settings.example.json").read_text())
        self.assertIs(example["continueOnAutoMode"], False)
        agents = example["subagents"]["agents"]
        self.assertEqual(set(agents), ROLES)
        for role, settings in agents.items():
            with self.subTest(role=role):
                self.assertNotIn(settings["model"], ("", "auto", "inherit"))
                self.assertEqual(settings["modelPolicy"], "required")
                self.assertEqual(settings["effortLevel"], "high")
                if role in REVIEW_MODELS:
                    self.assertEqual(settings["model"], REVIEW_MODELS[role])

    def test_codex_migrates_only_direct_checkout_links(self):
        agents = self.codex / "agents"
        agents.mkdir(parents=True)
        for name in ("reviewer.toml", "investigator.toml"):
            source = ROOT / "agents" / name
            target = agents / name
            target.symlink_to(os.path.relpath(source, agents.resolve()))
            self.assertTrue(target.samefile(source))
        retired = agents / "orchestrator.toml"
        retired.symlink_to(ROOT / "agents" / retired.name)
        settings = self.codex / "config.toml"
        settings.write_text("# personal settings\n")

        preview = self.link().stdout
        self.assertIn(f"Migrate  {agents / 'reviewer.toml'}", preview)
        self.assertIn(f"Retire  {retired}", preview)
        self.assertTrue(retired.is_symlink())
        self.assertTrue((agents / "reviewer.toml").is_symlink())
        self.assertFalse(self.skills.exists())

        self.link("--apply")
        self.link("--apply")
        self.assertFalse(retired.is_symlink())
        for name in ("reviewer.toml", "investigator.toml"):
            with self.subTest(name=name):
                target, source = agents / name, ROOT / "agents" / name
                self.assertFalse(target.is_symlink())
                self.assertFalse(target.samefile(source))
                self.assertEqual(target.read_bytes(), source.read_bytes())
        self.assertEqual(settings.read_text(), "# personal settings\n")

    def test_codex_conflicts_block_migration_cleanup_and_new_links(self):
        agents = self.codex / "agents"
        agents.mkdir(parents=True)
        source = ROOT / "agents/reviewer.toml"
        retired = agents / "orchestrator.toml"
        retired.symlink_to(ROOT / "agents" / retired.name)
        migratable = agents / "planner.toml"
        migratable.symlink_to(ROOT / "agents" / migratable.name)
        target = agents / source.name
        foreign = self.home / source.name
        foreign.write_bytes(source.read_bytes())
        chain = self.home / "chain.toml"
        chain.symlink_to(source)
        alias = self.home / "checkout-agents"
        alias.symlink_to(source.parent)
        scenarios = {
            "foreign": foreign,
            "chain": chain,
            "directory alias": alias / source.name,
            "different bytes": None,
        }
        for scenario, destination in scenarios.items():
            with self.subTest(scenario=scenario):
                if destination is None:
                    target.write_text("personal version")
                else:
                    target.symlink_to(destination)
                inode = target.lstat().st_ino
                result = self.link("--apply", check=False)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(f"Conflict  {target}", result.stdout)
                self.assertEqual(target.lstat().st_ino, inode)
                if destination is None:
                    self.assertFalse(target.is_symlink())
                    self.assertEqual(target.read_text(), "personal version")
                else:
                    self.assertEqual(target.readlink(), destination)
                self.assertTrue(retired.is_symlink())
                self.assertTrue(migratable.is_symlink())
                self.assertFalse(self.skills.exists())
                target.unlink()

    def test_codex_rejects_a_hard_link_to_the_source(self):
        checkout = self.copy_checkout()
        script = checkout / "scripts/link.py"
        source = checkout / "agents/reviewer.toml"
        target = self.codex / "agents" / source.name
        target.parent.mkdir(parents=True)
        target.hardlink_to(source)
        result = self.command(sys.executable, script, "--apply", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(f"Conflict  {target}", result.stdout)
        self.assertTrue(target.samefile(source))

    def test_codex_preserves_malformed_checkout_links(self):
        for index, suffix in enumerate(("/", "/.")):
            with self.subTest(suffix=suffix):
                codex = self.home / f"codex-{index}"
                self.env["CODEX_HOME"] = str(codex)
                agents = codex / "agents"
                agents.mkdir(parents=True)
                target = agents / "investigator.toml"
                retired = agents / "orchestrator.toml"
                target_payload = str(ROOT / "agents" / target.name) + suffix
                retired_payload = str(ROOT / "agents" / retired.name) + suffix
                os.symlink(target_payload, target)
                os.symlink(retired_payload, retired)
                result = self.link("--apply", check=False)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(f"Conflict  {target}", result.stdout)
                self.assertEqual(os.readlink(target), target_payload)
                target.unlink()
                self.link("--apply")
                self.assertEqual(os.readlink(retired), retired_payload)

    def test_migration_and_retirement_preserve_replacement_after_ownership_check(self):
        installer = runpy.run_path(str(ROOT / "scripts/link.py"))
        verify = installer["verify_owned_link"]
        agents = self.codex / "agents"
        agents.mkdir(parents=True)
        personal_link = str(ROOT / "agents/orchestrator.toml") + "/."

        def replace_after_check(target, source, expected, *, displaced=None):
            verify(target, source, expected, displaced=displaced)
            if displaced is None:
                target.unlink()
                if target.name == "orchestrator.toml":
                    os.symlink(personal_link, target)
                else:
                    target.write_bytes(b"personal role")

        for action, name in (("Migrate", "reviewer.toml"), ("Retire", "orchestrator.toml")):
            with self.subTest(action=action):
                source = ROOT / "agents" / name
                target = agents / name
                target.symlink_to(source)
                expected = target.lstat()
                data = source.read_bytes() if action == "Migrate" else None
                apply = installer["apply"]
                with patch.dict(apply.__globals__, verify_owned_link=replace_after_check):
                    with self.assertRaisesRegex(SystemExit, "changed after preflight"):
                        apply(action, source, target, expected, data)
                if action == "Retire":
                    self.assertEqual(os.readlink(target), personal_link)
                else:
                    self.assertEqual(target.read_bytes(), b"personal role")
                self.assertEqual(list(agents.iterdir()), [target])
                target.unlink()

    def test_keeps_displaced_personal_file_if_public_path_is_claimed_again(self):
        installer = runpy.run_path(str(ROOT / "scripts/link.py"))
        verify = installer["verify_owned_link"]
        apply = installer["apply"]
        target = self.codex / "agents/reviewer.toml"
        source = ROOT / "agents" / target.name
        target.parent.mkdir(parents=True)
        target.symlink_to(source)
        expected = target.lstat()

        def replace_before_each_check(target, source, expected, *, displaced=None):
            if displaced is None:
                verify(target, source, expected)
                target.unlink()
                target.write_bytes(b"first personal role")
            else:
                target.write_bytes(b"second personal role")
                verify(target, source, expected, displaced=displaced)

        data = source.read_bytes()
        with patch.dict(apply.__globals__, verify_owned_link=replace_before_each_check):
            with self.assertRaisesRegex(SystemExit, "could not be restored") as error:
                apply("Migrate", source, target, expected, data)
        recovery, = target.parent.glob(".skills-install-*/reviewer.toml")
        self.assertIn(str(recovery), str(error.exception))
        self.assertEqual(target.read_bytes(), b"second personal role")
        self.assertEqual(recovery.read_bytes(), b"first personal role")
        self.assertEqual(source.read_bytes(), data)

    def test_copilot_retires_both_checkout_aliases_after_preflight(self):
        agents = self.copilot / "agents"
        agents.mkdir(parents=True)
        source = ROOT / "copilot/agents/orchestrator.agent.md"
        retired = (agents / "orchestrator.agent.md", agents / "orchestrator.md")
        retired[0].symlink_to(source)
        retired[1].symlink_to(os.path.relpath(source, agents.resolve()))
        self.assertEqual(retired[1].resolve(), source)
        conflict = agents / "reviewer.md"
        conflict.write_text("personal reviewer")
        result = self.link("--client", "copilot", "--apply", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(all(path.is_symlink() for path in retired))
        self.assertFalse(self.skills.exists())
        conflict.unlink()
        preview = self.link("--client", "copilot").stdout
        for path in retired:
            self.assertIn(f"Retire  {path}", preview)
            self.assertTrue(path.is_symlink())
        self.link("--client", "copilot", "--apply")
        self.assertEqual({p.name for p in agents.iterdir()}, {f"{r}.agent.md" for r in ROLES})
        self.assertIn("Created 0 links.", self.link("--client", "copilot", "--apply").stdout)

    def test_retirement_ignores_personal_files_and_foreign_links(self):
        codex = self.codex / "agents/orchestrator.toml"
        codex.parent.mkdir(parents=True)
        codex.write_text("personal Codex role")
        copilot = self.copilot / "agents/orchestrator.agent.md"
        copilot.parent.mkdir(parents=True)
        copilot.symlink_to("elsewhere.agent.md")
        self.link("--apply")
        self.link("--client", "copilot", "--apply")
        self.assertEqual(codex.read_text(), "personal Codex role")
        self.assertEqual(copilot.readlink(), Path("elsewhere.agent.md"))

    def test_read_only_agents_block_migration_or_retirement(self):
        self.link("--apply")
        agents = self.codex / "agents"
        retired = agents / "orchestrator.toml"
        retired.symlink_to(ROOT / "agents" / retired.name)
        self.addCleanup(agents.chmod, 0o755)
        for test_migration in (False, True):
            with self.subTest(migration=test_migration):
                if test_migration:
                    retired.unlink()
                    target = agents / "reviewer.toml"
                    target.unlink()
                    target.symlink_to(ROOT / "agents" / target.name)
                else:
                    target = retired
                agents.chmod(0o555)
                if os.access(agents, os.W_OK):
                    self.skipTest("Current user can write to read-only directories")
                for args in ([], ["--apply"]):
                    result = self.link(*args, check=False)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(f"Need write and search access  {agents}", result.stdout)
                    self.assertTrue(target.is_symlink())
                agents.chmod(0o755)

    def test_copilot_preview_and_repeat_install(self):
        del self.env["COPILOT_HOME"]
        self.link("--client", "copilot")
        self.assertFalse(self.skills.exists())
        self.assertFalse(self.copilot.exists())
        self.link("--client", "copilot", "--apply")
        result = self.link("--client", "copilot", "--apply")
        self.assertIn("Created 0 links.", result.stdout)
        self.assertFalse(self.codex.exists())
        self.assertEqual({p.name for p in self.copilot.iterdir()}, {"agents"})
        agents = self.copilot / "agents"
        self.assertEqual({p.name for p in agents.iterdir()}, {f"{r}.agent.md" for r in ROLES})
        for link in agents.iterdir():
            self.assertTrue(link.is_symlink())
            self.assertTrue(link.samefile(ROOT / "copilot/agents" / link.name))
        self.assertEqual({p.name for p in self.skills.iterdir()}, SKILLS)
        for link in self.skills.iterdir():
            self.assertTrue(link.is_symlink())
            self.assertTrue(link.samefile(ROOT / link.name))

    def test_clients_share_skills_in_either_order(self):
        for clients in (("codex", "copilot"), ("copilot", "codex")):
            with self.subTest(clients=clients):
                home = self.home / clients[0]
                codex, copilot = home / "custom-codex", home / ".copilot"
                self.env.update(HOME=str(home), CODEX_HOME=str(codex), COPILOT_HOME=str(copilot))
                copilot.mkdir(parents=True)
                settings = copilot / "settings.json"
                settings.write_text('{"subagents":{"agents":{"planner":{"model":"custom"}}}}\n')
                for client in clients:
                    self.link("--client", client, "--apply")
                self.assertEqual({p.name for p in (home / ".agents/skills").iterdir()}, SKILLS)
                self.assertEqual({p.name for p in codex.iterdir()}, {"agents"})
                self.assertEqual({p.name for p in copilot.iterdir()}, {"agents", "settings.json"})
                self.assertEqual({p.stem for p in (codex / "agents").iterdir()}, ROLES)
                self.assertEqual({p.name for p in (copilot / "agents").iterdir()},
                                 {f"{r}.agent.md" for r in ROLES})
                self.assertEqual(settings.read_text(),
                                 '{"subagents":{"agents":{"planner":{"model":"custom"}}}}\n')

    def test_custom_copilot_home_uses_its_own_skills_and_roles(self):
        custom = self.home / ".work-copilot"
        self.env["COPILOT_HOME"] = str(custom)
        self.link("--client", "copilot")
        self.assertFalse(custom.exists())
        self.link("--client", "copilot", "--apply")
        self.assertFalse(self.skills.exists())
        self.assertFalse(self.copilot.exists())
        self.assertFalse(self.codex.exists())
        self.assertEqual({p.name for p in (custom / "skills").iterdir()}, SKILLS)
        self.assertEqual({p.name for p in (custom / "agents").iterdir()},
                         {f"{r}.agent.md" for r in ROLES})
        self.link("--apply")
        self.assertEqual({p.name for p in self.skills.iterdir()}, SKILLS)
        self.assertIn("Created 0 links.", self.link("--client", "copilot", "--apply").stdout)

    def test_legacy_codex_link_keeps_copilot_skill_out_of_shared_directory(self):
        legacy = self.codex / "skills/design"
        legacy.parent.mkdir(parents=True)
        legacy.symlink_to(ROOT / "design")
        self.link("--client", "copilot", "--apply")
        self.link("--apply")
        self.link("--client", "copilot", "--apply")
        self.assertTrue(legacy.samefile(ROOT / "design"))
        self.assertFalse((self.skills / "design").exists())
        self.assertTrue((self.copilot / "skills/design").samefile(ROOT / "design"))

    def test_copilot_personal_skill_conflict_can_be_skipped(self):
        old = self.copilot / "skills/grill-with-docs/SKILL.md"
        old.parent.mkdir(parents=True)
        old.write_text("personal version")
        result = self.link("--client", "copilot", "--apply", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(str(old.parent), result.stdout)
        self.assertFalse(self.skills.exists())
        self.assertFalse((self.copilot / "agents").exists())
        self.link("--client", "copilot", "--skip-skill", "grill-with-docs", "--apply")
        self.assertEqual(old.read_text(), "personal version")
        self.assertEqual({p.name for p in self.skills.iterdir()}, SKILLS - {"grill-with-docs"})

    def test_copilot_checks_both_agent_filenames_before_install(self):
        agents = self.copilot / "agents"
        agents.mkdir(parents=True)
        (agents / "reviewer.md").write_text("personal reviewer")
        (agents / "designer.agent.md").symlink_to("missing.md")
        for args in ([], ["--apply"]):
            result = self.link("--client", "copilot", *args, check=False)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(str(agents / "reviewer.md"), result.stdout)
            self.assertIn(str(agents / "designer.agent.md"), result.stdout)
            self.assertFalse(self.skills.exists())
            self.assertEqual((agents / "reviewer.md").read_text(), "personal reviewer")
            self.assertEqual((agents / "designer.agent.md").readlink(), Path("missing.md"))
            self.assertEqual(len(list(agents.iterdir())), 2)

    def test_copilot_blocked_directory_prevents_skill_install(self):
        self.copilot.mkdir()
        blocked = self.copilot / "agents"
        blocked.symlink_to("missing")
        result = self.link("--client", "copilot", "--apply", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(str(blocked), result.stdout)
        self.assertFalse(self.skills.exists())
        self.assertEqual(blocked.readlink(), Path("missing"))

    def test_read_only_agents_prevent_new_links_but_allow_repeat_install(self):
        agents = self.copilot / "agents"
        agents.mkdir(parents=True)
        self.addCleanup(agents.chmod, 0o755)
        agents.chmod(0o555)
        if os.access(agents, os.W_OK):
            self.skipTest("Current user can write to read-only directories")
        for args in ([], ["--apply"]):
            result = self.link("--client", "copilot", *args, check=False)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(str(agents), result.stdout)
            self.assertIn("write and search", result.stdout)
            self.assertFalse(self.skills.exists())
            self.assertEqual(list(agents.iterdir()), [])

        agents.chmod(0o755)
        self.link("--client", "copilot", "--apply")
        agents.chmod(0o555)
        result = self.link("--client", "copilot", "--apply")
        self.assertIn("Created 0 links.", result.stdout)

    def test_unsearchable_skill_directories_cannot_hide_an_install(self):
        for root, clients in ((self.copilot, ["copilot"]), (self.codex, ["codex", "copilot"])):
            blocked = root / "skills"
            (blocked / "design").mkdir(parents=True)
            (blocked / "design/SKILL.md").write_text("personal version")
            self.addCleanup(blocked.chmod, 0o755)
            blocked.chmod(0o600)
            if os.access(blocked, os.X_OK):
                self.skipTest("Current user can search protected directories")
            for client in clients:
                with self.subTest(directory=blocked, client=client):
                    for args in ([], ["--apply"]):
                        result = self.link("--client", client, *args, check=False)
                        self.assertNotEqual(result.returncode, 0)
                        self.assertIn(str(blocked), result.stderr)
                        self.assertIn("search access", result.stderr)
                        self.assertFalse(self.skills.exists())
                        self.assertFalse((self.copilot / "agents").exists())
                        self.assertFalse((self.codex / "agents").exists())

        # A custom Copilot home uses neither of the protected directories.
        custom = self.home / ".work-copilot"
        self.env["COPILOT_HOME"] = str(custom)
        self.link("--client", "copilot", "--apply")
        self.assertEqual({p.name for p in (custom / "skills").iterdir()}, SKILLS)

    def test_conflict_prevents_partial_install(self):
        old = self.codex / "skills/grill-with-docs/SKILL.md"
        old.parent.mkdir(parents=True)
        old.write_text("personal version")
        result = self.link("--apply", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(str(old.parent), result.stdout)
        self.assertEqual(old.read_text(), "personal version")
        self.assertFalse(self.skills.exists())
        self.assertFalse((self.codex / "agents").exists())

    def test_dangling_agent_link_is_preserved(self):
        target = self.codex / "agents/reviewer.toml"
        target.parent.mkdir(parents=True)
        target.symlink_to("missing.toml")
        self.assertNotEqual(self.link("--apply", check=False).returncode, 0)
        self.assertEqual(target.readlink(), Path("missing.toml"))
        self.assertFalse(self.skills.exists())

    def test_bad_agent_directory_is_caught_before_linking_skills(self):
        self.codex.mkdir()
        blocked = self.codex / "agents"
        blocked.write_text("unrelated file")
        for args in ([], ["--apply"]):
            result = self.link(*args, check=False)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(str(blocked), result.stdout)
            self.assertFalse(self.skills.exists())
            self.assertEqual(blocked.read_text(), "unrelated file")

    def test_existing_grill_can_be_kept_without_a_duplicate(self):
        old = self.codex / "skills/grill-with-docs/SKILL.md"
        old.parent.mkdir(parents=True)
        old.write_text("personal version")
        self.link("--skip-skill", "grill-with-docs", "--apply")
        self.assertEqual(old.read_text(), "personal version")
        self.assertFalse(old.parent.is_symlink())
        self.assertEqual({p.name for p in self.skills.iterdir()}, SKILLS - {"grill-with-docs"})
        self.assertEqual({p.stem for p in (self.codex / "agents").iterdir()}, ROLES)

    @unittest.skipUnless(shutil.which("copilot"), "Copilot CLI required for discovery")
    def test_copilot_discovers_skills(self):
        for copilot in (self.copilot, self.home / ".work-copilot"):
            with self.subTest(copilot=copilot):
                self.env["COPILOT_HOME"] = str(copilot)
                self.link("--client", "copilot", "--apply")
                data = json.loads(self.command("copilot", "skill", "list", "--json").stdout)
                skills = [s for s in data if s["source"] != "builtin"]
                self.assertCountEqual([s["name"] for s in skills], SKILLS)
                for skill in skills:
                    self.assertTrue(skill["enabled"])
                    self.assertTrue(Path(skill["path"]).samefile(ROOT / skill["name"]))

    @unittest.skipUnless(shutil.which("codex"), "Codex CLI required for discovery")
    def test_codex_discovers_skills_and_roles(self):
        self.link("--apply")
        guidance = ROOT / "AGENTS.md.example"
        shutil.copyfile(guidance, self.repo / "AGENTS.md")
        data = json.loads(self.command("codex", "debug", "prompt-input", "Check discovery").stdout)
        context = "\n".join(part.get("text", "") for item in data for part in item.get("content", []))
        self.assertIn(guidance.read_text().strip(), context)
        for skill in SKILLS:
            self.assertEqual(context.count(f"/{skill}/SKILL.md"), 1, skill)

        spawn = next(tool for item in data for group in item.get("tools", [])
                     for tool in group.get("tools", []) if tool.get("name") == "spawn_agent")
        available = spawn["parameters"]["properties"]["agent_type"]["description"]
        catalog = json.loads(self.command("codex", "debug", "models", "--bundled").stdout)
        efforts = {model["slug"]: {level["effort"] for level in model["supported_reasoning_levels"]}
                   for model in catalog["models"]}
        for role in ROLES:
            with self.subTest(role=role):
                config = tomllib.loads((self.codex / "agents" / f"{role}.toml").read_text())
                self.assertEqual(config["name"], role)
                self.assertTrue(config["developer_instructions"].strip())
                self.assertIn(config["description"], available)
                if "model" in config:
                    self.assertIn(config["model"], efforts)
                    if "model_reasoning_effort" in config:
                        self.assertIn(config["model_reasoning_effort"], efforts[config["model"]])


if __name__ == "__main__":
    unittest.main()
