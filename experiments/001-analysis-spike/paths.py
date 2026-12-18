"""Which fixture to work on. Set FIXTURE=<folder name or absolute path> (default: fixture)."""

import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAME = os.getenv("FIXTURE", "fixture")
FIX = HERE / NAME            # an absolute path stays as is
OUT = HERE / "out" / FIX.name
