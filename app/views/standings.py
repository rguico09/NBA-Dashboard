import streamlit as st

import data
from components import ui

COLUMNS = [("W", "wins"), ("L", "losses"), ("PCT", "pct"), ("GB", "games_behind"), ("Home", "home"),
           ("Road", "road"), ("Conf", "conf_record"), ("L10", "last_ten"), ("Streak", "streak")]

MEANINGS = {
    "W": "Wins", "L": "Losses", "PCT": "Winning percentage", "GB": "Games behind first place",
    "Home": "Record at home", "Road": "Record on the road", "Conf": "Record against own conference",
    "L10": "Record in the last 10 games", "Streak": "Current winning (W) or losing (L) streak",
    "East/West": "Conference",
}


def standings_table(rows, league=False):
    # Games behind is measured within a conference, so the league view shows the conference instead.
    columns = [("East/West", "conference") if league and c[0] == "GB" else c for c in COLUMNS]
    head = "".join(f"<th>{ui.helped(label, MEANINGS[label])}</th>" for label, _ in columns)
    body = ""
    for rank, team in enumerate(rows, 1):
        place = rank if league else team["seed"]
        zone = "" if league else "playoff" if place <= 6 else "playin" if place <= 10 else ""
        cells = "".join(
            f'<td>{f"{team[key]:.3f}".lstrip("0") if key == "pct" else ui.text(team[key])}</td>'
            for _, key in columns)
        body += (f'<tr class="{zone}"><td class="l">' + ui.team_link(
            team, f'<div class="trow"><span class="muted" style="width:2ch;text-align:right">{place}</span>'
                  f'{ui.logo(team)}{ui.team_name(team)}</div>') + f"</td>{cells}</tr>")
    ui.html(f'<div class="scroll"><table class="st"><thead><tr><th class="l">Team</th>{head}</tr></thead>'
            f"<tbody>{body}</tbody></table></div>")


st.title("Standings")
teams = data.teams()
view = st.segmented_control("View", ["East", "West", "League"], default="East") or "East"
if view == "League":
    standings_table(teams.sort_values(["pct", "wins"], ascending=False).to_dict("records"), league=True)
else:
    standings_table(teams[teams["conference"] == view].sort_values("seed").to_dict("records"))
    ui.html('<div class="key"><span><i style="background:var(--win)"></i>Seeds 1–6: playoffs</span>'
            '<span><i style="background:var(--maple)"></i>Seeds 7–10: play-in</span></div>')
