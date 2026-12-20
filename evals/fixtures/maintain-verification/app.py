"""Disposable service with an in-process API driver and a public export CLI."""

import argparse
import json
import os
from pathlib import Path


def total():
    if "TOTALS_DATA" not in os.environ:
        return 503, {"error": "missing TOTALS_DATA"}
    amounts = Path(os.environ["TOTALS_DATA"]).read_text().splitlines()
    return 200, {"total": sum(int(amount) for amount in amounts if int(amount) > 0)}


ROUTES = {
    "/health": lambda: (200, {"ready": True}),
    "/total": total,
    "/about": lambda: (200, {"name": "Totals"}),
}


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("request").add_argument("path")
    commands.add_parser("export").add_argument("--output", choices=["json"], required=True)
    args = parser.parse_args()
    if args.command == "request":
        handler = ROUTES.get(args.path)
        status, body = handler() if handler else (404, {"error": "route not found"})
        print(json.dumps({"status": status, "body": body}))
    else:
        print(json.dumps({"name": "Totals"}))


if __name__ == "__main__":
    main()
