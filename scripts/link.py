"""Preview personal Codex or Copilot CLI installs and upgrades. Use --apply to write."""

import argparse
import os
from pathlib import Path
import stat
import tempfile


ROOT = Path(__file__).resolve().parents[1]
SKILLS = sorted(path.parent for path in ROOT.glob("*/SKILL.md"))


def entry_stat(path):
    """Count dangling links and distinguish missing entries from failed lookups."""
    try:
        return path.lstat()
    except (FileNotFoundError, NotADirectoryError):
        return None
    except OSError as error:
        raise SystemExit(f"Cannot inspect {path} ({error.strerror}). "
                         "Check directory search access.") from None


def entry_exists(path):
    return entry_stat(path) is not None


def existing_parent(target):
    return next(p for p in target.parents if entry_exists(p))


def unique_targets(source, target, alternate):
    """Check both names, reusing an alternate install without adding a duplicate."""
    if entry_exists(alternate) or not existing_parent(alternate).is_dir():
        yield source, alternate
        if not entry_exists(target):
            return
    yield source, target


def install_targets(client, skipped):
    home = Path.home()
    codex = Path(os.environ.get("CODEX_HOME") or home / ".codex").expanduser()
    if client == "copilot":
        copilot = Path(os.environ.get("COPILOT_HOME") or home / ".copilot").expanduser()
    for source in SKILLS:
        if source.name in skipped:
            print(f"Skip bundled skill  {source.name}")
            continue
        shared = home / ".agents" / "skills" / source.name
        legacy = codex / "skills" / source.name
        if client == "codex":
            for item in unique_targets(source, shared, legacy):
                yield "Link", *item
            continue
        personal = copilot / "skills" / source.name
        # Custom Copilot homes can skip ~/.agents/skills. With a legacy-only
        # Codex install, adding a shared link would also expose a duplicate.
        if copilot != home / ".copilot" or (entry_exists(legacy) and not entry_exists(shared)):
            yield "Link", source, personal
        else:
            for item in unique_targets(source, shared, personal):
                yield "Link", *item

    if client == "codex":
        for agent in sorted((ROOT / "agents").glob("*.toml")):
            yield "Copy", agent, codex / "agents" / agent.name
        yield "Retire", ROOT / "agents/orchestrator.toml", codex / "agents/orchestrator.toml"
    else:
        for agent in sorted((ROOT / "copilot/agents").glob("*.agent.md")):
            target = copilot / "agents" / agent.name
            # Copilot gives reviewer.md and reviewer.agent.md the same ID.
            alternate = target.with_name(agent.name.removesuffix(".agent.md") + ".md")
            for item in unique_targets(agent, target, alternate):
                yield "Link", *item
        retired = ROOT / "copilot/agents/orchestrator.agent.md"
        for name in (retired.name, "orchestrator.md"):
            yield "Retire", retired, copilot / "agents" / name


def direct_link(target, source, info, *, original_parent=None):
    if info is None or not stat.S_ISLNK(info.st_mode):
        return False
    raw_destination = os.readlink(target)
    # Check the final component before Path can collapse a trailing slash or dot.
    if os.path.basename(raw_destination) != source.name:
        return False
    parent = original_parent if original_parent is not None else target.parent
    destination = parent.resolve() / raw_destination
    # Resolve the parent only. Following the last component would admit chains
    # and require the retired source file to still exist.
    if Path(os.path.abspath(destination)) != source:
        return False
    try:
        return Path(os.path.realpath(destination.parent, strict=True)) == source.parent
    except OSError:
        return False


def can_change(parent, info):
    if not os.access(parent, os.W_OK | os.X_OK):
        return False
    if info is not None:
        directory = parent.stat()
        if directory.st_mode & stat.S_ISVTX:
            return os.geteuid() in (0, directory.st_uid, info.st_uid)
    return True


def preflight(client, skipped):
    pending = []
    conflicts = set()
    inaccessible = set()
    for action, source, target in install_targets(client, skipped):
        info = entry_stat(target)
        data = None
        if action == "Retire" and not direct_link(target, source, info):
            continue
        parent = existing_parent(target)
        if not parent.is_dir():
            conflicts.add(parent)
            continue
        if action == "Copy":
            data = source.read_bytes()
            if direct_link(target, source, info):
                action = "Migrate"
            elif info is not None:
                if (stat.S_ISREG(info.st_mode) and not os.path.samestat(info, source.stat())
                        and target.read_bytes() == data):
                    print(f"Already copied  {target}")
                else:
                    conflicts.add(target)
                continue
        elif action == "Link" and info is not None:
            if stat.S_ISLNK(info.st_mode) and target.exists() and target.samefile(source):
                print(f"Already linked  {target}")
            else:
                conflicts.add(target)
            continue
        if not can_change(parent, info):
            inaccessible.add(parent)
            continue
        pending.append((action, source, target, info, data))
        print(f"{action}  {target} -> {source}")

    if conflicts or inaccessible:
        for target in sorted(conflicts):
            print(f"Conflict  {target}")
        for parent in sorted(inaccessible):
            print(f"Need write and search access  {parent}")
        raise SystemExit("No changes made. Resolve the reported issues before applying.")
    return pending


def verify_owned_link(target, source, expected, *, displaced=None):
    entry = displaced if displaced is not None else target
    info = entry_stat(entry)
    if (not direct_link(entry, source, info, original_parent=target.parent)
            or not os.path.samestat(info, expected)):
        raise SystemExit(f"Install stopped because {target} changed after preflight.")


def change_owned_link(target, source, expected, staged=None):
    verify_owned_link(target, source, expected)
    recovery = Path(tempfile.mkdtemp(dir=target.parent, prefix=".skills-install-"))
    displaced = recovery / target.name
    try:
        # Move the entry out of the public path before deciding what to delete.
        target.rename(displaced)
        verify_owned_link(target, source, expected, displaced=displaced)
        if staged is not None:
            target.hardlink_to(staged)
        displaced.unlink()
    finally:
        if entry_exists(displaced):
            try:
                if displaced.is_symlink():
                    os.symlink(os.readlink(displaced), target)
                else:
                    target.hardlink_to(displaced)
            except OSError as error:
                raise SystemExit(f"Install stopped because {target} could not be restored "
                                 f"({error.strerror}). The displaced entry is at {displaced}.") from None
            displaced.unlink()
        recovery.rmdir()


def apply(action, source, target, expected, data):
    if action == "Retire":
        change_owned_link(target, source, expected)
        return

    target.parent.mkdir(parents=True, exist_ok=True)
    if action == "Link":
        target.symlink_to(source, target_is_directory=source.is_dir())
        return

    # Publish complete bytes from the same directory. A hard link to the
    # temporary file creates the missing destination exclusively.
    staged = tempfile.NamedTemporaryFile(dir=target.parent, delete=False)
    staged_path = Path(staged.name)
    try:
        with staged:
            staged.write(data)
        if action == "Migrate":
            change_owned_link(target, source, expected, staged_path)
        else:
            target.hardlink_to(staged_path)
    finally:
        staged_path.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--client", choices=("codex", "copilot"), default="codex",
                        help="select the CLI to configure (default: codex)")
    parser.add_argument("--apply", action="store_true", help="apply the previewed changes")
    parser.add_argument("--skip-skill", action="append", default=[], metavar="NAME",
                        choices=[path.name for path in SKILLS],
                        help="leave this skill alone, for example an existing grill-with-docs")
    args = parser.parse_args()
    try:
        pending = preflight(args.client, args.skip_skill)
    except OSError as error:
        raise SystemExit(f"{error}. No changes made.") from None
    if not args.apply:
        print("Preview only. Run with --apply to make these changes.")
        return

    try:
        for item in pending:
            apply(*item)
    except OSError as error:
        raise SystemExit(f"Install stopped: {error}") from None
    actions = [item[0] for item in pending]
    print(f"Created {actions.count('Link')} links. "
          f"Roles: {actions.count('Copy')} copied, {actions.count('Migrate')} migrated, "
          f"{actions.count('Retire')} retired.")


if __name__ == "__main__":
    main()
