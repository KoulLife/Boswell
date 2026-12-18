"""Which fixture to work on. Set FIXTURE=<folder name> (default: fixture)."""

import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAME = os.getenv("FIXTURE", "fixture")
FIX = HERE / NAME
OUT = HERE / "out" / NAME
