"""Keep the original uvicorn app:app command working."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "apps/api"))
from apps.api.app import app as app
