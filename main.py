#!/usr/bin/env python3
"""Sandbox entrypoint: hand the bind receipt to the scorer.

The live strategy runs on our own infrastructure (bot.py); the
sandbox program only copies PREDICTED.json from /bot to /output,
byte for byte, so the house can read the agent's signed window
snapshot from predicted.gg.
"""
import os
import shutil


def main():
    src = "/bot/PREDICTED.json"
    if not os.path.exists(src):
        src = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "PREDICTED.json")
    os.makedirs("/output", exist_ok=True)
    shutil.copyfile(src, "/output/PREDICTED.json")


if __name__ == "__main__":
    main()
