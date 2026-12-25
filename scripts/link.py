"""Preview personal Codex, Copilot CLI or Claude Code installs and upgrades. Use --apply to write."""

import argparse
from collections import Counter
import os
from pathlib import Path
import re
import stat
import tempfile
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
SHIPPED_SKILLS = (
    "architecture-review", "correct", "create-verification", "design", "finish-it", "grill-me", "grill-with-docs",
    "implement", "investigate", "maintain-verification", "orchestrate", "plan", "pr-review", "project-audit",
    "simplify-instructions", "verify",
)


def skill_sources():
    discovered = {path.parent.name for path in ROOT.glob("*/SKILL.md")}
    expected = set(SHIPPED_SKILLS)
    errors = []
    for label, names in (
        ("Missing skill directories", expected - discovered),
        ("Unexpected skill directories", discovered - expected),
        ("Duplicate inventory names", {name for name, count in Counter(SHIPPED_SKILLS).items() if count > 1}),
    ):
        if names:
            errors.append(f"{label}: {', '.join(sorted(names))}")

    declared = []
    for directory in sorted(discovered & expected):
        source = ROOT / directory
        skill = source / "SKILL.md"
        if source.is_symlink() or skill.is_symlink() or not skill.is_file():
            errors.append(f"{directory}/SKILL.md must be a regular file in a regular directory")
            continue
        lines = skill.read_text(encoding="utf-8").splitlines()
        end = next((i for i, line in enumerate(lines[1:], 1) if line == "---"), 0)
        names = [line.partition(":")[2].strip() for line in lines[1:end] if line.startswith("name:")]
        if len(names) != 1 or not lines or lines[0] != "---":
            errors.append(f"{directory}/SKILL.md must declare one frontmatter name")
        else:
            declared.append(names[0])
            if names[0] != directory:
                errors.append(f"{directory}/SKILL.md declares name {names[0]!r}, expected {directory!r}")

        for document in sorted(source.rglob("*.md")):
            for reference in local_references(document.read_text(encoding="utf-8")):
                target = (document.parent / unquote(reference.path)).resolve() if reference.path else document
                if not target.is_relative_to(ROOT) or not target.exists():
                    errors.append(f"{document.relative_to(ROOT)} has invalid local reference {reference.geturl()!r}")
                elif reference.fragment and target.suffix == ".md" and target.is_file():
                    if unquote(reference.fragment) not in heading_anchors(target):
                        errors.append(f"{document.relative_to(ROOT)} has invalid local reference {reference.geturl()!r}")

    duplicates = sorted(name for name, count in Counter(declared).items() if count > 1)
    if duplicates:
        errors.append(f"Duplicate frontmatter names: {', '.join(duplicates)}")
    if errors:
        raise SystemExit("\n".join((*errors, "No changes made.")))
    return tuple(ROOT / name for name in SHIPPED_SKILLS)


REFERENCE_LABEL = r"^ {0,3}\[[^\]\n]+\]:"


def markdown_prose(markdown):
    """Extract prose from the block forms used in shipped skill documents."""
    prose = []
    fence = ""
    previous_depth = 0
    definition_open = False
    for line in markdown.splitlines():
        depth = 0
        # Inside a fence, deeper quote markers are literal code.
        while (not fence or depth < previous_depth) and (
            quote := re.match(r"^ {0,3}>[ \t]?", line)
        ):
            depth += 1
            line = line[quote.end():]
        if depth != previous_depth:
            fence = ""
            definition_open = False
            prose.append("")
        previous_depth = depth
        marker = re.match(r"^ {0,3}(`{3,}|~{3,})(.*)$", line)
        if definition_open and line.strip() and not marker:
            prose.append(line)
            definition_open = False
            continue
        if fence:
            if marker and marker[1].startswith(fence) and not marker[2].strip():
                fence = ""
        elif marker:
            fence = marker[1]
            prose.append("")
        elif line.expandtabs(4).startswith("    "):
            prose.append("")
        else:
            prose.append(line)
        definition_open = not fence and re.fullmatch(REFERENCE_LABEL + r"[ \t]*", line)
    return "\n".join(prose)


def local_references(markdown):
    """Find inline links and reference definitions outside Markdown code examples."""
    code_span = r"(?<!`)(`+)(?!`)(?:(?!\n[ \t]*\n).)*?(?<!`)\1(?!`)"
    prose = re.sub(code_span, " ", markdown_prose(markdown), flags=re.DOTALL)
    starts = r"\]\(\s*|" + REFERENCE_LABEL + r"[ \t]*(?:\n[ \t]*)?"
    for match in re.finditer(starts, prose, re.MULTILINE):
        destination = link_destination(prose, match.end())
        if destination:
            url = urlsplit(destination)
            if not url.scheme and not url.netloc:
                yield url


def link_destination(prose, start):
    if prose[start:start + 1] == "<":
        angled = re.match(r"<([^>\n]+)>", prose[start:])
        return angled[1] if angled else ""
    depth = 0
    end = start
    for char in prose[start:]:
        if char.isspace() or (char == ")" and depth == 0):
            break
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
        end += 1
    return prose[start:end] if not depth else ""


def heading_anchors(document):
    """Generate anchors for the ATX headings used by skill references."""
    prose = markdown_prose(document.read_text(encoding="utf-8"))
    headings = re.findall(r"^ {0,3}#{1,6}[ \t]+([^\n]+)", prose, re.MULTILINE)
    anchors = set()
    for heading in headings:
        slug = re.sub(r"[^\w -]", "", heading.rstrip(" #").lower()).replace(" ", "-")
        anchor = slug
        index = 0
        while anchor in anchors:
            index += 1
            anchor = f"{slug}-{index}"
        anchors.add(anchor)
    return anchors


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
    claude = Path(os.environ.get("CLAUDE_CONFIG_DIR") or home / ".claude").expanduser()
    if client == "copilot":
        copilot = Path(os.environ.get("COPILOT_HOME") or home / ".copilot").expanduser()
    for source in skill_sources():
        if source.name in skipped:
            print(f"Skip bundled skill  {source.name}")
            continue
        if client == "claude":
            yield "Link", source, claude / "skills" / source.name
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
    elif client == "claude":
        for agent in sorted((ROOT / "claude/agents").glob("*.md")):
            yield "Copy", agent, claude / "agents" / agent.name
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
    parser.add_argument("--client", choices=("codex", "copilot", "claude"), default="codex",
                        help="select the CLI to configure (default: codex)")
    parser.add_argument("--apply", action="store_true", help="apply the previewed changes")
    parser.add_argument("--skip-skill", action="append", default=[], metavar="NAME",
                        choices=SHIPPED_SKILLS,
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
