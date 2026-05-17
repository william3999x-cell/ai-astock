#!/usr/bin/env python3
"""AI Astock Development CLI Tool.

Commands:
    python tools/dev.py start   - Start backend + frontend + scheduler
    python tools/dev.py sync    - Run data sync
    python tools/dev.py scan    - Run market scan
    python tools/dev.py ai-decision - Run AI decision
    python tools/dev.py replay  - Run minute replay
    python tools/dev.py report  - Generate reports
    python tools/dev.py verify  - Run verification checks
"""

import argparse
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = PROJECT_ROOT / "backend"
FRONTEND_DIR = PROJECT_ROOT / "frontend"


def cmd_start(args):
    """Start all services."""
    print("[dev] Starting AI Astock...")
    print("[dev] Backend:  http://127.0.0.1:8000")
    print("[dev] Frontend: http://localhost:5173")
    print("[dev] API Docs: http://127.0.0.1:8000/api/docs")

    backend = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000", "--reload"],
        cwd=BACKEND_DIR,
    )
    frontend = subprocess.Popen(
        ["npm", "run", "dev"],
        cwd=FRONTEND_DIR,
    )

    try:
        backend.wait()
        frontend.wait()
    except KeyboardInterrupt:
        print("\n[dev] Shutting down...")
        backend.terminate()
        frontend.terminate()


def cmd_sync(args):
    """Run data synchronization."""
    print("[dev] Running data sync... (not yet implemented)")


def cmd_scan(args):
    """Run market scan."""
    print("[dev] Running market scan... (not yet implemented)")


def cmd_ai_decision(args):
    """Run AI decision."""
    print("[dev] Running AI decision... (not yet implemented)")


def cmd_replay(args):
    """Run minute replay."""
    print("[dev] Running minute replay... (not yet implemented)")


def cmd_report(args):
    """Generate reports."""
    print("[dev] Generating reports... (not yet implemented)")


def cmd_verify(args):
    """Run verification checks."""
    print("[dev] Running verification... (not yet implemented)")


def main():
    parser = argparse.ArgumentParser(description="AI Astock Dev CLI")
    subparsers = parser.add_subparsers(dest="command")

    subparsers.add_parser("start", help="Start all services")
    subparsers.add_parser("sync", help="Run data sync")
    subparsers.add_parser("scan", help="Run market scan")
    subparsers.add_parser("ai-decision", help="Run AI decision")
    subparsers.add_parser("replay", help="Run minute replay")
    subparsers.add_parser("report", help="Generate reports")
    subparsers.add_parser("verify", help="Run verification")

    args = parser.parse_args()
    cmds = {
        "start": cmd_start, "sync": cmd_sync, "scan": cmd_scan,
        "ai-decision": cmd_ai_decision, "replay": cmd_replay,
        "report": cmd_report, "verify": cmd_verify,
    }
    if args.command in cmds:
        cmds[args.command](args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
