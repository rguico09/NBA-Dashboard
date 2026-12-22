from datetime import datetime

import streamlit as st

import data
from components import ui

st.title("Injury Report")
teams = data.teams()
# The injury feed has no player ids, so match on team and name; unmatched names stay unlinked.
rosters = data.table("rosters").rename(columns={"name": "player_name"})
injuries = data.table("injuries").merge(
    rosters[["team_id", "player_name", "player_id"]], on=["team_id", "player_name"], how="left")

team_names = teams.sort_values("full_name")["full_name"]
choice = st.selectbox("Team", team_names, index=None, placeholder="All teams")
if choice:
    injuries = injuries[injuries["team_id"] == team_names[team_names == choice].index[0]]


def short_date(value):
    try:
        day = datetime.strptime(value or "", "%Y-%m-%d")
    except ValueError:
        return ""
    return f"{day:%b} {day.day}"


cards = ""
for team_id in team_names.index:
    group = injuries[injuries["team_id"] == team_id]
    if group.empty:
        continue
    team = teams.loc[team_id]
    lines = ""
    for p in group.to_dict("records"):
        back = short_date(p["return_date"])
        detail = " · ".join(x for x in (ui.text(p["injury"]), f"Expected back {back}" if back else "") if x)
        color = "var(--loss)" if p["status"] == "Out" else "var(--maple)"
        name = f'<span class="tname">{ui.text(p["player_name"])}</span>'
        if p["player_id"] == p["player_id"]:  # not NaN
            name = ui.player_link(p["player_id"], name)
        lines += (f'<div style="padding:.4rem 0;border-top:1px solid var(--line)"><div class="trow">'
                  f'{name}'
                  f'<span class="end" style="color:{color}">{ui.text(p["status"])}</span></div>'
                  f'<div class="muted" style="font-size:.9rem">{detail}</div></div>')
    cards += (f'<div class="card" style="break-inside:avoid;margin-bottom:.75rem">{ui.team_link(team, f"""<div class="trow" style="padding-bottom:.4rem">
              {ui.logo(team, 28)}<span class="tname">{ui.text(team["full_name"])}</span></div>""")}{lines}</div>')
if cards:
    ui.html(f'<div style="columns:300px;column-gap:.75rem">{cards}</div>')
else:
    ui.html('<div class="empty">No injuries reported.</div>')
