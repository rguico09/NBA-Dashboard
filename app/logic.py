"""The calculations now live in backend/logic.py, shared with the API. This keeps Streamlit's imports working."""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

from backend.logic import *  # noqa: E402, F401, F403
