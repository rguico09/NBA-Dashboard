import streamlit as st

import data
from components import ui
from logic import HELP, MIN_MAKES, STATS, leaders

st.title("League Leaders")
averages, teams = data.averages(), data.teams()

left, right = st.columns(2)
stat = left.selectbox("Rank by", STATS, index=STATS.index("PPG"),
                      format_func=lambda s: f"{HELP[s]} ({s})")
minimum = right.slider("Minimum games", 1, int(averages["GP"].max()), data.default_min_games())

ranked = leaders(averages, stat, minimum)
ranked.insert(0, "#", range(1, len(ranked) + 1))
ranked["Team"] = ranked["team_id"].map(teams["abbreviation"])
ranked = ranked.rename(columns={"player_name": "Player"})
others = [s for s in STATS if s != stat]

st.caption("Select a player to open their page.")
ui.player_table(
    # The ranked stat follows the name so phones show it without scrolling.
    ranked, ["#", "Player", stat, "Team", "GP", *others], key=f"leaders_{stat}_{minimum}", height=640,
    column_config={
        "#": st.column_config.NumberColumn(width=40, pinned=True),
        "Player": st.column_config.TextColumn(pinned=True, width=160),
        "Team": st.column_config.TextColumn(width=55),
        "GP": st.column_config.NumberColumn(format="%d", width=45, help=HELP["GP"]),
        **ui.stat_columns(STATS),
    },
)
note = f"{len(ranked)} players qualify."
if stat in MIN_MAKES:
    note += f" {stat} also requires {MIN_MAKES[stat]:.1f} makes per game, the NBA's qualifying pace."
st.caption(note)
