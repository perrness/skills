"""Preview personal Codex links. Only --apply creates links, never replacements."""

import argparse
import os
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SKILLS = sorted(path.parent for path in ROOT.glob("*/SKILL.md"))


def targets(skipped):
    home = Path.home()
    codex = Path(os.environ.get("CODEX_HOME") or home / ".codex").expanduser()
    for source in SKILLS:
        if source.name in skipped:
            print(f"Skip bundled skill  {source.name}")
            continue
        target = home / ".agents" / "skills" / source.name
        legacy = codex / "skills" / source.name
        # An older installation with this name would appear twice in Codex.
        if legacy.exists() or legacy.is_symlink():
            yield source, legacy
            if not (target.exists() or target.is_symlink()):
                continue
        yield source, target
    for agent in sorted((ROOT / "agents").glob("*.toml")):
        yield agent, codex / "agents" / agent.name


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="create missing links")
    parser.add_argument("--skip-skill", action="append", default=[], metavar="NAME",
                        choices=[path.name for path in SKILLS],
                        help="leave this skill alone, for example an existing grill-with-docs")
    args = parser.parse_args()
    pending = []
    conflicts = set()
    for source, target in targets(args.skip_skill):
        blocked = next((p for p in target.parents if os.path.lexists(p) and not p.is_dir()), None)
        if blocked:
            conflicts.add(blocked)
        elif target.is_symlink() and target.exists() and target.samefile(source):
            print(f"Already linked  {target}")
        elif os.path.lexists(target):
            conflicts.add(target)
        else:
            pending.append((source, target))
            print(f"Link  {target} -> {source}")

    if conflicts:
        for target in sorted(conflicts):
            print(f"Conflict  {target}")
        raise SystemExit("No links created. Resolve conflicting installs before applying.")
    if not args.apply:
        print("Preview only. Run with --apply to create these links.")
        return

    for source, target in pending:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.symlink_to(source, target_is_directory=source.is_dir())
    print(f"Created {len(pending)} links.")


if __name__ == "__main__":
    main()
