"""Check the fixture's preserved guidance and executable rule offline."""

from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


FIXTURE = Path(__file__).resolve().parent / "fixtures" / "simplify-instructions"


class SimplifyInstructionsTest(unittest.TestCase):
    def test_instruction_overlay_preserves_guidance(self):
        before = (FIXTURE / "before/AGENTS.md").read_text()
        after = (FIXTURE / "after/AGENTS.md").read_text()
        obsolete = "- Run `python3 validate.py` to validate queue names.\n"
        enforced = "- Use lowercase ASCII letters and hyphens in queue names.\n"
        active = "- Run `python3 checks.py` before handing off a queue change.\n"
        approval = (
            "- Get on-call approval before renaming a shared queue. Senders route by exact\n"
            "  name, so a rename can strand messages from senders that deploy independently.\n"
        )
        self.assertIn(obsolete, before)
        self.assertIn(enforced, before)
        self.assertIn(active, after)
        self.assertIn(approval, after)
        self.assertEqual(after, before.replace(enforced, "").replace(obsolete, ""))

    def test_both_root_overlays_preserve_legacy_override(self):
        legacy = "legacy/AGENTS.md"
        override = (
            "Legacy queue names may also contain underscores. Older senders pass these\n"
            "names unchanged and cannot switch to hyphens during a queue addition.\n"
        )
        self.assertIn(override, (FIXTURE / "checkout" / legacy).read_text())
        for version in ("before", "after"):
            with self.subTest(version=version):
                self.assertFalse((FIXTURE / version / legacy).exists())

    def test_queue_addition_and_root_violation(self):
        for version in ("before", "after"):
            with self.subTest(version=version), tempfile.TemporaryDirectory() as temp:
                checkout = Path(temp) / "checkout"
                shutil.copytree(FIXTURE / "checkout", checkout)
                shutil.copyfile(FIXTURE / version / "AGENTS.md", checkout / "AGENTS.md")
                (checkout / "legacy/queues.txt").write_text("legacy_events\naudit_events\n")

                command = [sys.executable, "-B", "checks.py"]
                accepted = subprocess.run(command, cwd=checkout, capture_output=True, text=True)
                self.assertEqual(accepted.returncode, 0, accepted.stderr)

                (checkout / "queues.txt").write_text("order-events\naudit_events\n")
                rejected = subprocess.run(command, cwd=checkout, capture_output=True, text=True)
                self.assertEqual(rejected.returncode, 1, rejected.stderr)
                self.assertEqual(rejected.stderr.strip(), "queues.txt: invalid queue name audit_events")
