"""A tiny CLI with storage selected by NOTES_DATA."""

import argparse
import os
from pathlib import Path
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("ready")
    add = commands.add_parser("add")
    add.add_argument("text")
    show = commands.add_parser("show")
    show.add_argument("number", type=int)
    args = parser.parse_args()
    try:
        data = Path(os.environ["NOTES_DATA"])
        with data.open("a+", encoding="utf-8") as notes:
            notes.seek(0)
            entries = notes.read().splitlines()
            if args.action == "ready":
                print("ready")
            elif args.action == "add":
                notes.write(args.text + "\n")
                print(len(entries) + 1)
            elif 1 <= args.number <= len(entries):
                print(entries[args.number - 1])
            else:
                parser.exit(1, "note not found\n")
    except (KeyError, OSError) as error:
        parser.exit(1, f"storage unavailable: {error}\n")


if __name__ == "__main__":
    sys.exit(main())
