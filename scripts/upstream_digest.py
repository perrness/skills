"""Collect an upstream skills report and publish its digest from GitHub Actions."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unicodedata
from urllib.parse import quote
from urllib.request import HTTPRedirectHandler, Request, build_opener

from check_upstream import MANIFEST, OID, ROOT, check_upstream, compare_url, load_manifest, valid_path


SOURCES = {
    "matt": ("https://github.com/mattpocock/skills", "refs/heads/main"),
    "pstack": ("https://github.com/cursor/plugins", "refs/heads/main"),
}
MARKER = "<!-- skills-upstream-digest-v1 -->"
BOT = "github-actions[bot]"
GITHUB_REPOSITORY = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
MAX_SECTION = 14_000


def fetch_git(repo, home, *args):
    # Give git and libcurl an empty home and omit the caller's environment and credentials.
    env = {
        "HOME": str(home), "XDG_CONFIG_HOME": str(home), "PATH": os.defpath,
        "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_TERMINAL_PROMPT": "0", "GIT_ALLOW_PROTOCOL": "https",
    }
    command = ["git", f"--git-dir={repo}", "-c", "credential.helper=", "-c",
               "http.followRedirects=false", "-c", f"core.hooksPath={os.devnull}", *args]
    try:
        return subprocess.run(command, env=env, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, timeout=120).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def fetch_source(source, baselines, workspace):
    source_id = source["id"]
    repository, ref = source["repository"], source["ref"]
    if SOURCES.get(source_id) != (repository, ref):
        return None, "repository or ref is outside the digest allowlist"
    repo = workspace / f"{source_id}.git"
    home = workspace / f"{source_id}-home"
    home.mkdir()
    if not fetch_git(repo, home, "init", "--bare", "--template="):
        return None, "could not initialize temporary bare repository"
    fetch = ("fetch", "--depth=1", "--no-tags", "--no-recurse-submodules",
             "--no-auto-maintenance", "--no-write-fetch-head", repository)
    if not fetch_git(repo, home, *fetch, f"{ref}:{ref}"):
        return None, "could not fetch the configured public ref"
    for sha in sorted(baselines):
        if not fetch_git(repo, home, "cat-file", "-e", f"{sha}^{{commit}}"):
            # The checker reports a missing pin at the affected source or mapping.
            fetch_git(repo, home, *fetch, sha)
    return repo, None


def collect(manifest, local_root=ROOT):
    repositories, failures = {}, {}
    with tempfile.TemporaryDirectory(prefix="skills-upstream-") as temporary:
        for source in manifest["sources"]:
            source_id = source["id"]
            baselines = {source["discoverySha"]} | {
                row["reviewedSha"] for row in manifest["mappings"]
                if row["source"] == source_id and row["reviewedSha"]
            }
            repo, error = fetch_source(source, baselines, Path(temporary))
            if error:
                failures[source_id] = error
            else:
                repositories[source_id] = repo
        report = check_upstream(manifest, repositories, local_root)
    for source in report["sources"]:
        if failure := failures.get(source["id"]):
            source["errors"][:] = [failure]
    for error in report["errors"]:
        if error["scope"] == "source" and error["id"] in failures:
            error["message"] = failures[error["id"]]
    return report


def code(value):
    # Keep file names readable while neutralizing Markdown, mentions and invisible controls.
    escaped = []
    for char in str(value)[:200]:
        if char in "`@<>&" or unicodedata.category(char).startswith("C"):
            escaped.append(f"\\u{ord(char):04x}")
        else:
            escaped.append(char)
    suffix = "…" if len(str(value)) > 200 else ""
    return f"`{''.join(escaped)}{suffix}`"


def revision_links(source, old, new):
    allowed = SOURCES.get(source["id"])
    old = old if old and OID.fullmatch(old) else None
    new = new if new and OID.fullmatch(new) else None
    pins = f"{code(old or 'unreviewed')} → {code(new or 'unresolved')}"
    if allowed and new:
        repo, _ = allowed
        url = compare_url(repo, old, new) if old else f"{repo}/commit/{new}"
        pins += f" · [Source diff]({url})"
    return pins


def candidate_label(source, path):
    label = code(path)
    allowed = SOURCES.get(source["id"])
    sha = source["newSha"]
    if allowed and sha and OID.fullmatch(sha) and len(path) <= 512 and valid_path(path):
        return f"{label} · [Source folder]({allowed[0]}/tree/{sha}/{quote(path)})"
    return label


def render_digest(report):
    tracked, discovery, failures = [], [], []
    review = []
    sources = {source["id"]: source for source in report["sources"]}
    for row in report["mappings"]:
        directories = [directory for directory in row["directories"]
                       if directory["status"] != "unchanged"]
        upstream = row["status"] not in {"unchanged", "personal", "error", "skipped"}
        local = row["localStatus"] in {"edited", "missing"}
        if not (upstream or local):
            continue
        name = code(row["localDestination"] or row["id"])
        heading = f"- {name} ({code(row['mode'])})"
        if upstream:
            source = sources[row["source"]]
            heading += f" · {code(row['status'])} · {revision_links(source, row['oldSha'], row['newSha'])}"
        if local:
            heading += f" · local {code(row['localStatus'])}"
        tracked.append(heading)
        for directory in directories:
            move = f" → {code(directory['movedTo'])}" if "movedTo" in directory else ""
            tracked.append(f"  - {code(directory['status'])} {code(directory['path'])}{move}")
            tracked.extend(f"    - {code(change['status'])} {code(change['path'])}"
                           for change in directory["files"])
        tracked.extend(f"  - local {code(change['status'])} {code(change['path'])}"
                       for change in row["localChanges"])
        review.append({key: row[key] for key in ("id", "source", "oldSha", "localDestination",
                                                "mode", "status", "localStatus", "localChanges")} | {
            "directories": directories,
        })
    for source in report["sources"]:
        new = source["newSkills"]
        moved, deleted = source["movedSkills"], source["deletedSkills"]
        if new or moved or deleted:
            discovery.append(f"- {code(source['id'])} · "
                             f"{revision_links(source, source['oldSha'], source['newSha'])}")
            discovery.extend(f"  - New {candidate_label(source, item['path'])}" for item in new)
            discovery.extend(f"  - Moved {code(item['path'])} → {code(item['movedTo'])}" for item in moved)
            discovery.extend(f"  - Removed {code(path)}" for path in deleted)
            candidates = [(item["path"], item.get("treeOid")) for item in new]
            review.append([source["id"], source["oldSha"], candidates, moved, deleted])
    for error in report["errors"]:
        scope, name = error["scope"], error["id"]
        failures.append(f"- {code(scope)} {code(name)} · {code(error['message'])}")
    if not (review or failures):
        return None
    fingerprint = hashlib.sha256(json.dumps([review, report["errors"]], sort_keys=True).encode()).hexdigest()
    sections = (("Tracked skills", tracked), ("Upstream discoveries", discovery), ("Failures", failures))
    lines = [MARKER, f"<!-- review: {fingerprint} -->", "See the workflow run’s `upstream-report` artifact for the full JSON report."]
    for heading, rows in sections:
        lines.extend(("", f"## {heading}", ""))
        remaining = MAX_SECTION
        for line in rows:
            remaining -= len(line.encode()) + 1
            if remaining < 0:
                lines.append("- More entries in the JSON report.")
                break
            lines.append(line)
        if not rows:
            lines.append("None.")
    return "\n".join(lines) + "\n"


def render_summary(report):
    lines = ["# Upstream skills check", "", f"Skills checkout {code(report['localSha'] or 'unresolved')}.", ""]
    for source in report["sources"]:
        status = "failed" if source["errors"] or any(
            row["source"] == source["id"] and row["status"] == "error" for row in report["mappings"]
        ) else "checked"
        lines.append(f"- {code(source['id'])} · {status} · "
                     f"{revision_links(source, source['oldSha'], source['newSha'])}")
    digest = render_digest(report)
    return "\n".join(lines) + "\n\n" + (digest or "No changes requiring review.\n")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def issue_request(repository, token):
    if not GITHUB_REPOSITORY.fullmatch(repository):
        raise ValueError("invalid GitHub repository")
    base = f"https://api.github.com/repos/{repository}/issues"
    opener = build_opener(NoRedirect())

    def request(method, route, payload=None):
        headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                   "X-GitHub-Api-Version": "2022-11-28", "Content-Type": "application/json"}
        body = json.dumps(payload).encode() if payload is not None else None
        with opener.open(Request(base + route, data=body, headers=headers, method=method), timeout=30) as response:
            return json.load(response)

    return request


def publish_digest(body, request):
    if body is None:
        return
    matches = []
    page = 1
    while True:
        issues = request("GET", f"?state=all&per_page=100&page={page}")
        matches.extend(issue for issue in issues if "pull_request" not in issue
                       and (issue.get("user") or {}).get("login") == BOT
                       and (issue.get("body") or "").splitlines()[:1] == [MARKER])
        if len(issues) < 100:
            break
        page += 1
    if len(matches) > 1:
        raise ValueError("multiple digest issues matched the workflow marker")
    if not matches:
        request("POST", "", {"title": "Upstream skills digest", "body": body})
        return
    issue, = matches
    # The second line fingerprints review-relevant data. New unrelated commits may change links.
    if issue["body"].splitlines()[:2] != body.splitlines()[:2]:
        number = int(issue["number"])
        request("PATCH", f"/{number}", {"body": body, "state": "open"})


def write_report(output, report):
    output.mkdir(mode=0o700, exist_ok=True)
    directory = os.open(output, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        if os.listdir(directory):
            raise FileExistsError("the digest output directory must be empty")
        files = {
            "report.json": json.dumps(report, indent=2) + "\n",
            "summary.md": render_summary(report),
        }
        for name, contents in files.items():
            flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
            descriptor = os.open(name, flags, 0o600, dir_fd=directory)
            with os.fdopen(descriptor, "w", encoding="utf-8") as file:
                file.write(contents)
    finally:
        os.close(directory)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check")
    check.add_argument("--output", type=Path, required=True)
    publish = commands.add_parser("publish")
    publish.add_argument("report", type=Path)
    args = parser.parse_args()
    if args.command == "check":
        report = collect(load_manifest(MANIFEST))
        try:
            write_report(args.output, report)
        except OSError as error:
            parser.error(str(error))
    else:
        report = json.loads(args.report.read_text(encoding="utf-8"))
        if body := render_digest(report):
            publish_digest(body, issue_request(os.environ["GITHUB_REPOSITORY"], os.environ["GH_TOKEN"]))
    return int(bool(report["errors"]))


if __name__ == "__main__":
    raise SystemExit(main())
