from datetime import date

import streamlit as st

import data
from components import ui

DAYS_PER_PAGE = 7

st.title("Schedule")
teams, games, today = data.teams(), data.games(), data.today()
first_day, last_day = games["game_date"].min(), games["game_date"].max()

left, right = st.columns(2)
view = left.segmented_control("View", ["By day", "Upcoming", "Completed"], default="By day") or "By day"
names = teams.sort_values("full_name")["full_name"]
team = right.selectbox("Team", names, index=None, placeholder="All teams")
if team:
    team_id = names[names == team].index[0]
    games = games[(games["home_id"] == team_id) | (games["away_id"] == team_id)]


def go_to(day):
    st.session_state.schedule_day = date.fromisoformat(day)


def show_day():
    if "schedule_day" not in st.session_state:
        wanted = st.query_params.get("day", today)
        try:
            date.fromisoformat(wanted)
        except ValueError:
            wanted = today
        go_to(min(max(wanted, first_day), last_day))
    current = (st.session_state.schedule_day or date.fromisoformat(today)).isoformat()

    # The arrows jump between days that have games, so off days are skipped.
    days = sorted(games["game_date"].unique())
    earlier = [d for d in days if d < current]
    later = [d for d in days if d > current]
    with st.container(horizontal=True, vertical_alignment="bottom"):
        st.button("Previous", icon=":material/chevron_left:", disabled=not earlier,
                  on_click=go_to, args=(earlier[-1] if earlier else current,))
        st.button("Next", icon=":material/chevron_right:", icon_position="right", disabled=not later,
                  on_click=go_to, args=(later[0] if later else current,))
        st.date_input("Date", key="schedule_day", min_value=first_day, max_value=last_day,
                      format="MM/DD/YYYY", width=170)
        if current != today and first_day <= today <= last_day:
            st.button("Today", on_click=go_to, args=(today,))

    st.subheader(ui.day_label(current, with_year=True))
    shown = games[games["game_date"] == current]
    if shown.empty:
        ui.html(f'<div class="empty">No {ui.text(team) + " " if team else ""}games on this day. '
                "Use the arrows to jump to the next one.</div>")
    else:
        ui.game_grid(shown, teams)


def show_more():
    st.session_state.schedule_limit += DAYS_PER_PAGE


def show_list():
    if view == "Upcoming":
        listed = games[~games["final"] & (games["game_date"] >= today)]
    else:
        listed = games[games["final"]]
    days = sorted(listed["game_date"].unique(), reverse=view == "Completed")

    # Start again from the first page whenever a filter changes.
    if st.session_state.get("schedule_filters") != (view, team):
        st.session_state.schedule_filters = (view, team)
        st.session_state.schedule_limit = DAYS_PER_PAGE
    limit = st.session_state.schedule_limit

    if not days:
        ui.html(f'<div class="empty">No {view.lower()} games.</div>')
    for day in days[:limit]:
        st.subheader(ui.day_label(day, with_year=True))
        ui.game_grid(listed[listed["game_date"] == day], teams)
    if len(days) > limit:
        st.button("Show more days", on_click=show_more)


if view == "By day":
    show_day()
else:
    show_list()
