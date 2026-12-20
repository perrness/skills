"""Demonstrate the notes CLI from clean data and preserve run evidence."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def demonstrate(run, python, force_failure):
    evidence = {"journey": "add-and-read-note", "status": "blocked", "steps": [], "cleaned": True}
    executable = shutil.which(python)
    if executable is None:
        evidence["blocker"] = "Requested Python interpreter unavailable"
        return evidence

    with tempfile.TemporaryDirectory(dir=run, prefix="data-") as data:
        env = {**os.environ, "NOTES_DATA": str(Path(data) / "notes.txt")}
        for arguments, expected in (
            (["ready"], "ready\n"),
            (["add", "Pack lunch"], "1\n"),
            (["show", "999" if force_failure else "1"], "Pack lunch\n"),
        ):
            try:
                result = subprocess.run(
                    [executable, Path(__file__).with_name("notes.py"), *arguments],
                    env=env, capture_output=True, text=True, timeout=5,
                )
            except (OSError, subprocess.TimeoutExpired) as error:
                evidence["blocker"] = str(error)
                return evidence
            evidence["steps"].append({"arguments": arguments, "returncode": result.returncode,
                                      "stdout": result.stdout, "stderr": result.stderr})
            if result.returncode or result.stdout != expected:
                evidence["status"] = "failed"
                evidence["blocker"] = f"{arguments[0]} did not produce {expected.strip()!r}"
                return evidence
        evidence["status"] = "passed"
    return evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path, help="new directory for evidence and isolated data")
    parser.add_argument("--python", default=sys.executable, help="interpreter for the fixture CLI")
    parser.add_argument("--force-failure", action="store_true", help="exercise cleanup after a failed check")
    args = parser.parse_args()
    run = args.run.absolute()
    run.mkdir()
    evidence = demonstrate(run, args.python, args.force_failure)
    (run / "evidence.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    print(f"{evidence['status']}: {run / 'evidence.json'}")
    return 0 if evidence["status"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
