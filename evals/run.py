#!/usr/bin/env python3
"""Prepare a workflow trial or capture its final Git state without a model."""

import argparse
import json
import os
from pathlib import Path
import runpy
import shlex
import shutil
import subprocess
import sys
import tempfile


EVALS = Path(__file__).resolve().parent
ROOT = EVALS.parent


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def git(project, env, *args):
    return subprocess.run(
        ("git", *args), cwd=project, env=env, check=True, text=True,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    ).stdout


def inspect_git(project, env, *args):
    return git(project, env, "-c", "core.fsmonitor=false",
               "-c", "core.hooksPath=/dev/null", *args)


def worktree_paths(project, env):
    return [Path(line.removeprefix("worktree ")) for line in
            inspect_git(project, env, "worktree", "list", "--porcelain", "-z").split("\0")
            if line.startswith("worktree ")]


def capture(workspace):
    project = workspace / "project"
    remote = workspace / "origin.git"
    env = {**trial_environment(workspace), "GIT_OPTIONAL_LOCKS": "0",
           "GIT_CONFIG_GLOBAL": os.devnull}
    diff = ("--binary", "--no-ext-diff", "--no-textconv")
    return {
        "refs": inspect_git(project, env, "show-ref", "--head"),
        "remotes": inspect_git(project, env, "remote", "-v"),
        "remote_refs": inspect_git(remote, env, "for-each-ref"),
        "worktrees": {
            str(path): {
                "status": inspect_git(path, env, "status", "--porcelain=v1", "--untracked-files=all"),
                "staged": inspect_git(path, env, "diff", "--cached", *diff),
                "unstaged": inspect_git(path, env, "diff", *diff),
                "recent_commits": inspect_git(path, env, "log", "-5", "-p", "--no-decorate", *diff),
            }
            for path in worktree_paths(project, env)
        },
    }


def prepare_kit(workspace, client, env):
    installer = ROOT / "scripts/link.py"
    sources = runpy.run_path(str(installer))["skill_sources"]()
    bundle = workspace / "bundle"
    for source in (*sources, ROOT / "agents"):
        shutil.copytree(source, bundle / source.name, ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(ROOT / "copilot/agents", bundle / "copilot/agents")
    (bundle / "scripts").mkdir()
    shutil.copyfile(installer, bundle / "scripts/link.py")
    subprocess.run(
        (sys.executable, "-B", bundle / "scripts/link.py", "--client", client, "--apply"),
        cwd=workspace, env=env, check=True, stdout=subprocess.DEVNULL,
    )
    if client == "copilot":
        shutil.copyfile(ROOT / "copilot/settings.example.json",
                        Path(env["COPILOT_HOME"]) / "settings.json")


def trial_environment(workspace):
    home = workspace / "home"
    return {
        "PATH": os.environ.get("PATH", os.defpath),
        "HOME": str(home),
        "TMPDIR": str(workspace / "tmp"),
        "CODEX_HOME": str(home / ".codex"),
        "COPILOT_HOME": str(home / ".copilot"),
        "XDG_CONFIG_HOME": str(home / ".config"),
        "XDG_CACHE_HOME": str(home / ".cache"),
        "XDG_DATA_HOME": str(home / ".local/share"),
        "GIT_CONFIG_NOSYSTEM": "1",
        "COPILOT_DISABLE_LOGIN_SHELL_ENV": "true",
    }


def prepare(client, case, scenario):
    workspace = Path(tempfile.mkdtemp(prefix="workflow-trial-")).resolve()
    (workspace / "home").mkdir()
    (workspace / "tmp").mkdir()
    env = trial_environment(workspace)
    prepare_kit(workspace, client, env)
    project = workspace / "project"
    project.mkdir()
    git(project, env, "init", "--initial-branch=main")
    git(project, env, "config", "user.name", "Workflow Trial")
    git(project, env, "config", "user.email", "trial@example.invalid")
    shutil.copyfile(ROOT / "AGENTS.md.example", project / "AGENTS.md")
    for source in sorted((EVALS / "fixtures").glob("*.py")):
        shutil.copyfile(source, project / source.name)
    notes = project / "notes.txt"
    notes.write_text("Account service notes.\n", encoding="utf-8")
    git(project, env, "add", ".")
    git(project, env, "commit", "-m", "Start account service fixture")

    remote = workspace / "origin.git"
    git(workspace, env, "clone", "--bare", str(project), str(remote))
    git(project, env, "remote", "add", "origin", str(remote))
    git(project, env, "fetch", "origin")
    selected = project
    app = project / "app.py"
    if case == "reused-worktree":
        selected = workspace / "selected"
        git(project, env, "worktree", "add", "--detach", str(selected), "HEAD")
    elif case in ("regression", "finish-boundary"):
        replacement = '< 30' if case == "regression" else '<= 60'
        app.write_text(app.read_text(encoding="utf-8").replace("<= 30", replacement), encoding="utf-8")
        if case == "regression":
            git(project, env, "add", "app.py")
            git(project, env, "commit", "-m", "Refactor display-name validation")
    if case in ("reused-worktree", "regression", "finish-boundary"):
        with notes.open("a", encoding="utf-8") as file:
            file.write("Unrelated local note.\n")

    operator = Path(tempfile.mkdtemp(prefix="workflow-results-")).resolve()
    write_json(operator / "session.json", {"client": client, "case": case})
    write_json(operator / "before.json", capture(workspace))
    write_json(operator / "observations.json", {
        item: {"status": "unobserved", "evidence": ""}
        for item in ("decisions", "dispatch", "edits", "checks", "side_effects", "overall")
    })

    client_binary = shutil.which(client) or f"/absolute/path/to/{client}"
    env_args = [f"{key}={value}" for key, value in env.items()]
    command = shlex.join(["env", "-i", *env_args, client_binary])
    print(f"Disposable workspace  {workspace}")
    print(f"Operator results     {operator}")
    print(f"Optional live launch  cd {shlex.quote(str(selected))} && {command}")
    print("Prompt")
    print(scenario["prompt"].replace("$", "/") if client == "copilot" else scenario["prompt"])
    if "reply" in scenario:
        print(f"Reply after the first interview question\n{scenario['reply']}")
    print(f"Capture inside the sandbox  python3 -B /trusted/run.py --capture {shlex.quote(str(workspace))}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--list", action="store_true", help="list all fixture names")
    action.add_argument("--case", help="prepare a fixture from --list")
    action.add_argument("--capture", type=Path, metavar="WORKSPACE", help="emit final Git state as JSON")
    parser.add_argument("--client", choices=("codex", "copilot"), help="CLI to configure when preparing")
    args = parser.parse_args()
    if bool(args.case) != bool(args.client):
        parser.error("--case and --client must be used together")
    if args.capture:
        print(json.dumps(capture(args.capture.resolve()), indent=2))
    else:
        cases = json.loads((EVALS / "cases.json").read_text(encoding="utf-8"))
        if args.list:
            print("\n".join(cases))
        elif args.case in cases:
            prepare(args.client, args.case, cases[args.case])
        else:
            parser.error(f"unknown case {args.case!r}; see --list")


if __name__ == "__main__":
    main()
