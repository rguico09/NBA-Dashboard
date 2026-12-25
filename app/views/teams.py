import streamlit as st

import data
import favourites
from components import ui
from logic import DIVISIONS, HELP, STATS, teams_in

teams = data.teams()


def show_all():
    st.query_params.pop("group", None)


def choose_group(key):
    st.query_params["group"] = st.session_state[key]


def group_filter(group):
    """An All button and a menu per conference; nav.py also opens the menus on hover."""
    known = any(group == conference or group in divisions for conference, divisions in DIVISIONS.items())
    with st.container(key="team_filter", horizontal=True, gap="small"):
        st.button("All", key="group_all", type="secondary" if known else "primary", on_click=show_all)
        for conference, divisions in DIVISIONS.items():
            key = f"group_{conference}"
            chosen = group == conference or group in divisions
            st.menu_button(
                f"{conference} · {group}" if group in divisions else conference,
                [conference, *divisions], key=key, type="primary" if chosen else "secondary",
                format_func=lambda option: f"All {option} teams" if option in DIVISIONS else option,
                on_click=choose_group, args=(key,))


def show_grid():
    st.title("Teams")
    # The choice lives in the URL, so the back button and shared links keep it.
    group = st.query_params.get("group", "")
    group_filter(group)
    shown = teams_in(teams, group)
    with st.container(key="team_grid"):
        for team in shown.sort_values("full_name").to_dict("records"):
            with st.container(key=f"starred_{team['team_id']}"):
                ui.html(ui.team_card(team))
                favourites.star(team)


def show_team(team):
    ui.html('<a href="/teams" target="_self"><span class="tname tag">← All teams</span></a>')
    with st.container(key="starred_hero"):
        ui.html(f"""
            <div class="card hero" style="--team:{ui.accent(team)}">{ui.logo(team, 76)}
            <div><h1>{ui.text(team["full_name"])}</h1>
            <div class="num">{ui.record(team)} · No. {team["seed"]} in the {team["conference"]}</div>
            <div class="muted num">Home {team["home"]} · Road {team["road"]} · Last 10 {team["last_ten"]}
            · Streak {team["streak"]}</div></div></div>""")
        favourites.star(team)

    st.header("Next games")
    games = data.games()
    mine = (games["home_id"] == team["team_id"]) | (games["away_id"] == team["team_id"])
    upcoming = games[mine & (games["state"] == "pre") & (games["game_date"] >= data.today())].head(5)
    if upcoming.empty:
        ui.html('<div class="empty">No games scheduled.</div>')
    else:
        ui.game_grid(upcoming, teams, show_date=True)

    st.header("Roster and averages")
    st.caption("Select a player to open their page, or a column heading to sort.")
    rosters = data.table("rosters")
    roster = rosters[rosters["team_id"] == team["team_id"]].merge(
        data.averages().drop(columns=["team_id", "player_name"]), on="player_id", how="left"
    ).sort_values(["PPG", "name"], ascending=[False, True])
    roster = roster.rename(columns={
        "jersey": "No.", "name": "Player", "position": "Pos", "age": "Age", "height": "Height",
        "weight": "Weight", "experience": "Exp",
    })
    roster["Photo"] = roster["headshot"].map(lambda url: ui.headshot(url, 96))
    # Points, rebounds and assists sit next to the name so phones show them without scrolling.
    first = ["PPG", "RPG", "APG"]
    ui.player_table(
        roster,
        ["Photo", "Player", *first, "GP", *(s for s in STATS if s not in first),
         "No.", "Pos", "Age", "Height", "Weight", "Exp"],
        key=f"roster_{team['team_id']}", height="content", row_height=40,
        column_config={
            "Photo": st.column_config.ImageColumn("", width=48, pinned=True),
            "Player": st.column_config.TextColumn(pinned=True, width=140),
            "No.": st.column_config.TextColumn(width=45),
            "Pos": st.column_config.TextColumn(width=45),
            "GP": st.column_config.NumberColumn(format="%d", width=45, help=HELP["GP"]),
            "Age": st.column_config.NumberColumn(format="%d", width=45),
            "Height": st.column_config.TextColumn(width=65),
            "Weight": st.column_config.TextColumn(width=70),
            "Exp": st.column_config.NumberColumn(format="%d", width=40, help="Years in the NBA"),
            **ui.stat_columns(STATS),
        },
    )
    st.caption("Regular-season averages across all teams this season. “–” means no games played "
               "or no attempts.")


selected = st.query_params.get("team", "")
if selected.isdigit() and int(selected) in teams.index:
    show_team(teams.loc[int(selected)])
else:
    show_grid()
