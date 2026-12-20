"""Compare pinned upstream skill trees without checking out or running their files."""

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
from urllib.parse import quote


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "upstream" / "manifest.json"
OID = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})")
SOURCE_ID = re.compile(r"[a-z0-9][a-z0-9-]*")
REPOSITORY = re.compile(r"https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")


class GitError(ValueError):
    pass


def git(repo, *args, bare=True):
    command = ["git", "--no-replace-objects", "--literal-pathspecs"]
    command += [f"--git-dir={Path(repo).resolve()}"] if bare else ["-C", str(repo)]
    # Git can consult ambient repository settings and auto-fetch missing objects.
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(
        GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0", GIT_ALLOW_PROTOCOL="",
        GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
    )
    result = subprocess.run(command + list(args), env=env, capture_output=True)
    if result.returncode:
        raise GitError(f"git {args[0]} failed")
    return result.stdout


def resolve_revision(repo, revision, *, bare=True):
    try:
        resolved = git(
            repo, "rev-parse", "--verify", "--end-of-options",
            f"{revision}^{{commit}}", bare=bare,
        ).decode().strip()
        if OID.fullmatch(revision) and revision != resolved:
            raise GitError("full commit ID resolved to a different object")
        return resolved
    except GitError as error:
        raise GitError(f"unresolved revision {revision!r}") from error


def git_tree(repo, sha, root, *, bare=True):
    output = git(repo, "ls-tree", "-rz", "--full-tree", sha, "--", root, bare=bare)
    files = {}
    for entry in output.split(b"\0")[:-1]:
        metadata, path = entry.split(b"\t", 1)
        mode, _, oid = metadata.decode().split()
        try:
            decoded = path.decode("utf-8")
        except UnicodeDecodeError as error:
            raise GitError(f"non-UTF-8 Git path in {root!r}") from error
        files[decoded] = (mode, oid)
    return files


def valid_path(value):
    if not isinstance(value, str) or not value:
        return False
    path = PurePosixPath(value)
    return (
        not path.is_absolute() and path.as_posix() == value
        and all(part not in {".", "..", ".git"} for part in path.parts)
        and value != "." and not any(ord(char) < 32 for char in value)
    )


def load_manifest(path=MANIFEST):
    manifest = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(manifest, dict) or manifest.get("version") != 1:
        raise ValueError("expected manifest version 1")
    sources = {}
    for source in manifest["sources"]:
        source_id = source["id"]
        if not (
            SOURCE_ID.fullmatch(source_id) and source_id not in sources
            and REPOSITORY.fullmatch(source["repository"])
            and source["ref"].startswith(("refs/heads/", "refs/tags/"))
            and valid_path(source["root"])
            and OID.fullmatch(source["discoverySha"])
        ):
            raise ValueError(f"invalid source {source_id!r}")
        sources[source_id] = source
    ids = set()
    for mapping in manifest["mappings"]:
        mapping_id, mode = mapping["id"], mapping["mode"]
        source = sources.get(mapping["source"])
        dirs = mapping["upstreamDirs"]
        destination, reviewed = mapping["localDestination"], mapping["reviewedSha"]
        if not SOURCE_ID.fullmatch(mapping_id) or mapping_id in ids:
            raise ValueError(f"invalid mapping ID {mapping_id!r}")
        ids.add(mapping_id)
        skipped = mapping.get("skippedSha")
        if mode == "personal" and mapping["source"] is None and not dirs and reviewed is None and skipped is None:
            if valid_path(destination):
                continue
        if (
            mode in {"unchanged", "adapted", "watch-only"} and source
            and isinstance(dirs, list) and dirs
            and all(valid_path(path) and path.startswith(source["root"] + "/") for path in dirs)
            and len(dirs) == len(set(dirs))
            and (destination is None if mode == "watch-only" else valid_path(destination))
            and (reviewed is None or OID.fullmatch(reviewed))
            and (skipped is None or OID.fullmatch(skipped))
        ):
            continue
        raise ValueError(f"invalid mapping {mapping_id!r}")
    return manifest


def skill_paths(files):
    return {path.removesuffix("/SKILL.md") for path in files if path.endswith("/SKILL.md")}


def relative_tree(files, folder):
    prefix = folder + "/"
    return {path[len(prefix):]: info for path, info in files.items() if path.startswith(prefix)}


def file_changes(old, new):
    changes = []
    for path in sorted(old.keys() | new.keys()):
        before, after = old.get(path), new.get(path)
        if before != after:
            old_mode, old_oid = before or (None, None)
            new_mode, new_oid = after or (None, None)
            changes.append({
                "path": path,
                "status": "added" if before is None else "deleted" if after is None else "modified",
                "oldMode": old_mode, "newMode": new_mode, "oldOid": old_oid, "newOid": new_oid,
            })
    return changes


def local_tree(root, folder, algorithm):
    directory = root
    for part in PurePosixPath(folder).parts:
        directory /= part
        if directory.is_symlink():
            raise ValueError("local destination traverses a symlink")
        if not directory.is_dir():
            if directory.exists():
                raise ValueError("local destination is not a directory")
            return {}

    files = {}

    def record(path, mode, content):
        header = f"blob {len(content)}\0".encode()
        oid = hashlib.new(algorithm, header + content).hexdigest()
        relative = path.relative_to(directory).as_posix()
        relative.encode("utf-8")
        files[relative] = (mode, oid)

    def fail(error):
        raise error

    for parent, dirs, names in os.walk(directory, followlinks=False, onerror=fail):
        if ".git" in dirs:
            raise ValueError("local destination contains a nested Git repository")
        for name in dirs[:]:
            path = Path(parent) / name
            if path.is_symlink():
                dirs.remove(name)
                record(path, "120000", os.fsencode(os.readlink(path)))
        for name in names:
            path = Path(parent) / name
            info = path.lstat()
            if name == ".git":
                raise ValueError("local destination contains a Git reference")
            if stat.S_ISLNK(info.st_mode):
                record(path, "120000", os.fsencode(os.readlink(path)))
            elif stat.S_ISREG(info.st_mode):
                mode = "100755" if info.st_mode & stat.S_IXUSR else "100644"
                record(path, mode, path.read_bytes())
            else:
                raise ValueError("local destination contains a special file")
    return files


def compare_url(repository, old, new):
    return f"{repository}/compare/{old}...{new}" if old and new else None


class SourceSnapshot:
    def __init__(self, source, repo):
        self.source = source
        self.repo = repo
        self.cache = {}
        self.sha = None
        self.current = {}
        self.errors = []
        self.commit_time = None
        try:
            if repo is None:
                raise GitError("local bare Git repository was not supplied")
            if git(repo, "rev-parse", "--is-bare-repository").strip() != b"true":
                raise GitError("expected a local bare Git repository")
            self.sha = resolve_revision(repo, source["ref"])
            self.current = self.tree(self.sha, pinned=True)
            self.commit_time = git(
                repo, "show", "-s", "--no-show-signature", "--no-notes", "--format=%cI", self.sha,
            ).decode().strip()
        except (GitError, OSError) as error:
            self.errors.append(str(error))

    def tree(self, revision, *, pinned=False):
        if revision not in self.cache:
            sha = revision if pinned else resolve_revision(self.repo, revision)
            self.cache[revision] = git_tree(self.repo, sha, self.source["root"])
        return self.cache[revision]

    def directory(self, path, old):
        previous = relative_tree(old, path)
        current = relative_tree(self.current, path)
        row = {"path": path, "files": file_changes(previous, current)}
        if "SKILL.md" in current:
            row["status"] = "changed" if row["files"] else "unchanged"
        elif "SKILL.md" not in previous:
            row["status"] = "missing"
        else:
            old_paths, new_paths = skill_paths(old), skill_paths(self.current)
            removed = [candidate for candidate in old_paths - new_paths
                       if relative_tree(old, candidate) == previous]
            added = [candidate for candidate in new_paths - old_paths
                     if relative_tree(self.current, candidate) == previous]
            row["status"] = "deleted"
            if len(removed) == len(added) == 1:
                row.update(status="moved", movedTo=added[0])
        return row

    def report(self):
        source = self.source
        old_sha = source["discoverySha"]
        errors = self.errors[:]
        new_skills, moved_skills, deleted_skills = [], [], []
        if not errors:
            try:
                old = self.tree(old_sha)
                for path in sorted(skill_paths(old) - skill_paths(self.current)):
                    row = self.directory(path, old)
                    if "movedTo" in row:
                        moved_skills.append({"path": path, "movedTo": row["movedTo"]})
                    else:
                        deleted_skills.append(path)
                destinations = {row["movedTo"] for row in moved_skills}
                for path in sorted(skill_paths(self.current) - skill_paths(old) - destinations):
                    url = f"{source['repository']}/tree/{self.sha}/{quote(path)}"
                    oid = git(self.repo, "rev-parse", "--verify", "--end-of-options",
                              f"{self.sha}:{path}").decode().strip()
                    new_skills.append({"path": path, "url": url, "treeOid": oid})
            except (GitError, OSError) as error:
                errors.append(f"discovery baseline: {error}")
        return {
            **{key: source[key] for key in ("id", "repository", "ref", "root")},
            "oldSha": old_sha, "newSha": self.sha, "commitTime": self.commit_time,
            "diffUrl": compare_url(source["repository"], old_sha, self.sha),
            "newSkills": new_skills, "movedSkills": moved_skills,
            "deletedSkills": deleted_skills, "errors": errors,
        }


def mapping_report(mapping, snapshot, local_root, local_sha, local_error):
    old_sha = mapping["reviewedSha"]
    new_sha = snapshot.sha if snapshot else None
    row = {
        **{key: mapping[key] for key in ("id", "source", "upstreamDirs", "localDestination", "mode")},
        "oldSha": old_sha, "newSha": new_sha, "diffUrl": None, "status": "personal",
        "directories": [], "localStatus": "not-applicable", "localChanges": [], "errors": [],
    }
    if snapshot:
        row["diffUrl"] = compare_url(snapshot.source["repository"], old_sha, new_sha)
        row["errors"].extend(snapshot.errors)
        skipped = not snapshot.errors and new_sha and mapping.get("skippedSha") == new_sha
        if not snapshot.errors and not skipped:
            try:
                old = snapshot.tree(old_sha) if old_sha else {}
                row["directories"] = [snapshot.directory(path, old) for path in mapping["upstreamDirs"]]
            except (GitError, OSError) as error:
                row["errors"].append(f"reviewed revision: {error}")
        statuses = {directory["status"] for directory in row["directories"]}
        row["status"] = "error" if row["errors"] else "unchanged"
        for status in ("missing", "deleted", "moved"):
            if status in statuses:
                row["status"] = status
                break
        else:
            if not row["errors"]:
                row["status"] = (
                    "first-review" if old_sha is None else
                    "changed" if "changed" in statuses else "unchanged"
                )
        if skipped:
            row.update(status="skipped", skippedSha=new_sha, directories=[])
    if folder := mapping["localDestination"]:
        try:
            if local_error:
                raise GitError(local_error)
            previous = relative_tree(git_tree(local_root, local_sha, folder, bare=False), folder)
            current = local_tree(local_root, folder, "sha256" if len(local_sha) == 64 else "sha1")
            row["localChanges"] = file_changes(previous, current)
            row["localStatus"] = (
                "missing" if "SKILL.md" not in current else
                "edited" if row["localChanges"] else "clean"
            )
        except (OSError, ValueError) as error:
            row["localStatus"] = "error"
            row["errors"].append(f"local destination: {error}")
    return row


def check_upstream(manifest, repositories, local_root=ROOT):
    local_root = Path(local_root).resolve()
    try:
        git_root = git(local_root, "rev-parse", "--show-toplevel", bare=False)
        if Path(os.fsdecode(git_root.rstrip(b"\n"))).resolve() != local_root:
            raise GitError("local root must be the root of its Git checkout")
        local_sha, local_error = resolve_revision(local_root, "HEAD", bare=False), None
    except (GitError, OSError) as error:
        local_sha, local_error = None, str(error)
    snapshots = {
        source["id"]: SourceSnapshot(source, repositories.get(source["id"]))
        for source in manifest["sources"]
    }
    sources = [snapshot.report() for snapshot in snapshots.values()]
    mappings = [
        mapping_report(mapping, snapshots.get(mapping["source"]), local_root, local_sha, local_error)
        for mapping in manifest["mappings"]
    ]
    errors = [
        {"scope": scope, "id": row["id"], "message": message}
        for scope, rows in (("source", sources), ("mapping", mappings))
        for row in rows for message in row["errors"]
    ]
    return {
        "version": 1, "localSha": local_sha, "sources": sources, "mappings": mappings, "errors": errors,
    }


def render_summary(report):
    lines = []
    for source in report["sources"]:
        lines.append(f"{source['id']} {source['oldSha']} -> {source['newSha'] or 'unresolved'}")
        if source["diffUrl"]:
            lines.append(f"  {source['diffUrl']}")
        for candidate in source["newSkills"]:
            lines.append(f"  New skill {candidate['path']!r} {candidate['url']}")
        for move in source["movedSkills"]:
            lines.append(f"  Moved skill {move['path']!r} -> {move['movedTo']!r}")
        for path in source["deletedSkills"]:
            lines.append(f"  Deleted skill {path!r}")
        for mapping in report["mappings"]:
            if mapping["source"] != source["id"]:
                continue
            local = mapping["localDestination"] or "watch-only"
            lines.append(f"  {mapping['id']} ({local}) {mapping['status']}, local {mapping['localStatus']}")
            if mapping["status"] not in {"unchanged", "skipped"} and mapping["diffUrl"]:
                lines.append(f"    {mapping['diffUrl']}")
            for directory in mapping["directories"]:
                if directory["status"] == "unchanged":
                    continue
                move = f" -> {directory['movedTo']!r}" if "movedTo" in directory else ""
                lines.append(f"    {directory['status']} {directory['path']!r}{move}")
                for change in directory["files"]:
                    lines.append(f"      {change['status']} {change['path']!r}")
            for change in mapping["localChanges"]:
                lines.append(f"    local {change['status']} {change['path']!r}")
    for mapping in report["mappings"]:
        if mapping["mode"] == "personal":
            lines.append(f"Personal {mapping['id']}, local {mapping['localStatus']}")
    for error in report["errors"]:
        lines.append(f"Error {error['scope']} {error['id']} {error['message']!r}")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=MANIFEST)
    parser.add_argument("--local-root", type=Path, default=ROOT)
    parser.add_argument("--repo", action="append", default=[], metavar="SOURCE=BARE_GIT_DIR")
    parser.add_argument("--json", action="store_true", help="emit the versioned JSON report")
    args = parser.parse_args()
    try:
        manifest = load_manifest(args.manifest)
        source_ids = {source["id"] for source in manifest["sources"]}
        repositories = {}
        for spec in args.repo:
            key, separator, path = spec.partition("=")
            if not separator or not path or key not in source_ids or key in repositories:
                raise ValueError(f"expected one SOURCE=BARE_GIT_DIR per known source, got {spec!r}")
            repositories[key] = Path(path)
    except (ValueError, OSError, KeyError, TypeError, AttributeError) as error:
        parser.error(str(error))
    report = check_upstream(manifest, repositories, args.local_root)
    print(json.dumps(report, indent=2) if args.json else render_summary(report))
    return int(bool(report["errors"]))


if __name__ == "__main__":
    raise SystemExit(main())
