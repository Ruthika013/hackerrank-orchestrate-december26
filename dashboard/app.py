"""Compatibility launcher for the root Flask application.

The application and routes live in repository-root ``app.py``. This file keeps
the previous dashboard path usable without duplicating any application logic.
"""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import app  # noqa: E402

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
