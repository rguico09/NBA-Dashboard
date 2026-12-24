import streamlit as st

import data
import favourites
from components import refresh, ui
from logic import leaders

RESULTS_SHOWN = 6

teams, games, today = data.teams(), data.games(), data.today()

st.title(f"NBA {data.season_label()}")
updated = data.last_updated()
st.caption(f"Data updated {updated:%b} {updated.day}, {updated.hour % 12 or 12}:{updated:%M %p} ET")
refresh.button()

st.header("Favourite teams")
favourite_teams = teams[teams["team_id"].isin(favourites.load())].sort_values("full_name")
if favourite_teams.empty:
    ui.html('<div class="empty">Select the star next to a team on the '
            '<a href="/teams" target="_self"><span class="tname tag">Teams page</span></a> to add it here.</div>')
else:
    cards = "".join(ui.team_card(t) for t in favourite_teams.to_dict("records"))
    ui.html(f'<div class="grid teams">{cards}</div>')

main, side = st.columns([2, 1], gap="medium")

with main:
    st.header("Today's games")
    todays = games[games["game_date"] == today]
    if todays.empty:
        ui.html(f'<div class="empty">No games on {ui.day_label(today)}.</div>')
    else:
        ui.game_grid(todays, teams)

    finals = games[games["final"]]
    if not finals.empty:
        latest = finals["game_date"].max()
        results = finals[finals["game_date"] == latest]
        st.header("Latest results")
        st.caption(ui.day_label(latest))
        ui.game_grid(results.head(RESULTS_SHOWN), teams)
        more = f"See all {len(results)} results" if len(results) > RESULTS_SHOWN else "See this day on the schedule"
        ui.html(f'<a href="/schedule?day={latest}" target="_self"><span class="tname tag">{more}</span></a>')

with side:
    st.header("Conference leaders")
    for conference in ("East", "West"):
        top = teams[teams["conference"] == conference].nsmallest(5, "seed")
        rows = "".join(
            ui.team_link(t, f'<div class="trow"><span class="muted num" style="width:1ch">{t["seed"]}</span>'
                            f'{ui.logo(t)}<span class="tname">{ui.text(t["name"])}</span>'
                            f'<span class="end">{ui.record(t)}</span></div>')
            for t in top.to_dict("records"))
        ui.html(f'<div class="card gap"><div class="meta">{conference}</div>{rows}</div>')

    st.header("Player leaders")
    minimum = data.default_min_games()
    for stat, label in {"PPG": "Points", "RPG": "Rebounds", "APG": "Assists"}.items():
        rows = "".join(
            ui.player_link(p["player_id"], f'<div class="trow">{ui.logo(teams.loc[p["team_id"]])}'
                                           f'<span class="tname">{ui.text(p["player_name"])}</span>'
                                           f'<span class="end">{p[stat]:.1f}</span></div>')
            for p in leaders(data.averages(), stat, minimum).head(3).to_dict("records"))
        ui.html(f'<div class="card gap"><div class="meta">{label} per game</div>{rows}</div>')
    st.caption(f"Players with at least {minimum} games.")
