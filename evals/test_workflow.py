"""Check profiles, links and local CLI discovery without starting a model."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest


ROOT = Path(__file__).resolve().parents[1]
SKILLS = {"orchestrate", "grill-me", "grill-with-docs", "investigate",
          "design", "plan", "implement", "pr-review"}
ROLES = {"orchestrator", "investigator", "designer", "planner", "implementer", "reviewer"}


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

    def test_preview_and_repeat_install(self):
        self.link()
        self.assertFalse(self.skills.exists())
        self.assertFalse(self.codex.exists())
        self.link("--apply")
        self.link("--apply")
        for skill in SKILLS:
            link = self.skills / skill
            self.assertTrue(link.is_symlink())
            self.assertTrue((link / "SKILL.md").samefile(ROOT / skill / "SKILL.md"))
        for role in ROLES:
            link = self.codex / "agents" / f"{role}.toml"
            self.assertTrue(link.is_symlink())
            self.assertTrue(link.samefile(ROOT / "agents" / link.name))
        self.assertFalse(self.copilot.exists())

    def test_copilot_profiles_match_codex(self):
        profiles = ROOT / "copilot/agents"
        self.assertEqual({p.name for p in profiles.glob("*.md")}, {f"{r}.agent.md" for r in ROLES})
        self.assertEqual({p.stem for p in (ROOT / "agents").glob("*.toml")}, ROLES)
        for role in ROLES:
            with self.subTest(role=role):
                config = tomllib.loads((ROOT / "agents" / f"{role}.toml").read_text())
                self.assertEqual(config["name"], role)
                expected = (f"---\nname: {role}\ndescription: {config['description']}\n"
                            "include-custom-instructions: true\n---\n\n"
                            + config["developer_instructions"])
                self.assertEqual((profiles / f"{role}.agent.md").read_text(), expected)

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
