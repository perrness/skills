"""Exercise the link helper and local Codex discovery without starting a model."""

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
        self.home = Path(temp.name)
        self.codex = self.home / ".codex"
        self.skills = self.home / ".agents" / "skills"
        self.repo = self.home / "project"
        self.repo.mkdir()
        self.env = dict(os.environ, HOME=str(self.home), CODEX_HOME=str(self.codex))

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
