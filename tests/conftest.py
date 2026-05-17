"""Pytest configuration: add backend/ to sys.path for module imports."""

import sys
from pathlib import Path

BACKEND = str(Path(__file__).resolve().parent.parent / "backend")
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)
