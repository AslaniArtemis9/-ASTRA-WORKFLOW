#!/usr/bin/env python3
"""CLI entry point for the ASTRA Workflow Orchestrator."""
try:
    from TOOLS.workflow_engine import main
except ModuleNotFoundError:
    from workflow_engine import main

if __name__ == "__main__":
    raise SystemExit(main())
