"""The "Refresh data" button. It runs pipeline/refresh_dashboard.py, which does all the fetching."""

import re
import subprocess
import sys
import threading
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "pipeline" / "refresh_dashboard.py"
TIMEOUT_SECONDS = 300


@st.cache_resource
def _lock():
    """Shared by every open tab, so two refreshes never run at once."""
    return threading.Lock()


def run_refresh():
    """Run the script and return (kind, message) to show the user."""
    if not _lock().acquire(blocking=False):
        return "warning", "A refresh is already running. Reload the page in a moment."
    try:
        # sys.executable is the Python running the app, so the same packages are used.
        done = subprocess.run([sys.executable, str(SCRIPT)], cwd=ROOT, capture_output=True,
                              text=True, timeout=TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired:
        return "error", "The refresh took too long and was stopped. Some data may not be updated."
    finally:
        _lock().release()
    if done.returncode == 0:
        return "success", "Data is up to date."
    print(done.stdout, done.stderr, file=sys.stderr)  # full details for the terminal
    failed = re.findall(r"^(\w+): FAILED", done.stdout, flags=re.MULTILINE)
    if failed:
        names = ", ".join(name.replace("_", " ") for name in failed)
        return "warning", f"Could not update: {names}. The previous data was kept for these."
    return "error", "The refresh failed. See the terminal running the app for details."


def button(compact=False):
    """Draw the button and return whether it was selected. `compact` shows only the icon."""
    return st.button("Refresh data", icon=":material/refresh:", key="refresh_compact" if compact else "refresh",
                     help="Refresh data. Takes about 30 seconds.")


def handle(clicked):
    """Refresh if the button was selected, and show how the last refresh went.

    Separate from button() so the messages can sit outside the button's row.
    """
    if clicked:
        with st.spinner("Fetching the latest data. This takes about 30 seconds."):
            st.session_state.refresh_result = run_refresh()
        st.rerun()  # redraw the whole page with the new data
    if "refresh_result" in st.session_state:
        kind, message = st.session_state.pop("refresh_result")
        getattr(st, kind)(message)
