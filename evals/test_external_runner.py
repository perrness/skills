"""Check the external phase contract, its golden fixtures and the reference validator offline."""

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest

try:
    import jsonschema
except ImportError:
    jsonschema = None


ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "orchestrate"
VALIDATOR = CONTRACT / "scripts/validate_external.py"
FIXTURES = CONTRACT / "fixtures/external-v1"
MANIFEST = json.loads((FIXTURES / "manifest.json").read_text())
SCHEMAS = {name: json.loads((CONTRACT / f"schemas/external-{name}-v1.schema.json").read_text())
           for name in ("assignment", "result", "observation")}
MODULE = runpy.run_path(str(VALIDATOR))
SUBSTITUTES = (None, True, False, 0, 1, 1.0, 1.5, -1, "", "x", "a\0b", "../x", [], {}, [None], [[]], {"x": 1})


def command(*args, script=VALIDATOR):
    return subprocess.run((sys.executable, "-B", script, *map(str, args)), text=True,
                          capture_output=True, check=False)


def load(name):
    return json.loads((FIXTURES / name).read_text())


def edited(document, path, value):
    """Return a copy with the value at a path of keys replaced."""
    document = deepcopy(document)
    target = document
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    return document


def locations(value, path=()):
    if path:
        yield path
    children = value.items() if isinstance(value, dict) else enumerate(value) if isinstance(value, list) else ()
    for key, item in children:
        yield from locations(item, (*path, key))


def mutations(document):
    for path in list(locations(document)):
        for value in SUBSTITUTES:
            yield edited(document, path, value)
        removed = deepcopy(document)
        parent = removed
        for key in path[:-1]:
            parent = parent[key]
        del parent[path[-1]]
        yield removed
        if isinstance(parent, dict):
            yield edited(document, (*path[:-1], "extra"), 1)


class ContractTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name).resolve()

    def check(self, assignment, result=None, observation=None, evidence=None):
        """Validate in-process. Strings and bytes are written as they are."""
        paths = []
        for name, document in (("assignment", assignment), ("result", result), ("observation", observation)):
            path = self.directory / f"{name}.json"
            if document is not None:
                data = document if isinstance(document, (str, bytes)) else json.dumps(document)
                path.write_bytes(data.encode() if isinstance(data, str) else data)
            paths.append(path if document is not None else None)
        return MODULE["check"](*paths, evidence)

    def assertReasons(self, report, *codes, field="reasons"):
        reported = {reason["code"] for reason in report[field]}
        self.assertEqual(reported, set(codes), report)
        self.assertLessEqual(reported, set(MODULE["REASONS"]))
        if field == "reasons":
            self.assertEqual(report["valid"], not codes)


class GoldenCaseTest(ContractTest):
    def test_each_case_reports_its_stated_outcome(self):
        for case in MANIFEST["cases"]:
            with self.subTest(case=case["id"]):
                options = [part for name in ("assignment", "result", "observation", "evidence") if case[name]
                           for part in (f"--{name}", FIXTURES / case[name])]
                completed = command("check", *options)
                self.assertEqual(completed.returncode, 0 if case["valid"] else 1, completed.stderr)
                report = json.loads(completed.stdout)
                self.assertReasons(report, *([case["reason"]] if case["reason"] else []))
                self.assertEqual(report["valid"], case["valid"])
                self.assertEqual(report["acceptance"], case["acceptance"])

    def test_manifest_covers_every_reason_and_fixture_file(self):
        self.assertEqual({case["reason"] for case in MANIFEST["cases"]} - {None}, set(MODULE["REASONS"]))
        guide = (CONTRACT / "references/external-runner-guide.md").read_text()
        for reason in MODULE["REASONS"]:
            self.assertIn(f"`{reason}`", guide)
        self.assertEqual(len({case["id"] for case in MANIFEST["cases"]}), len(MANIFEST["cases"]))
        used = {FIXTURES / case[name] for case in MANIFEST["cases"]
                for name in ("assignment", "result", "observation") if case[name]}
        evidence = {FIXTURES / case["evidence"] for case in MANIFEST["cases"] if case["evidence"]}
        for path in FIXTURES.rglob("*"):
            if path.is_file() and path.name != "manifest.json":
                self.assertTrue(path in used or evidence & set(path.parents), path)

    def test_fixtures_work_from_an_installed_copy(self):
        installed = self.directory / "orchestrate"
        shutil.copytree(CONTRACT, installed, ignore=shutil.ignore_patterns("__pycache__"))
        script = installed / "scripts/validate_external.py"
        completed = command("fixtures", script=script)
        self.assertEqual((completed.returncode, completed.stdout), (0, f"{len(MANIFEST['cases'])} cases, 0 failures\n"), completed.stderr)

        schema = installed / "schemas/external-result-v1.schema.json"
        original = schema.read_text()
        schema.write_text(original + "\n")
        completed = command("fixtures", script=script)
        self.assertEqual(completed.returncode, 1)
        self.assertIn("a published schema changed", completed.stdout)

        # A keyword in a branch the document never reaches still has to stop validation.
        schema.write_text(json.dumps(edited(json.loads(original), ("$defs", "review", "maxProperties"), 9)))
        completed = command("fixtures", script=script)
        self.assertEqual(completed.returncode, 2)
        self.assertIn("unsupported schema keywords: maxProperties", completed.stderr)


class SchemaTest(ContractTest):
    def test_published_schemas_are_frozen(self):
        self.assertEqual({item["path"]: item["sha256"] for item in MANIFEST["schemas"]},
                         {f"../../schemas/{path.name}": sha256(path.read_bytes()).hexdigest()
                          for path in (CONTRACT / "schemas").iterdir()})

    def test_schemas_stay_portable(self):
        def objects(schema):
            if isinstance(schema, dict):
                if schema.get("type") == "object":
                    yield schema
                for child in schema.values():
                    yield from objects(child)

        definitions = {}
        for name, schema in SCHEMAS.items():
            MODULE["check_schema"](schema)
            for item in objects(schema):
                self.assertEqual(item["required"], list(item["properties"]), name)
                self.assertIs(item["additionalProperties"], False)
            for key, definition in schema.get("$defs", {}).items():
                self.assertEqual(definitions.setdefault(key, definition), definition, key)

    def test_size_limits(self):
        for name, document, path, value in (
            ("result", "plan/completed.result.json", ("decisions", 0, "id"), ""),
            ("result", "review/first.result.json", ("review", "findings", 0, "anchors"), []),
            ("result", "review/first.result.json", ("review", "findings", 0, "anchors", 0, "line"), 0),
            ("assignment", "repair/assignment.json", ("priorFindings", 0, "finding", "anchors", 0, "line"), 0),
        ):
            with self.subTest(path=path):
                errors = [at for at, _ in MODULE["schema_errors"](edited(load(document), path, value),
                                                                 SCHEMAS[name], name)]
                self.assertEqual(len(errors), 1, errors)

    def test_guide_lists_every_nullable_field(self):
        def nullable(schema):
            if isinstance(schema, dict):
                for name, field in schema.get("properties", {}).items():
                    if "null" in field.get("type", ()) or {"type": "null"} in field.get("anyOf", ()):
                        yield name
                for child in schema.values():
                    yield from nullable(child)

        guide = (CONTRACT / "references/external-runner-guide.md").read_text()
        for name in ("assignment", "result"):
            section = guide.split(f"### {name.capitalize()} fields\n", 1)[1].strip().split("\n\n", 1)[0]
            listed = {field.split(".")[-1] for field in section.split("may be null")[0].split("`")[1::2]}
            self.assertEqual(listed, set(nullable(SCHEMAS[name])), name)

    @unittest.skipUnless(jsonschema, "jsonschema is not installed")
    def test_agrees_with_a_standard_validator(self):
        names = {name: {case[name] for case in MANIFEST["cases"] if case[name]} for name in SCHEMAS}
        names["result"] = {"plan/completed.result.json", "repair/disputed.result.json",
                           "re-review/completed.result.json", "review/blocked-for-high-risk.result.json"}
        for name, schema in SCHEMAS.items():
            jsonschema.Draft202012Validator.check_schema(schema)
            standard = jsonschema.Draft202012Validator(schema)
            answers = set()
            for document in map(load, sorted(names[name])):
                for value in (document, *mutations(document)):
                    accepted = standard.is_valid(value)
                    answers.add(accepted)
                    self.assertEqual(not list(MODULE["schema_errors"](value, schema, name)), accepted, value)
            self.assertEqual(answers, {True, False})
        for case in MANIFEST["cases"]:
            if case["schemaValid"] is not None:
                self.assertEqual(jsonschema.Draft202012Validator(SCHEMAS["result"]).is_valid(load(case["result"])),
                                 case["schemaValid"], case["id"])


class DocumentTest(ContractTest):
    """Malformed input and rules about the assignment and identity."""

    def setUp(self):
        super().setUp()
        self.plan = [load(f"plan/{name}.json") for name in ("assignment", "completed.result", "observation")]
        self.assignment, self.result, self.observation = self.plan

    def test_malformed_results_get_a_reason(self):
        for text, code in (
            ("null", "schema_violation"), ("[]", "schema_violation"), ('"done"', "schema_violation"),
            ("{}", "schema_violation"), (" \n", "malformed_json"), ("```json\n{}\n```", "malformed_json"),
            ('{"version": 1, "version": 1}', "malformed_json"), ('{"version": NaN}', "malformed_json"),
            ('{"version": 1e999}', "malformed_json"), ('{"report": "\\ud800"}', "malformed_json"),
            ("[" * 200_000, "malformed_json"), ("9" * 5000, "malformed_json"), (b"\xff{}", "malformed_json"),
        ):
            with self.subTest(text=text[:30]):
                self.assertReasons(self.check(self.assignment, text, self.observation), code)
        report = MODULE["check"](self.directory / "assignment.json", self.directory / "absent.json",
                                 self.directory / "observation.json")
        self.assertReasons(report, "missing_result")

    def test_version_follows_json_schema_number_rules(self):
        for version, codes in ((1.0, ()), (True, ("schema_violation",)), ("1", ("schema_violation",)),
                               (None, ("schema_violation",)), (0, ("unsupported_version",)),
                               (2.0, ("unsupported_version",)), (1.5, ("schema_violation",))):
            with self.subTest(version=version):
                self.assertReasons(self.check(self.assignment, {**self.result, "version": version},
                                              self.observation), *codes)

    def test_booleans_are_not_integers(self):
        result = load("review/first.result.json")
        self.assertReasons(self.check(
            load("review/assignment.json"), edited(result, ("review", "findings", 0, "anchors", 0, "line"), True),
            load("review/observation.json")), "schema_violation")

    def test_mutated_documents_never_crash(self):
        for name, evidence in (("implementation", "implementation/evidence"), ("re-review", "repair/evidence")):
            documents = [load(f"{name}/{part}.json") for part in ("assignment", "completed.result", "observation")]
            for index, document in enumerate(documents):
                for value in mutations(document):
                    changed = [*documents[:index], value, *documents[index + 1:]]
                    try:
                        report = self.check(*changed, FIXTURES / evidence)
                    except MODULE["UsageError"]:
                        self.assertTrue(index == 2 or value["input"]["snapshotScope"]
                                        != documents[0]["input"]["snapshotScope"], value)
                    else:
                        self.assertEqual(report["valid"], not report["reasons"])

    def test_assignment_rules(self):
        implementation, repair, review = (load(f"{name}/assignment.json") for name in
                                          ("implementation", "repair", "re-review"))
        link = {"acceptanceId": "AC-9", "run": "run.json", "resultId": "x"}
        for base, path, value in (
            (self.assignment, ("allowedPaths",), ["app.py"]),
            (implementation, ("allowedPaths",), []),
            (implementation, ("allowedPaths",), ["../app.py"]),
            (implementation, ("allowedPaths",), ["/etc/hosts"]),
            (implementation, ("acceptance",), []),
            (load("review/assignment.json"), ("acceptance",), []),
            (implementation, ("input", "revision"), None),
            (repair, ("input", "revision"), None),
            (implementation, ("input", "snapshotScope", "paths"), []),
            (repair, ("input", "snapshotScope", "paths"), []),
            (review, ("input", "snapshotScope", "paths"), []),
            (repair, ("input", "changeState"), "unknown"),
            (review, ("input", "changeState"), "unknown"),
            (implementation, ("acceptance", 1, "id"), "AC-1"),
            (implementation, ("priorFindings",), repair["priorFindings"]),
            (implementation, ("workspace",), "work"),
            (implementation, ("evidenceDirectory",), "evidence"),
            (implementation, ("evidence",), review["evidence"]),
            (implementation, ("approvals", 0, "resultSha256"), "approved"),
            (implementation, ("role",), "reviewer"),
            (repair, ("priorFindings",), []),
            (repair, ("priorFindings", 1, "finding", "id"), "F-1"),
            (repair, ("input", "changeId"), None),
            (review, ("input", "changeId"), None),
            (review, ("priorFindings", 0, "disposition", "findingId"), "F-2"),
            (review, ("evidence", 0), link),
            (review, ("evidence", 0, "run"), "../run.json"),
            (review, ("input", "snapshotScope", "paths"), ["./app.py"]),
        ):
            with self.subTest(phase=base["phase"], path=path, value=value):
                self.assertReasons(self.check(edited(base, path, value)), "invalid_assignment")
        self.assertReasons(self.check("{"), "invalid_assignment")
        self.assertReasons(self.check({**self.assignment, "version": 2}), "invalid_assignment")

    def test_approval_must_cover_the_phase_the_mode_requires(self):
        implementation, repair, rereview = (load(f"{name}/assignment.json") for name in
                                            ("implementation", "repair", "re-review"))
        design, first = load("design/assignment.json"), load("review/assignment.json")
        approval = implementation["approvals"][0]
        for assignment, mode, needed in (
            (design, "balanced", None), (implementation, "balanced", "plan"), (repair, "balanced", "plan"),
            (rereview, "balanced", None), (implementation, "autonomous", None), (repair, "autonomous", None),
            ({**design, "phase": "investigation", "role": "investigator"}, "supervised", None),
            (design, "supervised", "investigation"), (self.assignment, "supervised", "design"),
            (implementation, "supervised", "plan"), (first, "supervised", "implementation"),
            (repair, "supervised", "review"), (rereview, "supervised", "repair"),
        ):
            for phase in ("investigation", "design", "plan", "implementation", "repair", "review"):
                with self.subTest(phase=assignment["phase"], mode=mode, approved=phase):
                    approved = {**assignment, "mode": mode, "approvals": [{**approval, "phase": phase}]}
                    self.assertReasons(self.check(approved),
                                       *(["missing_approval"] if needed not in (None, phase) else []))

    def test_read_only_definition_phases_may_leave_details_open(self):
        for phase, role in (("investigation", "investigator"), ("design", "designer")):
            assignment = {**self.assignment, "phase": phase, "role": role}
            assignment["input"] = {**assignment["input"], "changeState": "unknown"}
            assignment["input"]["snapshotScope"] = {"scheme": "git-inputs-v1", "paths": []}
            self.assertReasons(self.check(assignment))
            result = {**self.result, "phase": phase}
            result["definition"] = {**result["definition"], "acceptance": self.assignment["acceptance"]}
            self.assertReasons(self.check({**self.assignment, "phase": phase, "role": role}, result, self.observation))

    def test_supervised_review_after_a_new_implementation(self):
        # Dispositions describe the repair under review, so a new implementation starts without them.
        assignment = {**load("re-review/assignment.json"), "mode": "supervised"}
        approval = load("repair/assignment.json")["approvals"][0]
        replanned = deepcopy(assignment)
        for row in replanned["priorFindings"]:
            row["disposition"] = None
        for value, needed, other in ((assignment, "repair", "implementation"),
                                     (replanned, "implementation", "repair")):
            self.assertReasons(self.check({**value, "approvals": [{**approval, "phase": needed}]}))
            self.assertReasons(self.check({**value, "approvals": [{**approval, "phase": other}]}), "missing_approval")

    def test_a_result_cannot_make_up_for_a_missing_approval(self):
        # The brief, the plan and the phase can all claim approval. Only the assignment's list counts.
        assignment = load("implementation/unapproved.assignment.json")
        assignment["brief"] += "\nstatus: explicitly approved by the user\n"
        result = load("implementation/completed.result.json")
        observation = load("implementation/observation.json")
        evidence = FIXTURES / "implementation/evidence"
        self.assertReasons(self.check(assignment, result, observation, evidence), "missing_approval")
        self.assertReasons(self.check(assignment, {**result, "approvals": [{"phase": "plan"}]}, observation,
                                      evidence), "missing_approval")
        refusal = {**result, "status": "needs_decision", "decisions": self.result["decisions"]}
        self.assertReasons(self.check(assignment, refusal, observation, evidence), "missing_approval")

    def test_approval_digest_matches_the_plan_fixture(self):
        digest = sha256((FIXTURES / "plan/completed.result.json").read_bytes()).hexdigest()
        for name in ("implementation", "repair"):
            self.assertEqual(load(f"{name}/assignment.json")["approvals"][0]["resultSha256"], digest)

    def test_status_rules(self):
        definition = self.result["definition"]
        blocker = {"cause": "No access", "needed": "Access"}
        for changes, codes in (
            ({"status": "blocked"}, ("status_inconsistent",)),
            ({"status": "failed", "definition": None}, ("status_inconsistent",)),
            ({"status": "failed", "blockers": [blocker], "definition": None}, ()),
            ({"blockers": [blocker]}, ("status_inconsistent",)),
            ({"status": "needs_decision", "decisions": []}, ("status_inconsistent",)),
            ({"status": "blocked", "blockers": [blocker],
              "definition": edited(definition, ("acceptance",), definition["acceptance"][:1])}, ("acceptance_mismatch",)),
            ({"status": "blocked", "blockers": [blocker],
              "definition": edited(definition, ("acceptance", 0, "expected"), None)}, ()),
            ({"change": load("implementation/completed.result.json")["change"]}, ("status_inconsistent",)),
            ({"definition": edited(definition, ("acceptance", 0, "expected"), None)}, ("status_inconsistent",)),
            ({"definition": edited(definition, ("acceptance", 0, "resultIds"), [])}, ("status_inconsistent",)),
            ({"definition": edited(definition, ("acceptance",), definition["acceptance"][:1])}, ("acceptance_mismatch",)),
        ):
            with self.subTest(changes=changes):
                self.assertReasons(self.check(self.assignment, {**self.result, **changes}, self.observation), *codes)
        extra = {**definition["acceptance"][0], "id": "AC-3", "criterion": "New"}
        added = edited(self.result, ("definition", "acceptance"), [*definition["acceptance"], extra])
        self.assertReasons(self.check(self.assignment, added, self.observation))

    def test_a_completed_plan_needs_acceptance(self):
        result = edited(self.result, ("definition", "acceptance"), [])
        self.assertReasons(self.check({**self.assignment, "acceptance": []}, result, self.observation),
                           "status_inconsistent")

    def test_read_only_phases_leave_the_checkout_alone(self):
        for path, value in ((("changedPaths",), ["__pycache__/app.pyc"]), (("snapshots", 0, "changeId"), "0" * 64),
                            (("snapshots", 0, "changeState"), "unknown"), (("snapshots", 0, "revision"), "0" * 40),
                            (("snapshots", 0, "checkout"), "another-checkout")):
            with self.subTest(path=path):
                self.assertReasons(self.check(self.assignment, self.result, edited(self.observation, path, value)),
                                   "input_changed")

    def test_exit_codes(self):
        self.check(*self.plan)
        assignment, result, observation = (self.directory / f"{name}.json" for name in
                                           ("assignment", "result", "observation"))
        self.assertEqual(command("check", "--assignment", assignment).returncode, 0)
        both = ("check", "--assignment", assignment, "--result", result)
        self.assertEqual(command(*both, "--observation", observation).returncode, 0)
        self.assertEqual(command(*both).returncode, 2)
        snapshot = self.observation["snapshots"][0]
        conflicting = {**snapshot, "changeId": "0" * 64,
                       "snapshotScope": {**snapshot["snapshotScope"], "paths": ["test_app.py", "app.py"]}}
        elsewhere = edited(snapshot, ("snapshotScope", "paths"), ["app.py"])
        for value in ("", "{}", {**self.observation, "version": 2}, {**self.observation, "snapshots": []},
                      {**self.observation, "snapshots": [elsewhere]},
                      {**self.observation, "snapshots": [snapshot, conflicting]},
                      {**self.observation, "changedPaths": ["../app.py"]}):
            with self.subTest(observation=value):
                observation.write_text(value if isinstance(value, str) else json.dumps(value))
                completed = command(*both, "--observation", observation)
                self.assertEqual((completed.returncode, completed.stdout), (2, ""))
                self.assertNotIn("Traceback", completed.stderr)
        result.write_text("{")
        shutil.copyfile(FIXTURES / "plan/observation.json", observation)
        self.assertEqual(command(*both, "--observation", observation).returncode, 1)


class EvidenceTest(ContractTest):
    """Implementation results against altered run records."""

    def setUp(self):
        super().setUp()
        self.evidence = self.directory / "evidence"
        shutil.copytree(FIXTURES / "implementation/evidence/suite", self.evidence / "suite")
        self.record = self.evidence / "suite/run.json"
        self.run = json.loads(self.record.read_text())
        self.documents = [load(f"implementation/{name}.json") for name in
                          ("assignment", "completed.result", "observation")]

    def outcome(self, run=None, result=None, observation=None, evidence=None):
        if run is not None:
            self.record.write_text(run if isinstance(run, str) else json.dumps(run))
        assignment, original, observed = self.documents
        return self.check(assignment, result or original, observation or observed, evidence or self.evidence)

    def test_altered_runs_do_not_count(self):
        first = ("results", 0)
        for path, value, code in (
            (("version",), 2, "evidence_missing"),
            (("version",), True, "evidence_missing"),
            ((*first, "id"), "test_app.DisplayNameTest.test_rejects_empty", "evidence_missing"),
            ((*first, "invocationIds"), [], "evidence_missing"),
            ((*first, "invocationIds"), ["suite", "absent"], "evidence_missing"),
            ((*first, "artifacts"), [], "evidence_missing"),
            ((*first, "artifacts", 0, "path"), "absent.txt", "evidence_missing"),
            ((*first, "artifacts", 0, "path"), "../suite/suite.txt", "evidence_missing"),
            ((*first, "artifacts", 0, "path"), str(self.evidence / "suite/suite.txt"), "evidence_missing"),
            ((*first, "artifacts", 0, "provenance"), "agentObservation", "evidence_missing"),
            ((*first, "artifacts", 0, "provenance"), "trustMe", "evidence_missing"),
            ((*first, "observed"), None, "evidence_not_passed"),
            ((*first, "observed"), " ", "evidence_not_passed"),
            (("invocations", "suite", "exitCode"), None, "evidence_not_passed"),
            (("invocations", "suite", "exitCode"), False, "evidence_missing"),
            (("invocations", "suite", "matchedCount"), 0, "evidence_zero_match"),
            (("invocations", "suite", "matchedCount"), 0.0, "evidence_zero_match"),
            (("invocations", "suite", "matchedCount"), False, "evidence_missing"),
            (("invocations", "suite", "matchedCount"), "0", "evidence_missing"),
            (("changeId",), "0" * 64, "evidence_stale"),
            (("endSnapshot", "changeId"), None, "evidence_stale"),
            (("endSnapshot", "changeState"), "unknown", "evidence_stale"),
            (("revision",), "0" * 40, "evidence_stale"),
            (("checkout",), "another-checkout", "evidence_stale"),
            (("snapshotScope", "scheme"), "other-v1", "evidence_stale"),
        ):
            with self.subTest(path=path, value=value):
                self.assertReasons(self.outcome(edited(self.run, path, value)), code)
        for outcome in ("failed", "skipped", "blocked", "unknown", "PASSED"):
            with self.subTest(outcome=outcome):
                self.assertReasons(self.outcome(edited(self.run, (*first, "outcome"), outcome)), "evidence_not_passed")
        for text in ("", "[]", "{", "[" * 200_000):
            self.assertReasons(self.outcome(text or " "), "evidence_missing")

    def test_malformed_runs_never_crash(self):
        for value in mutations(self.run):
            report = self.outcome(value)
            self.assertLessEqual({reason["code"] for reason in report["reasons"]},
                                 {"evidence_missing", "evidence_zero_match", "evidence_not_passed", "evidence_stale"})

    def test_unknown_run_fields_and_nonzero_suites_are_accepted(self):
        run = edited(edited(self.run, ("host",), "ci"), ("invocations", "suite", "exitCode"), 1)
        run["results"][0]["note"] = "extra"
        report = self.outcome(run)
        self.assertReasons(report)
        self.assertEqual(set(report["acceptance"].values()), {"met"})

    def test_a_narrow_scope_cannot_hide_an_edit(self):
        # The runner even took a matching final snapshot of the narrow scope.
        narrow = {"scheme": "git-inputs-v1", "paths": ["test_app.py"]}
        observation = deepcopy(self.documents[2])
        observation["snapshots"].append({**observation["snapshots"][0], "snapshotScope": narrow})
        self.assertReasons(self.outcome({**self.run, "snapshotScope": narrow}, observation=observation), "evidence_stale")

        # A changed path outside the assigned input scope has to be covered too.
        assignment, _, observed = self.documents
        assignment["allowedPaths"].append("limits.py")
        observed["changedPaths"].append("limits.py")
        result = edited(self.documents[1], ("change", "changedPaths"), observed["changedPaths"])
        self.assertReasons(self.outcome(self.run, result=result), "evidence_stale")

    def test_a_wider_scope_needs_its_own_final_snapshot(self):
        wide = {"scheme": "git-inputs-v1", "paths": ["app.py", "config.py", "test_app.py"]}
        run = edited(edited({**self.run, "snapshotScope": wide}, ("changeId",), "a" * 64),
                     ("endSnapshot", "changeId"), "a" * 64)
        self.assertReasons(self.outcome(run), "evidence_stale")
        observation = deepcopy(self.documents[2])
        observation["snapshots"].append({**observation["snapshots"][0], "snapshotScope": wide, "changeId": "a" * 64})
        self.assertReasons(self.outcome(run, observation=observation))

    def test_evidence_cannot_escape_through_paths_or_symlinks(self):
        outside = self.directory / "outside"
        shutil.copytree(self.evidence / "suite", outside)
        (self.evidence / "linked").symlink_to(outside)
        (self.evidence / "loop").symlink_to("loop")
        _, original, _ = self.documents
        for run, code in (("linked/run.json", "evidence_missing"), ("loop", "evidence_missing"),
                          ("suite", "evidence_missing"), ("absent/run.json", "evidence_missing"),
                          ("../outside/run.json", "unsafe_path"), (str(outside / "run.json"), "unsafe_path"),
                          ("suite\\run.json", "unsafe_path"), ("suite/\0run.json", "unsafe_path")):
            with self.subTest(run=run):
                result = deepcopy(original)
                for link in result["change"]["evidence"]:
                    link["run"] = run
                self.assertReasons(self.outcome(result=result), code)
        report = self.evidence / "suite/suite.txt"
        report.unlink()
        report.symlink_to(outside / "suite.txt")
        self.assertReasons(self.outcome(), "evidence_missing")
        report.unlink()
        report.write_text("\n")
        self.assertReasons(self.outcome(), "evidence_missing")
        self.assertReasons(self.check(*self.documents), "evidence_missing")

    def test_every_citation_has_to_qualify(self):
        shutil.copytree(FIXTURES / "implementation/evidence/failed", self.evidence / "failed")
        _, result, _ = self.documents
        links = result["change"]["evidence"]
        links.append({**links[0], "run": "failed/run.json"})
        report = self.outcome()
        self.assertReasons(report, "evidence_not_passed")
        self.assertEqual(report["acceptance"], {"AC-1": "unmet", "AC-2": "met"})
        # Citing some other passing test does not replace the planned one.
        links[:] = [{**links[1], "acceptanceId": "AC-1"}, links[1]]
        self.assertReasons(self.outcome(), "evidence_missing")

    def test_manual_evidence_waits_for_a_human(self):
        manual = edited(self.run, ("results", 0, "outcome"), "manual")
        manual["results"][0]["artifacts"][0]["provenance"] = "agentObservation"
        for invocations in (["suite"], []):
            report = self.outcome(edited(manual, ("results", 0, "invocationIds"), invocations))
            self.assertReasons(report)
            self.assertEqual(report["acceptance"], {"AC-1": "pending_confirmation", "AC-2": "met"})
        manual["results"][0]["artifacts"] = []
        self.assertReasons(self.outcome(manual), "evidence_missing")
        manual["results"][0]["artifacts"] = [{"path": "suite.txt", "provenance": "agentObservation"}]
        # A server may still be running, so only a passed result needs an exit status.
        self.run["invocations"]["server"] = {**self.run["invocations"]["suite"], "exitCode": None, "matchedCount": None}
        self.run["results"][0] = {**manual["results"][0], "invocationIds": ["server"]}
        self.assertReasons(self.outcome(self.run))

    def test_unfinished_work_explains_evidence_gaps_as_warnings(self):
        result = {**self.documents[1], "status": "failed", "blockers": [{"cause": "x", "needed": "y"}]}
        report = self.outcome(edited(self.run, ("results", 0, "outcome"), "failed"), result=result)
        self.assertReasons(report)
        self.assertReasons(report, "evidence_not_passed", field="warnings")
        self.assertEqual(report["acceptance"], {"AC-1": "unmet", "AC-2": "met"})

    def test_a_writer_always_reports_its_change(self):
        result = {**self.documents[1], "change": None}
        blocked = {**result, "status": "blocked", "blockers": [{"cause": "x", "needed": "y"}]}
        asking = {**result, "status": "needs_decision", "decisions": load("plan/completed.result.json")["decisions"]}
        for value in (result, blocked, asking):
            with self.subTest(status=value["status"]):
                self.assertReasons(self.outcome(result=value), "status_inconsistent")

    def test_observation_cannot_contradict_itself(self):
        # The input scope has a new fingerprint although no file inside it is said to have changed.
        assignment, result, observation = self.documents
        assignment["allowedPaths"].append("notes.md")
        for changed in ([], ["notes.md"]):
            with self.subTest(changed=changed), self.assertRaises(MODULE["UsageError"]):
                observation["changedPaths"] = changed
                self.outcome(result=edited(result, ("change", "changedPaths"), changed))
        # The reverse: the starting snapshot reused as the final one, with a run from before the edit.
        observation["changedPaths"] = ["app.py"]
        before = edited(observation, ("snapshots", 0, "changeId"), assignment["input"]["changeId"])
        early = edited(edited(self.run, ("changeId",), assignment["input"]["changeId"]),
                       ("endSnapshot", "changeId"), assignment["input"]["changeId"])
        with self.assertRaises(MODULE["UsageError"]):
            self.outcome(early, edited(result, ("change", "changedPaths"), ["app.py"]), before)
        # Without a starting or final fingerprint there is nothing to contradict.
        blocked = {**edited(result, ("change", "changedPaths"), []), "status": "blocked",
                   "blockers": [{"cause": "x", "needed": "y"}]}
        observation["changedPaths"] = []
        self.assertReasons(self.outcome(result=blocked, observation=edited(
            observation, ("snapshots", 0, "changeId"), None)))
        assignment["input"]["changeId"] = blocked["input"]["changeId"] = None
        self.assertReasons(self.outcome(result=blocked))

    def test_a_new_attempt_can_cite_a_run_the_runner_made(self):
        assignment, result, observation = self.documents
        final = {name: observation["snapshots"][0][name] for name in ("changeId", "changeState")}
        assignment["input"].update(final)
        result["input"].update(final)
        observation["changedPaths"] = result["change"]["changedPaths"] = []
        self.assertReasons(self.outcome())

    def test_extra_citations_do_not_replace_assigned_ones(self):
        links = self.documents[1]["change"]["evidence"]
        links.append({**links[1], "acceptanceId": "AC-1"})
        self.assertReasons(self.outcome())
        del links[0]
        report = self.outcome()
        self.assertReasons(report, "evidence_missing")
        self.assertEqual(report["acceptance"]["AC-1"], "unmet")

    def test_an_unplanned_item_is_never_met_without_a_human(self):
        assignment, result, observation = self.documents
        assignment["acceptance"][0]["resultIds"] = []
        links = result["change"]["evidence"]
        # An unrelated passing test qualifies as a citation, but only a human can accept it as proof.
        links[0]["resultId"] = links[1]["resultId"]
        report = self.outcome()
        self.assertReasons(report)
        self.assertEqual(report["acceptance"], {"AC-1": "pending_confirmation", "AC-2": "met"})
        failed = edited(self.run, ("results", 1, "outcome"), "failed")
        self.assertReasons(self.outcome(failed), "evidence_not_passed")
        del links[0]
        report = self.outcome(self.run)
        self.assertReasons(report, "evidence_missing")
        self.assertEqual(report["acceptance"]["AC-1"], "unmet")
        repair = load("repair/assignment.json")
        repair["acceptance"][0]["resultIds"] = []
        self.assertReasons(self.check(repair))

    def test_unknown_identities_never_match_each_other(self):
        for name, value in (("changeId", None), ("changeState", "unknown")):
            with self.subTest(name=name):
                run = edited(edited(self.run, (name,), value), ("endSnapshot", name), value)
                observation = edited(self.documents[2], ("snapshots", 0, name), value)
                self.assertReasons(self.outcome(run, observation=observation), "evidence_stale")

    def test_a_writer_that_moves_head_changed_its_input(self):
        observation = edited(self.documents[2], ("snapshots", 0, "revision"), "0" * 40)
        self.assertReasons(self.outcome(observation=observation), "input_changed")

    def test_unmodified_verification_run_fixture(self):
        assignment, result, observation = self.documents
        run = json.loads((ROOT / "verify/fixtures/run.json").read_text())
        target = {name: run[name] for name in ("checkout", "revision", "changeId", "changeState")}
        assignment["input"].update(target)
        result["input"].update(target)
        observation["snapshots"][0].update(target)
        observation["changedPaths"] = result["change"]["changedPaths"] = []
        prefix = "test_app.DisplayNameTest."
        for result_id, codes, state in (
            (prefix + "test_rejects_empty", (), "met"),
            (prefix + "test_accepts_40_typo", ("evidence_zero_match",), "unmet"),
            ("display-name.expression", (), "pending_confirmation"),
            (prefix + "test_accepts_40", ("evidence_not_passed",), "unmet"),
            (prefix + "test_browser", ("evidence_not_passed",), "unmet"),
            ("display-name.form", ("evidence_not_passed",), "unmet"),
        ):
            with self.subTest(result_id=result_id):
                assignment["acceptance"] = [{"id": "AC-1", "criterion": "x", "expected": None, "resultIds": [result_id]}]
                result["change"]["evidence"] = [{"acceptanceId": "AC-1", "run": "run.json", "resultId": result_id}]
                report = self.outcome(evidence=ROOT / "verify/fixtures")
                self.assertReasons(report, *codes)
                self.assertEqual(report["acceptance"], {"AC-1": state})


class FindingTest(ContractTest):
    """Repair dispositions and review verdicts."""

    def test_dispositions_account_for_every_open_finding(self):
        assignment, result, observation = (load(f"repair/{name}.json") for name in
                                           ("assignment", "disputed.result", "observation"))
        evidence = FIXTURES / "repair/evidence"
        fixed, disputed = result["change"]["dispositions"]
        blocked = {**disputed, "disposition": "blocked"}
        blocker = [{"cause": "x", "needed": "y"}]
        for rows, status, codes in (
            ([fixed], "completed", ("finding_unaccounted",)),
            ([fixed, disputed, {**fixed, "findingId": "F-9"}], "completed", ("finding_unaccounted",)),
            ([fixed, disputed, fixed], "completed", ("duplicate_id",)),
            ([fixed, blocked], "completed", ("status_inconsistent",)),
            ([fixed, blocked], "failed", ()),
            ([fixed, blocked], "blocked", ()),
            ([fixed], "failed", ("finding_unaccounted",)),
        ):
            with self.subTest(rows=[row["findingId"] for row in rows], status=status):
                value = edited(result, ("change", "dispositions"), rows)
                value.update(status=status, blockers=blocker if status != "completed" else [])
                self.assertReasons(self.check(assignment, value, observation, evidence), *codes)
        # A closed finding needs no disposition.
        assignment["priorFindings"][1]["finding"]["status"] = "withdrawn"
        self.assertReasons(self.check(assignment, edited(result, ("change", "dispositions"), [fixed]),
                                      observation, evidence))

    def test_only_a_dispute_needs_an_anchor(self):
        assignment, result, observation = (load(f"repair/{name}.json") for name in
                                           ("assignment", "disputed.result", "observation"))
        result["change"]["dispositions"][0]["anchors"] = []
        self.assertReasons(self.check(assignment, result, observation, FIXTURES / "repair/evidence"))

    def test_implementation_has_no_dispositions(self):
        result = load("implementation/completed.result.json")
        result["change"]["dispositions"] = load("repair/disputed.result.json")["change"]["dispositions"][:1]
        self.assertReasons(self.check(load("implementation/assignment.json"), result,
                                      load("implementation/observation.json"), FIXTURES / "implementation/evidence"),
                           "finding_unaccounted")

    def test_verdicts_fit_open_findings_and_status(self):
        assignment, result, observation = (load(f"review/{name}.json") for name in
                                           ("assignment", "first.result", "observation"))
        finding = result["review"]["findings"][0]
        for verdict, severities, valid in (
            ("approve", (), True), ("approve", ("low",), False),
            ("approve_with_comments", (), True), ("approve_with_comments", ("medium", "low"), True),
            ("approve_with_comments", ("low", "critical"), False),
            ("request_changes", ("low",), True), ("request_changes", (), False), (None, ("high",), False),
        ):
            with self.subTest(verdict=verdict, severities=severities):
                rows = [{**finding, "id": f"F-{index}", "severity": severity} for index, severity in enumerate(severities)]
                value = {**result, "review": {**result["review"], "verdict": verdict, "findings": rows}}
                self.assertReasons(self.check(assignment, value, observation),
                                   *([] if valid else ["verdict_inconsistent"]))
        claimed = {**result, "status": "blocked", "blockers": [{"cause": "x", "needed": "y"}]}
        self.assertReasons(self.check(assignment, claimed, observation), "verdict_inconsistent")

    def test_high_risk_reviewer_may_finish_a_high_risk_review(self):
        result = edited(load("review/first.result.json"), ("review", "requiredRole"), "high-risk-reviewer")
        assignment = {**load("review/assignment.json"), "role": "high-risk-reviewer"}
        self.assertReasons(self.check(assignment, result, load("review/observation.json")))

    def test_review_without_evidence_is_valid_but_unmet(self):
        report = self.check(*(load(f"review/{name}.json") for name in ("assignment", "first.result", "observation")))
        self.assertReasons(report)
        self.assertReasons(report, "evidence_missing", field="warnings")
        self.assertEqual(report["acceptance"], {"AC-1": "unmet", "AC-2": "unmet"})

    def test_review_without_planned_results_or_a_commit(self):
        assignment, result, observation = (load(f"re-review/{name}.json") for name in
                                           ("assignment", "completed.result", "observation"))
        evidence = FIXTURES / "repair/evidence"
        for item in assignment["acceptance"]:
            item["resultIds"] = []
        report = self.check(assignment, result, observation, evidence)
        self.assertReasons(report)
        self.assertEqual(set(report["acceptance"].values()), {"pending_confirmation"})

        # Nothing identifies the tested commit, so even matching records cannot count.
        copied = self.directory / "evidence"
        shutil.copytree(evidence, copied)
        run = json.loads((copied / "run.json").read_text())
        for document in (run, run["endSnapshot"], assignment["input"], result["input"], observation["snapshots"][0]):
            document["revision"] = None
        (copied / "run.json").write_text(json.dumps(run))
        report = self.check(assignment, result, observation, copied)
        self.assertReasons(report)
        self.assertReasons(report, "evidence_stale", field="warnings")
        self.assertEqual(set(report["acceptance"].values()), {"unmet"})

    def test_rereview_can_reopen_a_closed_finding(self):
        assignment, result, observation = (load(f"re-review/{name}.json") for name in
                                           ("assignment", "completed.result", "observation"))
        assignment["priorFindings"][1]["finding"]["status"] = "resolved"
        result["review"]["findings"][1]["status"] = "open"
        self.assertReasons(self.check(assignment, result, observation, FIXTURES / "repair/evidence"))

    def test_unassigned_acceptance_ids_are_rejected(self):
        assignment, result, observation = (load(f"review/{name}.json") for name in
                                           ("assignment", "first.result", "observation"))
        result["review"]["verificationGaps"][0]["acceptanceId"] = "AC-9"
        self.assertReasons(self.check(assignment, result, observation), "acceptance_mismatch")


if __name__ == "__main__":
    unittest.main()
