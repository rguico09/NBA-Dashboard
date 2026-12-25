import streamlit as st

import data
import favourites
from components import refresh, ui
from logic import favourites_first, last_and_next, leaders

RESULTS_SHOWN = 6

teams, games, today = data.teams(), data.games(), data.today()

favourite_ids = favourites.load()

with st.container(horizontal=True, vertical_alignment="center", key="home_header"):
    st.title(f"NBA {data.season_label()}")
    updated = data.last_updated()
    st.caption(f"Updated {updated:%b} {updated.day}, {updated.hour % 12 or 12}:{updated:%M %p} ET", width="content")
    refresh_clicked = refresh.button(compact=True)
refresh.handle(refresh_clicked)

main, side = st.columns([2, 1], gap="medium")

with main:
    st.header("Favourite teams")
    favourite_teams = teams[teams["team_id"].isin(favourite_ids)].sort_values("full_name")
    if favourite_teams.empty:
        ui.html('<div class="empty">Select the star next to a team on the '
                '<a href="/teams" target="_self"><span class="tname tag">Teams page</span></a> to add it here.</div>')
    else:
        cards = "".join(ui.favourite_card(t, *last_and_next(games, t["team_id"], today), teams, today)
                        for t in favourite_teams.to_dict("records"))
        ui.html(f'<div class="grid">{cards}</div>')

    todays = games[games["game_date"] == today]
    upcoming = games[(games["state"] == "pre") & (games["game_date"] > today)]
    if not todays.empty:
        st.header("Today's games")
        ui.game_grid(todays, teams)
    elif not upcoming.empty:
        next_day = upcoming["game_date"].min()
        st.header("Next games")
        st.caption(f"No games today. Next up: {ui.day_label(next_day)}")
        ui.game_grid(upcoming[upcoming["game_date"] == next_day], teams)
    else:
        st.header("Today's games")
        ui.html(f'<div class="empty">No games on {ui.day_label(today)}.</div>')

    finals = games[games["final"]]
    if not finals.empty:
        latest = finals["game_date"].max()
        results = favourites_first(finals[finals["game_date"] == latest], favourite_ids)
        st.header("Latest results")
        st.caption(ui.day_label(latest))
        ui.game_grid(results.head(RESULTS_SHOWN), teams)
        more = f"See all {len(results)} results" if len(results) > RESULTS_SHOWN else "See this day on the schedule"
        ui.html(f'<div class="after"><a href="/schedule?day={latest}" target="_self">'
                f'<span class="tname tag">{more}</span></a></div>')

with side:
    st.header("Conference leaders")
    cards = ""
    for conference in ("East", "West"):
        top = teams[teams["conference"] == conference].nsmallest(5, "seed")
        rows = "".join(
            ui.team_link(t, f'<div class="trow"><span class="muted num" style="width:1ch">{t["seed"]}</span>'
                            f'{ui.logo(t)}<span class="tname">{ui.text(t["name"])}</span>'
                            f'<span class="end">{ui.record(t)}</span></div>')
            for t in top.to_dict("records"))
        cards += f'<div class="card"><div class="meta">{conference}</div>{rows}</div>'
    ui.html(f'<div class="stack">{cards}</div>')

    st.header("Player leaders")
    minimum = data.default_min_games()
    cards = ""
    for stat, label in {"PPG": "Points", "RPG": "Rebounds", "APG": "Assists"}.items():
        rows = "".join(
            ui.player_link(p["player_id"], f'<div class="trow">{ui.logo(teams.loc[p["team_id"]])}'
                                           f'<span class="tname">{ui.text(p["player_name"])}</span>'
                                           f'<span class="end">{p[stat]:.1f}</span></div>')
            for p in leaders(data.averages(), stat, minimum).head(3).to_dict("records"))
        cards += f'<div class="card"><div class="meta">{label} per game</div>{rows}</div>'
    ui.html(f'<div class="stack">{cards}<div class="meta">Players with at least {minimum} games.</div></div>')
