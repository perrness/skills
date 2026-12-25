"""Validate external phase contract version 1 documents and their golden fixtures."""

import argparse
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path, PurePosixPath
import re
import sys


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "fixtures/external-v1/manifest.json"
KEYWORDS = {"$schema", "$id", "title", "description", "$defs", "$ref", "type", "properties", "required",
            "additionalProperties", "items", "enum", "anyOf", "minItems", "minLength", "minimum"}
REASONS = (
    "missing_result", "malformed_json", "unsupported_version", "schema_violation",
    "invalid_assignment", "missing_approval",
    "identity_mismatch", "input_mismatch", "input_changed",
    "status_inconsistent", "duplicate_id", "acceptance_mismatch", "unsafe_path", "changed_paths_mismatch",
    "path_out_of_scope",
    "evidence_missing", "evidence_zero_match", "evidence_not_passed", "evidence_stale",
    "finding_unaccounted", "dispute_without_evidence", "verdict_inconsistent", "reviewer_role_insufficient",
)
DEFINITION_PHASES = ("investigation", "design", "plan")
WRITER_PHASES = ("implementation", "repair")
ROLES = {
    "investigation": {"investigator"},
    "design": {"designer"},
    "plan": {"planner"},
    "implementation": {"implementer"},
    "repair": {"implementer"},
    "review": {"reviewer", "high-risk-reviewer"},
}
# The part of Verification Run v1 that evidence rules read. Unknown keys are allowed.
RUN_SNAPSHOT = {
    "checkout": {"type": "string"},
    "revision": {"type": ["string", "null"]},
    "changeId": {"type": ["string", "null"]},
    "changeState": {"type": "string", "enum": ["clean", "changed", "unknown"]},
}


def shape(properties):
    return {"type": "object", "required": list(properties), "properties": properties}


def array(items):
    return {"type": "array", "items": items}


RUN = shape({
    "version": {"type": "integer", "enum": [1]},
    **RUN_SNAPSHOT,
    "endSnapshot": shape(RUN_SNAPSHOT),
    "snapshotScope": shape({"scheme": {"type": "string"}, "paths": array({"type": "string"})}),
    "invocations": {"type": "object"},
    "results": array(shape({
        "id": {"type": "string"},
        "outcome": {"type": "string"},
        "observed": {"type": ["string", "null"]},
        "invocationIds": array({"type": "string"}),
        "artifacts": array(shape({"path": {"type": "string"}, "provenance": {"type": "string"}})),
    })),
})
INVOCATION = shape({
    "exitCode": {"type": ["integer", "null"]},
    "matchedCount": {"type": ["integer", "null"], "minimum": 0},
})


class UsageError(Exception):
    """The runner's own input or this installation is unusable."""


class Unqualified(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


# Strict JSON and the limited JSON Schema dialect

def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON field {key!r}")
        result[key] = value
    return result


def parse(data):
    try:
        value = json.loads(data.decode("utf-8"), object_pairs_hook=unique_object)
        # Python accepts NaN, overflowing numbers and unpaired surrogates. Encoding rejects them.
        json.dumps(value, ensure_ascii=False, allow_nan=False).encode("utf-8")
    except RecursionError:
        raise ValueError("JSON is nested too deeply") from None
    return value


def is_integer(value):
    return not isinstance(value, bool) and (
        isinstance(value, int) or isinstance(value, float) and value.is_integer())


TYPES = {
    "object": lambda value: isinstance(value, dict),
    "array": lambda value: isinstance(value, list),
    "string": lambda value: isinstance(value, str),
    "integer": is_integer,
    "null": lambda value: value is None,
}


def check_schema(schema):
    """Refuse a schema that uses anything schema_errors does not implement."""
    unsupported = set(schema) - KEYWORDS
    if unsupported:
        raise UsageError(f"unsupported schema keywords: {', '.join(sorted(unsupported))}")
    if "$ref" in schema and set(schema) != {"$ref"}:
        raise UsageError("$ref cannot have sibling keywords")
    if schema.get("additionalProperties", False) is not False:
        raise UsageError("additionalProperties must be false")
    for name in ("$defs", "properties"):
        for child in schema.get(name, {}).values():
            check_schema(child)
    for child in (*schema.get("anyOf", ()), *([schema["items"]] if "items" in schema else ())):
        check_schema(child)


def load_schema(name):
    path = ROOT / f"schemas/external-{name}-v1.schema.json"
    try:
        schema = parse(path.read_bytes())
    except (OSError, ValueError) as error:
        raise UsageError(f"cannot read {path}: {error}") from None
    check_schema(schema)
    return schema


def schema_errors(value, schema, at, root=None):
    """Yield (location, message) for each mismatch."""
    root = root or schema
    if "$ref" in schema:
        yield from schema_errors(value, root["$defs"][schema["$ref"].removeprefix("#/$defs/")], at, root)
        return
    if "anyOf" in schema:
        failures = [list(schema_errors(value, option, at, root)) for option in schema["anyOf"]]
        if all(failures):
            # Contract unions list the object form before null, so its errors are the useful ones.
            yield from failures[0]
    if "type" in schema:
        types = [schema["type"]] if isinstance(schema["type"], str) else schema["type"]
        if not any(TYPES[name](value) for name in types):
            yield at, f"expected {' or '.join(types)}"
            return
    if "enum" in schema and not any(
            isinstance(value, bool) == isinstance(item, bool) and value == item for item in schema["enum"]):
        yield at, f"expected one of {json.dumps(schema['enum'])}"
    if isinstance(value, str) and len(value) < schema.get("minLength", 0):
        yield at, "must not be empty"
    if "minimum" in schema and is_integer(value) and value < schema["minimum"]:
        yield at, f"must be at least {schema['minimum']}"
    if isinstance(value, list):
        if len(value) < schema.get("minItems", 0):
            yield at, f"needs at least {schema['minItems']} item(s)"
        for index, item in enumerate(value):
            yield from schema_errors(item, schema.get("items", {}), f"{at}[{index}]", root)
    if isinstance(value, dict):
        properties = schema.get("properties", {})
        for name in schema.get("required", ()):
            if name not in value:
                yield f"{at}.{name}", "required field is missing"
        for name, item in value.items():
            if name in properties:
                yield from schema_errors(item, properties[name], f"{at}.{name}", root)
            elif "additionalProperties" in schema:
                yield f"{at}.{name}", "unknown field"


# Shared rules

def safe_path(value):
    """Accept a normalized relative path with forward slashes."""
    return not set("\\\0") & set(value) and all(part not in ("", ".", "..") for part in value.split("/"))


def duplicates(ids):
    return sorted(name for name, count in Counter(ids).items() if count > 1)


def scope_key(snapshot):
    return frozenset(snapshot["snapshotScope"]["paths"])


def open_findings(assignment):
    return {row["finding"]["id"] for row in assignment["priorFindings"] if row["finding"]["status"] == "open"}


# Validation layers. Each yields (code, location, message) and a failing layer stops validation.

def assignment_problems(assignment):
    phase = assignment["phase"]
    writer, review = phase in WRITER_PHASES, phase == "review"
    acceptance = [item["id"] for item in assignment["acceptance"]]
    prior = assignment["priorFindings"]
    paths = (*assignment["allowedPaths"], *assignment["input"]["snapshotScope"]["paths"],
             *(link["run"] for link in assignment["evidence"]))
    directory = assignment["evidenceDirectory"]
    rules = (
        (assignment["role"] in ROLES[phase], "role", f"{assignment['role']} cannot run {phase}"),
        (acceptance or not (writer or review), "acceptance", f"{phase} needs acceptance items"),
        (not duplicates(acceptance), "acceptance", "acceptance IDs must be unique"),
        (assignment["input"]["changeId"] is not None or phase not in ("repair", "review"),
         "input.changeId", f"{phase} needs an input fingerprint"),
        (assignment["input"]["revision"] is not None or not writer, "input.revision", f"{phase} needs a commit"),
        (assignment["input"]["changeState"] != "unknown" or phase not in ("repair", "review"),
         "input.changeState", f"{phase} needs a known input"),
        (assignment["input"]["snapshotScope"]["paths"] or not (writer or review),
         "input.snapshotScope.paths", f"{phase} needs the files that its checks and change depend on"),
        (bool(assignment["allowedPaths"]) == writer, "allowedPaths",
         "must list files for implementation and repair and be empty otherwise"),
        (all(map(safe_path, paths)), "", "paths must be normalized and relative"),
        (os.path.isabs(assignment["workspace"]), "workspace", "must be an absolute path"),
        (directory is None or os.path.isabs(directory), "evidenceDirectory", "must be an absolute path or null"),
        (review or not assignment["evidence"], "evidence", "is only supplied to a review"),
        ({link["acceptanceId"] for link in assignment["evidence"]} <= set(acceptance),
         "evidence", "cites an unknown acceptance ID"),
        (not prior or phase in ("repair", "review"), "priorFindings", f"must be empty for {phase}"),
        (phase != "repair" or open_findings(assignment), "priorFindings", "repair needs an open finding"),
        (not duplicates(row["finding"]["id"] for row in prior), "priorFindings", "finding IDs must be unique"),
        (all(row["disposition"] is None or row["disposition"]["findingId"] == row["finding"]["id"] for row in prior),
         "priorFindings", "a disposition must name its own finding"),
        (all(re.fullmatch(r"[0-9a-f]{64}", row["resultSha256"]) for row in assignment["approvals"]),
         "approvals", "resultSha256 must be a lowercase SHA-256 digest"),
    )
    for accepted, field, message in rules:
        if not accepted:
            yield "invalid_assignment", f"assignment.{field}".rstrip("."), message

    required = required_approval(assignment)
    if required and required not in {row["phase"] for row in assignment["approvals"]}:
        yield ("missing_approval", "assignment.approvals",
               f"{assignment['mode']} {phase} needs an approved {required} result")


def identity_problems(assignment, result, observed):
    for field in ("identity", "phase"):
        if result[field] != assignment[field]:
            yield "identity_mismatch", f"result.{field}", "does not match the assignment"
    target = {name: value for name, value in assignment["input"].items() if name != "snapshotScope"}
    if result["input"] != target:
        yield "input_mismatch", "result.input", "does not match the assignment"
    # Writers change the fingerprint. Everyone else must leave the whole input as it was.
    fields = ("checkout", "revision")
    if assignment["phase"] not in WRITER_PHASES:
        fields += ("changeId", "changeState")
        if observed["changedPaths"]:
            yield "input_changed", "observation.changedPaths", "a read-only phase must leave the checkout unchanged"
            return
    if any(observed["input"][name] != target[name] for name in fields):
        yield "input_changed", "observation.snapshots", "the checkout no longer matches the assigned input"


def required_approval(assignment):
    mode, phase = assignment["mode"], assignment["phase"]
    if mode == "balanced":
        return "plan" if phase in WRITER_PHASES else None
    if mode == "supervised":
        repaired = any(row["disposition"] for row in assignment["priorFindings"])
        return {"design": "investigation", "plan": "design", "implementation": "plan", "repair": "review",
                "review": "repair" if repaired else "implementation"}.get(phase)
    return None


def payload_problems(assignment, result, observed):
    yield from status_problems(assignment, result)
    yield from id_problems(assignment, result)
    for at, path in result_paths(result):
        if not safe_path(path):
            yield "unsafe_path", at, f"{path!r} is not a normalized relative path"
    if result["change"] and result["phase"] in WRITER_PHASES:
        if set(result["change"]["changedPaths"]) != observed["changedPaths"]:
            yield ("changed_paths_mismatch", "result.change.changedPaths",
                   f"the runner observed {', '.join(sorted(observed['changedPaths'])) or 'no changes'}")
        if extra := observed["changedPaths"] - set(assignment["allowedPaths"]):
            yield "path_out_of_scope", "observation.changedPaths", f"not allowed: {', '.join(sorted(extra))}"


def status_problems(assignment, result):
    def problem(at, message):
        return "status_inconsistent", f"result.{at}", message

    phase, status = result["phase"], result["status"]
    slot = "definition" if phase in DEFINITION_PHASES else "change" if phase in WRITER_PHASES else "review"
    for name in ("definition", "change", "review"):
        if name != slot and result[name] is not None:
            yield problem(name, f"must be null for {phase}")
    # A writer always reports its edits, even when it could not finish.
    if result[slot] is None and (status == "completed" or slot == "change"):
        yield problem(slot, f"is required for {status} {phase}")
    if status == "completed" and result["blockers"]:
        yield problem("blockers", "must be empty when completed")
    if status in ("blocked", "failed") and not result["blockers"]:
        yield problem("blockers", f"must give the cause when {status}")
    if status == "needs_decision" and not result["decisions"]:
        yield problem("decisions", "must state the choice that is needed")
    if status == "completed" and slot == "change" and result["change"]:
        if any(item["disposition"] == "blocked" for item in result["change"]["dispositions"]):
            yield problem("change.dispositions", "a blocked finding cannot accompany completed")
    if status == "completed" and phase == "plan" and result["definition"]:
        items = result["definition"]["acceptance"]
        if not items or any(item["expected"] is None or not item["resultIds"] for item in items):
            yield problem("definition.acceptance", "a completed plan needs items that all have expected and resultIds")


def id_problems(assignment, result):
    definition, change, review = (result[name] or {} for name in ("definition", "change", "review"))
    assigned = {item["id"]: item["criterion"] for item in assignment["acceptance"]}
    lists = {
        "decisions": [item["id"] for item in result["decisions"]],
        "definition.acceptance": [item["id"] for item in definition.get("acceptance", ())],
        "change.dispositions": [item["findingId"] for item in change.get("dispositions", ())],
        "review.findings": [item["id"] for item in review.get("findings", ())],
        "review.questions": [item["id"] for item in review.get("questions", ())],
    }
    for at, ids in lists.items():
        if repeated := duplicates(ids):
            yield "duplicate_id", f"result.{at}", f"repeated IDs: {', '.join(repeated)}"
    if definition:
        returned = {item["id"]: item["criterion"] for item in definition["acceptance"]}
        for name, criterion in assigned.items():
            if returned.get(name) != criterion:
                yield "acceptance_mismatch", "result.definition.acceptance", f"{name} must keep its assigned criterion"
    cited = {"change.evidence": change.get("evidence", ()), "review.verificationGaps": review.get("verificationGaps", ())}
    for at, rows in cited.items():
        for row in rows:
            if row["acceptanceId"] is not None and row["acceptanceId"] not in assigned:
                yield "acceptance_mismatch", f"result.{at}", f"{row['acceptanceId']!r} was not assigned"


def result_paths(result):
    """Yield (location, path) for every path the phase returned."""
    definition, change, review = (result[name] or {} for name in ("definition", "change", "review"))
    groups = {
        "definition.paths": definition.get("paths", ()),
        "change.changedPaths": change.get("changedPaths", ()),
        "change.evidence": [link["run"] for link in change.get("evidence", ())],
        "change.dispositions": [anchor["path"] for item in change.get("dispositions", ()) for anchor in item["anchors"]],
        "review.findings": [anchor["path"] for item in review.get("findings", ()) for anchor in item["anchors"]],
    }
    for at, paths in groups.items():
        for path in paths:
            yield f"result.{at}", path


def acceptance_evidence(assignment, result, observed, directory):
    """Return the state of each acceptance ID and the problems with its evidence."""
    states = {item["id"]: "unmet" for item in assignment["acceptance"]}
    if result["phase"] in DEFINITION_PHASES:
        return states, []
    source, links = (("result.change.evidence", result["change"]["evidence"]) if result["change"] else
                     ("assignment.evidence", assignment["evidence"]))
    problems = []
    for item in assignment["acceptance"]:
        cited = [(index, link) for index, link in enumerate(links) if link["acceptanceId"] == item["id"]]
        uncited = sorted(set(item["resultIds"]) - {link["resultId"] for _, link in cited})
        found = []
        if uncited or not cited:
            found.append(("evidence_missing", source,
                          f"{item['id']} has no evidence for {', '.join(uncited) or 'any result'}"))
        # Without an assigned result ID, only a human can say that the cited result proves the criterion.
        support = set() if item["resultIds"] else {"pending_confirmation"}
        for index, link in cited:
            try:
                support.add(qualify(link, directory, assignment["input"], observed))
            except Unqualified as error:
                found.append((error.code, f"{source}[{index}]", str(error)))
        if not found:
            states[item["id"]] = "pending_confirmation" if "pending_confirmation" in support else "met"
        problems += found
    return states, problems


def qualify(link, directory, target, observed):
    """Return the acceptance state one citation supports, or raise its first failing rule."""
    def need(condition, code, message):
        if not condition:
            raise Unqualified(code, message)

    run_file = directory and resolve_file(directory.resolve(), link["run"])
    need(run_file, "evidence_missing", f"no readable run {link['run']!r} inside the evidence directory")
    try:
        run = parse(run_file.read_bytes())
        errors = list(schema_errors(run, RUN, "run"))
    except (OSError, ValueError) as error:
        errors = [("run", str(error))]
    for at, message in errors:
        raise Unqualified("evidence_missing", f"not a version 1 run record: {at}: {message}")
    matches = [item for item in run["results"] if item["id"] == link["resultId"]]
    need(len(matches) == 1, "evidence_missing", f"the run has {len(matches)} results for {link['resultId']!r}")
    result, = matches

    invocations = [run["invocations"].get(name) for name in result["invocationIds"]]
    need(not any(list(schema_errors(item, INVOCATION, "invocation")) for item in invocations),
         "evidence_missing", "a cited invocation is absent or malformed")
    need(all(item["matchedCount"] != 0 for item in invocations), "evidence_zero_match",
         "a cited invocation matched no tests")
    passed = result["outcome"] == "passed"
    # An agent's own observation is manual, whatever outcome it claims.
    need(invocations or not passed, "evidence_missing", "a passed result needs an invocation")
    need(not passed or all(item["exitCode"] is not None for item in invocations), "evidence_not_passed",
         "a cited invocation has no exit status")

    need(passed or result["outcome"] == "manual", "evidence_not_passed", f"the outcome is {result['outcome']!r}")
    need((result["observed"] or "").strip(), "evidence_not_passed", "nothing was observed")
    artifacts = [(item["provenance"], resolve_file(run_file.parent, item["path"])) for item in result["artifacts"]]
    need(all(path for _, path in artifacts), "evidence_missing", "an artifact is absent or outside the run directory")
    accepted = ("runnerReport", "toolOutput", *(() if passed else ("agentObservation",)))
    need(any(source in accepted and has_content(path) for source, path in artifacts), "evidence_missing",
         f"a {result['outcome']} result needs a nonempty {' or '.join(accepted)} artifact")

    scope = run["snapshotScope"]
    required = scope_key(target) | observed["changedPaths"]
    need(scope["scheme"] == "git-inputs-v1" and required <= scope_key(run), "evidence_stale",
         "the run scope does not cover the assigned inputs and every changed path")
    final = observed["snapshots"].get(scope_key(run))
    need(final, "evidence_stale", "the runner took no final snapshot of the run scope")
    snapshots = (run, run["endSnapshot"], final)
    need(all(item[name] for item in snapshots for name in ("checkout", "revision", "changeId"))
         and all(item["changeState"] != "unknown" for item in snapshots), "evidence_stale", "an input identity is unknown")
    need(all(item["changeId"] == final["changeId"] and item["checkout"] == target["checkout"]
             and item["revision"] == target["revision"] for item in snapshots), "evidence_stale",
         "the run did not test the final checkout")
    return "met" if passed else "pending_confirmation"


def resolve_file(root, relative):
    """Return a regular file inside root after following symlinks, or None."""
    path = PurePosixPath(relative)
    if path.is_absolute() or ".." in path.parts:
        return None
    try:
        resolved = (root / path).resolve(strict=True)
        return resolved if resolved.is_relative_to(root) and resolved.is_file() else None
    except (OSError, RuntimeError, ValueError):  # Unreadable, a symlink loop or a null byte.
        return None


def has_content(path):
    try:
        return bool(path.read_bytes().strip())
    except OSError:
        return False


def ledger_problems(assignment, result, _observed):
    """Check dispositions and review findings against the prior findings."""
    if result["change"]:
        dispositions = result["change"]["dispositions"]
        for name in sorted({item["findingId"] for item in dispositions} ^ open_findings(assignment)):
            yield ("finding_unaccounted", "result.change.dispositions",
                   f"{name} needs exactly one disposition if open and none otherwise")
        for item in dispositions:
            if item["disposition"] == "disputed" and not item["anchors"]:
                yield "dispute_without_evidence", "result.change.dispositions", f"{item['findingId']} cites no source"
    if result["review"]:
        yield from review_problems(assignment, result)


def review_problems(assignment, result):
    review = result["review"]
    findings = {item["id"]: item for item in review["findings"]}
    prior = {row["finding"]["id"] for row in assignment["priorFindings"]}
    for name in sorted(prior - set(findings)):
        yield "finding_unaccounted", "result.review.findings", f"{name} is missing"
    for name in sorted(set(findings) - prior):
        if findings[name]["status"] != "open":
            yield "finding_unaccounted", "result.review.findings", f"{name} is new, so it must be open"

    verdict, completed = review["verdict"], result["status"] == "completed"
    severities = {item["severity"] for item in findings.values() if item["status"] == "open"}
    if completed != (verdict is not None):
        yield "verdict_inconsistent", "result.review.verdict", "is required when completed and null otherwise"
    elif (verdict == "approve" and severities or verdict == "request_changes" and not severities
          or verdict == "approve_with_comments" and severities & {"critical", "high"}):
        yield ("verdict_inconsistent", "result.review.verdict",
               f"{verdict} does not fit open findings of severity {', '.join(sorted(severities)) or 'none'}")
    if completed and review["requiredRole"] == "high-risk-reviewer" and assignment["role"] != "high-risk-reviewer":
        yield "reviewer_role_insufficient", "result.review.requiredRole", "return blocked so a high-risk review can run"


def check(assignment_path, result_path=None, observation_path=None, evidence=None):
    """Return the validation report. Without a result this is a preflight of the assignment."""
    observation = load_observation(observation_path) if result_path else None
    try:
        assignment = parse(assignment_path.read_bytes())
        problems = [("invalid_assignment", *error)
                    for error in schema_errors(assignment, load_schema("assignment"), "assignment")]
    except (OSError, ValueError) as error:
        problems = [("invalid_assignment", "assignment", str(error))]
    if problems:
        return report(problems)
    acceptance = {item["id"]: "unmet" for item in assignment["acceptance"]}
    problems = list(assignment_problems(assignment))
    if problems or not result_path:
        return report(problems, acceptance)
    observed = observed_state(assignment, observation)
    result, problems = load_result(result_path)
    for layer in (identity_problems, payload_problems):
        problems = problems or list(layer(assignment, result, observed))
    warnings = []
    if not problems:
        acceptance, found = acceptance_evidence(assignment, result, observed, evidence)
        # Only a finished change owes evidence. Elsewhere the gap explains an unmet item.
        if result["change"] and result["status"] == "completed":
            problems = found
        else:
            warnings = found
    problems = problems or list(ledger_problems(assignment, result, observed))
    return report(problems, acceptance, warnings)


def load_observation(path):
    try:
        observation = parse(path.read_bytes())
    except (OSError, ValueError) as error:
        raise UsageError(f"cannot read the observation: {error}") from None
    for at, message in schema_errors(observation, load_schema("observation"), "observation"):
        raise UsageError(f"{at}: {message}")
    if not all(map(safe_path, (*observation["changedPaths"], *(
            path for item in observation["snapshots"] for path in item["snapshotScope"]["paths"])))):
        raise UsageError("observation paths must be normalized and relative")
    return observation


def observed_state(assignment, observation):
    """Index the runner's snapshots by scope and pick out the one for the assigned input."""
    snapshots = {scope_key(item): item for item in observation["snapshots"]}
    if len(snapshots) != len(observation["snapshots"]):
        raise UsageError("the observation repeats a snapshot scope")
    if scope_key(assignment["input"]) not in snapshots:
        raise UsageError("the observation needs a snapshot of the assigned input scope")
    final, changed = snapshots[scope_key(assignment["input"])], set(observation["changedPaths"])
    # A read-only phase reports either change as input_changed.
    if (assignment["phase"] in WRITER_PHASES and None not in (assignment["input"]["changeId"], final["changeId"])
            and bool(changed & scope_key(assignment["input"])) != (final["changeId"] != assignment["input"]["changeId"])):
        raise UsageError("changedPaths and the final fingerprint disagree on whether the input scope changed")
    return {"changedPaths": changed, "snapshots": snapshots, "input": final}


def load_result(path):
    """Return the parsed result and any problems in its input layer."""
    try:
        data = path.read_bytes()
    except OSError:
        data = b""
    if not data:
        return None, [("missing_result", "result", "the phase returned no result")]
    try:
        result = parse(data)
    except ValueError as error:
        return None, [("malformed_json", "result", str(error))]
    version = result.get("version") if isinstance(result, dict) else None
    if is_integer(version) and version != 1:
        return None, [("unsupported_version", "result.version", f"version {version} is not supported")]
    return result, [("schema_violation", *error)
                    for error in schema_errors(result, load_schema("result"), "result")]


def report(problems, acceptance=None, warnings=()):
    def rows(items):
        return [{"code": code, "at": at, "message": message} for code, at, message in items]
    return {"valid": not problems, "reasons": rows(problems), "warnings": rows(warnings),
            "acceptance": acceptance or {}}


# Golden fixtures and command line

def fixture_failures(manifest_path):
    """Yield (case ID, message) wherever the validator disagrees with the manifest."""
    manifest = parse(manifest_path.read_bytes())
    directory = manifest_path.parent
    for schema in manifest["schemas"]:
        if sha256((directory / schema["path"]).read_bytes()).hexdigest() != schema["sha256"]:
            yield schema["path"], "a published schema changed"
    for case in manifest["cases"]:
        paths = {name: directory / case[name] if case[name] else None
                 for name in ("assignment", "result", "observation", "evidence")}
        actual = check(paths["assignment"], paths["result"], paths["observation"], paths["evidence"])
        expected = [case["reason"]] if case["reason"] else []
        # One fault can repeat its code, for example at every citation of a stale run.
        reasons = sorted({reason["code"] for reason in actual["reasons"]})
        if actual["valid"] != case["valid"] or reasons != expected:
            yield case["id"], f"expected {expected or 'valid'}, got {actual['reasons'] or 'valid'}"
        if actual["acceptance"] != case["acceptance"]:
            yield case["id"], f"expected acceptance {case['acceptance']}, got {actual['acceptance']}"
        if schema_answer(paths["result"]) != case["schemaValid"]:
            yield case["id"], f"schemaValid is not {case['schemaValid']}"


def schema_answer(path):
    try:
        value = parse(path.read_bytes()) if path else None
    except ValueError:
        return None
    return not list(schema_errors(value, load_schema("result"), "result")) if path else None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    single = commands.add_parser("check", help="check one assignment and, after the phase exits, its result")
    single.add_argument("--assignment", required=True, type=Path)
    single.add_argument("--result", type=Path, help="exact bytes the phase returned")
    single.add_argument("--observation", type=Path, help="runner facts recorded after exit, required with --result")
    single.add_argument("--evidence", type=Path, help="directory that evidence run paths are relative to")
    commands.add_parser("fixtures", help="check the golden fixtures")
    args = parser.parse_args()
    if args.command == "check" and bool(args.result) != bool(args.observation):
        parser.error("--result and --observation go together")
    try:
        if args.command == "check":
            outcome = check(args.assignment, args.result, args.observation, args.evidence)
            print(json.dumps(outcome, indent=2))
            return 0 if outcome["valid"] else 1
        failures = list(fixture_failures(MANIFEST))
        for case, message in failures:
            print(f"FAIL {case}: {message}")
        print(f"{len(parse(MANIFEST.read_bytes())['cases'])} cases, {len(failures)} failures")
        return 1 if failures else 0
    except Exception as error:  # Exit 1 means invalid, so an internal fault must not look like one.
        print(f"error: {type(error).__name__}: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
