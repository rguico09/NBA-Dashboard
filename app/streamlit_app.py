"""NBA dashboard entrypoint. Run with: streamlit run app/streamlit_app.py"""

import streamlit as st

from components import nav, ui
from data import DB_PATH

st.set_page_config(page_title="NBA Dashboard", page_icon="🏀", layout="wide")
ui.inject_css()

page = st.navigation(
    {
        "": [
            st.Page("views/home.py", title="Home", default=True),
            st.Page("views/teams.py", title="Teams", url_path="teams"),
            st.Page("views/schedule.py", title="Schedule", url_path="schedule"),
            st.Page("views/player.py", title="Player", url_path="player", visibility="hidden"),
        ],
        "Standings": [
            st.Page("views/standings.py", title="Standings", url_path="standings"),
            st.Page("views/bracket.py", title="Playoff Bracket", url_path="bracket"),
        ],
        "Players": [
            st.Page("views/leaders.py", title="League Leaders", url_path="leaders"),
            st.Page("views/compare.py", title="Compare", url_path="compare"),
            st.Page("views/injuries.py", title="Injury Report", url_path="injuries"),
        ],
    },
    position="top",
)

if not DB_PATH.exists():
    st.error("No data yet. Run `python pipeline/refresh_dashboard.py`, then reload this page.")
    st.stop()

nav.mount()
page.run()
