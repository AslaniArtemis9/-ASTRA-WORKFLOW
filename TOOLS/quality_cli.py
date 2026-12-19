#!/usr/bin/env python3
"""CLI entry point for ASTRA Quality Gate."""
try:
    from TOOLS.quality_engine import main
except ModuleNotFoundError:
    from quality_engine import main

if __name__ == "__main__":
    raise SystemExit(main())
