#!/usr/bin/env python3
"""Sandbox entrypoint for predicted-stocks-week-01.

The make.fun grader runs this offline, twice, and expects a
byte-identical copy of the bind file at /output/PREDICTED.json.
The live trading bot is bot.py; it runs on the entrant's own
machine and is never executed by the sandbox.
"""
import os
import shutil
import sys


def main():
    candidates = ["/bot/PREDICTED.json",
                  os.path.join(os.path.dirname(os.path.abspath(__file__)),
                               "PREDICTED.json"),
                  "PREDICTED.json"]
    source = next((path for path in candidates if os.path.exists(path)),
                  None)
    if source is None:
        print("PREDICTED.json not found", file=sys.stderr)
        return 1
    output_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(output_dir, exist_ok=True)
    destination = os.path.join(output_dir, "PREDICTED.json")
    with open(source, "rb") as handle:
        payload = handle.read()
    with open(destination, "wb") as handle:
        handle.write(payload)
    print(f"copied {len(payload)} bytes to {destination}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
