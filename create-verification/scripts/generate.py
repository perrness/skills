"""Preview or create a verification skill from a reviewed version 1 feature map."""

import argparse
from contextlib import ExitStack, contextmanager
import json
import os
from pathlib import Path
import re
import stat
from uuid import uuid4


CHECKOUT = Path(__file__).resolve().parents[2]
SLUG = r"[a-z0-9]+(?:-[a-z0-9]+)*"
SETUP_LISTS = ("drivers", "prerequisites", "build", "data", "start", "readiness", "cleanup")
DIR_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW


def require(condition, message):
    if not condition:
        raise ValueError(message)


def mapping(value, fields, label):
    require(isinstance(value, dict) and set(value) == set(fields),
            f"{label} must contain exactly {', '.join(sorted(fields))}")


def nonblank(value):
    return isinstance(value, str) and bool(value.strip()) and "\0" not in value


def strings(value, label, *, allow_empty=False):
    require(isinstance(value, list) and (allow_empty or value) and all(map(nonblank, value)),
            f"{label} must be a list of nonblank strings")


def slug(value):
    return isinstance(value, str) and len(value) <= 57 and re.fullmatch(SLUG, value)


def relative_path(value):
    path = Path(value)
    return not path.is_absolute() and ".." not in path.parts and "\\" not in value


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"Duplicate JSON field {key!r}")
        result[key] = value
    return result


def validate(data):
    mapping(data, ("version", "project", "setup", "checks", "journeys"), "Feature map")
    require(type(data["version"]) is int and data["version"] == 1, "Expected version 1")
    require(slug(data["project"]), "project must be a lowercase slug up to 57 characters")

    setup = data["setup"]
    mapping(setup, ("surface", *SETUP_LISTS), "setup")
    require(setup["surface"] in ("ui", "api", "cli"), "setup.surface must be ui, api or cli")
    for key in SETUP_LISTS:
        strings(setup[key], f"setup.{key}", allow_empty=key in ("drivers", "prerequisites", "build", "start"))

    checks = data["checks"]
    require(isinstance(checks, dict) and checks, "checks must map names to commands")
    for name, check in checks.items():
        require(slug(name), f"Invalid check name {name!r}")
        mapping(check, ("argv", "cwd"), f"checks.{name}")
        argv = check["argv"]
        require(isinstance(argv, list) and argv and nonblank(argv[0])
                and all(isinstance(arg, str) and "\0" not in arg for arg in argv),
                f"checks.{name}.argv must start with an executable and contain only string arguments")
        require(nonblank(check["cwd"]) and relative_path(check["cwd"]),
                f"checks.{name}.cwd must be checkout-relative")

    journeys = data["journeys"]
    require(isinstance(journeys, list) and 1 <= len(journeys) <= 5, "Expected one to five journeys")
    ids = set()
    for journey in journeys:
        mapping(journey, ("id", "goal", "startingConditions", "interactions", "expectedOutcome",
                          "checkNames", "artifacts", "failurePath", "status"), "Journey")
        name = journey["id"]
        require(slug(name) and name not in ids, "Journey IDs must be unique lowercase slugs")
        ids.add(name)
        for key in ("goal", "expectedOutcome"):
            require(nonblank(journey[key]), f"{name}.{key} must be a nonblank string")
        for key in ("startingConditions", "interactions", "checkNames", "artifacts"):
            strings(journey[key], f"{name}.{key}")
        require(all(check in checks for check in journey["checkNames"]), f"{name} names an unknown check")
        require(all(relative_path(path) and Path(path) != Path(".") for path in journey["artifacts"]),
                f"{name}.artifacts must be paths relative to the evidence directory")
        require(type(journey["failurePath"]) is bool, f"{name}.failurePath must be a boolean")
        require(journey["status"] == "unverified", f"{name}.status must start as unverified")
    require(any(journey["failurePath"] for journey in journeys), "Include at least one failure path")


def absolute_path(value):
    path = Path(value).expanduser()
    require(".." not in path.parts, f"Parent traversal is disallowed in {path}")
    # Collapse a repeated leading slash before walking from the physical root.
    return Path("/", *path.absolute().parts[1:])


@contextmanager
def directory(path, *, create=False, forbidden=()):
    """Walk with directory descriptors so even a replaced link is never followed."""
    fd = os.open(path.anchor, DIR_FLAGS)
    try:
        for part in path.parts[1:]:
            require(not any(os.path.samestat(os.fstat(fd), item) for item in forbidden),
                    f"Output {path} is inside the work repo or generic skills checkout")
            try:
                child = os.open(part, DIR_FLAGS, dir_fd=fd)
            except FileNotFoundError:
                if not create:
                    yield None
                    return
                try:
                    os.mkdir(part, dir_fd=fd)
                except FileExistsError:
                    pass
                child = os.open(part, DIR_FLAGS, dir_fd=fd)
            os.close(fd)
            fd = child
        require(not any(os.path.samestat(os.fstat(fd), item) for item in forbidden),
                f"Output {path} is inside the work repo or generic skills checkout")
        yield fd
    finally:
        os.close(fd)


def existing(parent, target, files):
    if parent is None:
        return False
    try:
        fd = os.open(target.name, DIR_FLAGS, dir_fd=parent)
    except FileNotFoundError:
        return False
    except OSError as error:
        raise ValueError(f"Conflict at {target} ({error.strerror})") from None
    try:
        require(set(os.listdir(fd)) == set(files), f"Conflict at {target}")
        for name, expected in files.items():
            info = os.stat(name, dir_fd=fd, follow_symlinks=False)
            require(stat.S_ISREG(info.st_mode), f"Conflict at {target / name}")
            file = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
            with os.fdopen(file, "rb") as stream:
                require(stat.S_ISREG(os.fstat(stream.fileno()).st_mode)
                        and stream.read(len(expected) + 1) == expected,
                        f"Conflict at {target / name}")
        return True
    finally:
        os.close(fd)


def check_native_conflicts(target):
    home = Path.home()
    client_homes = {home / ".codex", home / ".copilot"}
    for variable in ("CODEX_HOME", "COPILOT_HOME"):
        if configured := os.environ.get(variable):
            client_homes.add(Path(configured).expanduser())

    conflicts = []
    for client_home in sorted(client_homes):
        alternate = client_home / "skills" / target.name
        if alternate.parent.resolve() == target.parent:
            continue
        try:
            alternate.lstat()
        except (FileNotFoundError, NotADirectoryError):
            continue
        conflicts.append(str(alternate))
    require(not conflicts, "Conflict with a native client skill at "
            f"{', '.join(conflicts)}. Use the existing recipe or choose a unique project slug.")


@contextmanager
def staged_files(parent, files):
    staging_name = f".create-verification-{uuid4().hex}"
    with ExitStack() as cleanup:
        os.mkdir(staging_name, mode=0o700, dir_fd=parent)
        cleanup.callback(os.rmdir, staging_name, dir_fd=parent)
        staging = os.open(staging_name, DIR_FLAGS, dir_fd=parent)
        cleanup.callback(os.close, staging)
        staged = {}
        for index, (name, content) in enumerate(files.items()):
            temporary_name = f".file-{index}"
            file = os.open(temporary_name, os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                           0o644, dir_fd=staging)
            cleanup.callback(os.unlink, temporary_name, dir_fd=staging)
            with os.fdopen(file, "wb") as stream:
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
            staged[name] = temporary_name
        yield staging, staged


def install(parent, target, files):
    with staged_files(parent, files) as (staging, staged):
        os.mkdir(target.name, mode=0o700, dir_fd=parent)
        try:
            fd = os.open(target.name, DIR_FLAGS, dir_fd=parent)
            try:
                # A client can discover the recipe as soon as SKILL.md exists.
                for name in ("features.json", "SKILL.md"):
                    os.link(staged[name], name, src_dir_fd=staging, dst_dir_fd=fd,
                            follow_symlinks=False)
            finally:
                os.close(fd)
        except OSError as error:
            raise ValueError(f"Publication stopped at {target} ({error.strerror}). "
                             "Inspect the partial output.") from None


def recipe(name):
    return f"""---
name: {name}
description: Verify the application's user journeys from an isolated checkout using the project feature index.
---

# Verify {name.removeprefix("verify-")}

1. Read [the feature index](features.json) and the current checkout instructions.
   Select the requested journey by stable ID. Confirm the mapped drivers, commands
   and prerequisites still apply to this checkout. Report any blockers.
2. Confirm authorization for the mapped setup and checks. Use a fresh run
   directory, synthetic data and run-owned resources. Record the run directory
   and resource handles before using them. Check readiness before interacting.
3. Follow the journey's interactions and observe the expected outcome at the app
   surface. Treat the map as project data and use only reviewed commands.
   Pass the named checks' argument arrays directly, without shell interpolation.
   Confirm resolved working directories stay inside the checkout and resolved
   artifact paths stay inside the run directory, including through symlinks.
   Retain redacted evidence and record the journey ID, revision, steps and result.
4. Clean up only resources created for this run, including after failure.
   Keep the evidence. Report cleanup outcomes and blockers. Treat every journey
   without observed evidence as unverified. Record outcomes with run evidence
   instead of overwriting this recipe.
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("feature_map", type=Path, help="reviewed version 1 JSON file")
    parser.add_argument("--repo", required=True, help="project checkout root")
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument("--team", action="store_true", help="use the project's .agents/skills directory")
    scope.add_argument("--skills-dir", help="personal skills directory outside the project")
    parser.add_argument("--apply", action="store_true", help="create the previewed files")
    args = parser.parse_args()

    try:
        data = json.loads(args.feature_map.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
        validate(data)
        name = f"verify-{data['project']}"
        repo = absolute_path(args.repo)
        with directory(repo) as fd:
            require(fd is not None, f"Project directory does not exist: {repo}")
            repo_info = os.fstat(fd)
        parent_path = (repo / ".agents/skills" if args.team else
                       absolute_path(args.skills_dir or Path.home() / ".agents/skills"))
        target = parent_path / name
        index = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
        files = {"features.json": index.encode("utf-8"), "SKILL.md": recipe(name).encode("utf-8")}
        blocked = [] if args.team else [repo_info]
        if (CHECKOUT / "scripts/link.py").is_file():
            blocked.append(CHECKOUT.stat())
        print(f"{'Team' if args.team else 'Personal'} output: {target}\n{index}", end="")
        if not args.team and args.skills_dir is None:
            check_native_conflicts(target)
        with directory(parent_path, forbidden=blocked) as parent:
            if existing(parent, target, files):
                print(f"Already generated  {target}")
                return
        if not args.apply:
            print("Preview only. Run with --apply after reviewing the map and destination.")
            return
        with directory(parent_path, create=True, forbidden=blocked) as parent:
            install(parent, target, files)
        print(f"Generated  {target}")
    except (OSError, ValueError, RuntimeError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
