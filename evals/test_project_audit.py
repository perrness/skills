"""Check that the example reports are usable against their example checkouts."""

import json
from pathlib import Path, PurePosixPath
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]
AREAS = (
    "instructions", "build-run", "package-boundaries", "static-checks",
    "tests", "runtime-verification", "properties", "feature-coverage", "ci",
    "recurring-workarounds",
)
STATUSES = {"established", "partial", "missing", "unknown", "not-applicable"}
PRIORITIES = ("high", "medium", "low")


class ProjectAuditExamples(unittest.TestCase):
    def repository_path(self, checkout, path):
        self.assertIsInstance(path, str)
        self.assertNotRegex(path, r"[\\:]")
        self.assertTrue(all(part not in {"", ".", ".."} for part in path.split("/")))
        resolved = (checkout / PurePosixPath(path)).resolve(strict=True)
        self.assertTrue(resolved.is_relative_to(checkout))
        return resolved

    def check_evidence(self, checkout, citations):
        self.assertIsInstance(citations, list)
        for citation in citations:
            self.assertEqual(set(citation), {"path", "line"})
            source = self.repository_path(checkout, citation["path"])
            self.assertTrue(source.is_file())
            self.assertIs(type(citation["line"]), int)
            self.assertGreaterEqual(citation["line"], 1)
            self.assertLessEqual(citation["line"], len(source.read_text().splitlines()))

    def nonempty_string(self, value):
        self.assertIsInstance(value, str)
        self.assertTrue(value.strip())

    def test_examples_match_v1_and_cite_existing_sources(self):
        for name in ("complete", "partial", "empty"):
            with self.subTest(name=name):
                raw = (ROOT / "project-audit" / "fixtures" / f"{name}.json").read_bytes()
                checkout = ROOT / "evals" / "fixtures" / "project-audit" / name
                self.assertLessEqual(len(raw), 65_536)
                report = json.loads(raw.decode("utf-8"))
                self.assertEqual(set(report), {
                    "version", "requestId", "revision", "scope", "areas",
                    "findings", "gaps", "truncated",
                })
                self.assertIs(type(report["version"]), int)
                self.assertEqual(report["version"], 1)
                self.assertEqual(report["requestId"], f"audit-{name}")
                self.assertIs(type(report["truncated"]), bool)
                self.assertFalse(report["truncated"])
                revision = report["revision"]
                if revision is not None:
                    self.assertRegex(revision, r"\A(?:[0-9a-f]{40}|[0-9a-f]{64})\Z")
                scope = report["scope"]
                if scope != ".":
                    self.assertTrue(self.repository_path(checkout, scope).is_dir())

                self.assertEqual(tuple(area["area"] for area in report["areas"]), AREAS)
                for area in report["areas"]:
                    self.assertEqual(set(area), {"area", "status", "summary", "evidence"})
                    self.assertIn(area["status"], STATUSES)
                    self.nonempty_string(area["summary"])
                    self.check_evidence(checkout, area["evidence"])

                gaps = report["gaps"]
                self.assertIsInstance(gaps, list)
                for gap in gaps:
                    self.assertEqual(set(gap), {"area", "reason"})
                    self.assertIn(gap["area"], (None, *AREAS))
                    self.nonempty_string(gap["reason"])
                unknown = {area["area"] for area in report["areas"] if area["status"] == "unknown"}
                self.assertLessEqual(unknown, {gap["area"] for gap in gaps})

                findings = report["findings"]
                self.assertIsInstance(findings, list)
                self.assertLessEqual(len(findings), 20)
                order = []
                for finding in findings:
                    self.assertEqual(set(finding), {
                        "id", "area", "priority", "evidence", "impact", "remedy",
                        "effort", "acceptanceCheck",
                    })
                    self.assertIn(finding["area"], AREAS)
                    area_prefix = re.escape(finding["area"])
                    self.assertRegex(finding["id"], rf"\A{area_prefix}\.[a-z0-9]+(?:-[a-z0-9]+)*\Z")
                    self.assertIn(finding["effort"], ("small", "medium", "large"))
                    self.assertTrue(finding["evidence"])
                    self.check_evidence(checkout, finding["evidence"])
                    for field in ("impact", "remedy", "acceptanceCheck"):
                        self.nonempty_string(finding[field])
                    order.append((PRIORITIES.index(finding["priority"]), finding["id"]))
                self.assertEqual(order, sorted(order))
                self.assertEqual(len({finding["id"] for finding in findings}), len(findings))

                if name == "partial":
                    self.assertIsNone(revision)
                    self.assertTrue(unknown)
                    self.assertTrue(gaps)
                    self.assertEqual(scope, "services/billing")
                    ci = next(area for area in report["areas"] if area["area"] == "ci")
                    self.assertEqual(ci["evidence"][0]["path"], ".github/workflows/checks.yml")
                else:
                    self.assertIsNotNone(revision)
                    self.assertFalse(gaps)
                    self.assertFalse(unknown)
                    self.assertEqual(bool(findings), name == "complete")
