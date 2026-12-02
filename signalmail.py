#!/usr/bin/env python3
"""Compatibility launcher for running signalmail from a source checkout."""

from signalmail.cli import main


if __name__ == "__main__":
    raise SystemExit(main())
