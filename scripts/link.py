"""Preview personal Codex or Copilot CLI links. Only --apply creates links, never replacements."""

import argparse
import os
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SKILLS = sorted(path.parent for path in ROOT.glob("*/SKILL.md"))


def entry_exists(path):
    """Count dangling links and distinguish missing entries from failed lookups."""
    try:
        path.lstat()
    except (FileNotFoundError, NotADirectoryError):
        return False
    except OSError as error:
        raise SystemExit(f"Cannot inspect {path} ({error.strerror}). "
                         "Check directory search access. No links created.") from None
    return True


def existing_parent(target):
    return next(p for p in target.parents if entry_exists(p))


def unique_targets(source, target, alternate):
    """Check both names, reusing an alternate install without adding a duplicate."""
    if entry_exists(alternate) or not existing_parent(alternate).is_dir():
        yield source, alternate
        if not entry_exists(target):
            return
    yield source, target


def targets(client, skipped):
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
            yield from unique_targets(source, shared, legacy)
            continue
        personal = copilot / "skills" / source.name
        # Custom Copilot homes can skip ~/.agents/skills. With a legacy-only
        # Codex install, adding a shared link would also expose a duplicate.
        if copilot != home / ".copilot" or (entry_exists(legacy) and not entry_exists(shared)):
            yield source, personal
        else:
            yield from unique_targets(source, shared, personal)

    if client == "codex":
        for agent in sorted((ROOT / "agents").glob("*.toml")):
            yield agent, codex / "agents" / agent.name
    else:
        for agent in sorted((ROOT / "copilot/agents").glob("*.agent.md")):
            target = copilot / "agents" / agent.name
            # Copilot gives reviewer.md and reviewer.agent.md the same ID.
            alternate = target.with_name(agent.name.removesuffix(".agent.md") + ".md")
            yield from unique_targets(agent, target, alternate)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--client", choices=("codex", "copilot"), default="codex",
                        help="select the CLI to configure (default: codex)")
    parser.add_argument("--apply", action="store_true", help="create missing links")
    parser.add_argument("--skip-skill", action="append", default=[], metavar="NAME",
                        choices=[path.name for path in SKILLS],
                        help="leave this skill alone, for example an existing grill-with-docs")
    args = parser.parse_args()
    pending = []
    conflicts = set()
    inaccessible = set()
    for source, target in targets(args.client, args.skip_skill):
        parent = existing_parent(target)
        if not parent.is_dir():
            conflicts.add(parent)
        elif entry_exists(target):
            if target.is_symlink() and target.exists() and target.samefile(source):
                print(f"Already linked  {target}")
            else:
                conflicts.add(target)
        elif not os.access(parent, os.W_OK | os.X_OK):
            inaccessible.add(parent)
        else:
            pending.append((source, target))
            print(f"Link  {target} -> {source}")

    if conflicts or inaccessible:
        for target in sorted(conflicts):
            print(f"Conflict  {target}")
        for parent in sorted(inaccessible):
            print(f"Need write and search access  {parent}")
        raise SystemExit("No links created. Resolve the reported issues before applying.")
    if not args.apply:
        print("Preview only. Run with --apply to create these links.")
        return

    for source, target in pending:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.symlink_to(source, target_is_directory=source.is_dir())
    print(f"Created {len(pending)} links.")


if __name__ == "__main__":
    main()
