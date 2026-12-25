import altair as alt
import pandas as pd
import streamlit as st

import data
from components import shot_chart, ui
from logic import HELP, STATS, game_log

RECENT = 10

teams, averages, rosters = data.teams(), data.averages(), data.table("rosters")
requested = st.query_params.get("player", "")
player_id = int(requested) if requested.isdigit() else -1
stats = averages[averages["player_id"] == player_id]
bio = rosters[rosters["player_id"] == player_id]

if stats.empty and bio.empty:
    st.title("Player not found")
    ui.html('<a href="/leaders" target="_self"><span class="tname tag">Browse league leaders</span></a>')
    st.stop()

stats = None if stats.empty else stats.iloc[0]
bio = None if bio.empty else bio.iloc[0]
name = bio["name"] if bio is not None else stats["player_name"]
team = teams.loc[int(bio["team_id"] if bio is not None else stats["team_id"])]

photo, facts = "", ["Not on a current roster"]
if bio is not None:
    url = ui.headshot(bio["headshot"], 300)
    photo = f'<img class="shot" src="{ui.text(url)}" width="150" height="109" alt="">' if url else ""
    years = bio["experience"]
    facts = [
        f'No. {ui.text(bio["jersey"])}' if ui.text(bio["jersey"]) else "", ui.text(bio["position"]),
        ui.text(bio["height"]), ui.text(bio["weight"]),
        "" if pd.isna(bio["age"]) else f'Age {int(bio["age"])}',
        "" if pd.isna(years) else "Rookie" if years == 0 else f"{int(years)} years in the NBA",
    ]
ui.html(f"""
    <div class="card hero" style="--team:{ui.accent(team)}">{photo}
    <div><h1>{ui.text(name)}</h1>
    {ui.team_link(team, f'<div class="trow">{ui.logo(team)}<span class="tname">{ui.text(team["full_name"])}</span></div>')}
    <div class="muted num">{" · ".join(f for f in facts if f)}</div></div></div>""")

if stats is None:
    ui.html(f'<div class="empty">{ui.text(name)} has not played this season.</div>')
    st.stop()

st.header(f"{data.season_label()} averages")
tiles = f'<div class="card"><b>{int(stats["GP"])}</b><span class="muted">{ui.helped("GP", HELP["GP"])}</span></div>'
for stat in STATS:
    value = "–" if pd.isna(stats[stat]) else f"{stats[stat]:.1f}"
    tiles += f'<div class="card"><b>{value}</b><span class="muted">{ui.helped(stat, HELP[stat])}</span></div>'
ui.html(f'<div class="tiles">{tiles}</div>')

log = game_log(data.table("player_games"), data.games(), player_id)

st.header("Points by game")
trend = log[log["counts"]].iloc[::-1].copy()
trend["Date"] = pd.to_datetime(trend["tipoff_et"]).dt.strftime("%b %-d")
trend["Game"] = range(1, len(trend) + 1)
trend["Opponent"] = [
    ("vs " if g["home"] else "at ") + teams.loc[g["opponent_id"], "abbreviation"]
    for g in trend.to_dict("records")]
band = min(0.7, 0.022 * len(trend))  # keeps bars thin when there are only a few games
bars = alt.Chart(trend).mark_bar(
    color="#c98a43", cornerRadiusTopLeft=4, cornerRadiusTopRight=4, width={"band": band}
).encode(
    x=alt.X("Game:O", title="Game of the season for this player",
            axis=alt.Axis(labelAngle=0, labelOverlap=True, ticks=False, domainColor="#59636c")),
    y=alt.Y("points:Q", title="Points", axis=alt.Axis(gridColor="#30373e", domain=False, ticks=False, tickCount=5, tickMinStep=1)),
    tooltip=["Date", "Opponent", alt.Tooltip("points:Q", title="Points"),
             alt.Tooltip("minutes:Q", title="Minutes", format=".0f")],
)
mean = pd.DataFrame({"y": [stats["PPG"]]})
rule = alt.Chart(mean).mark_rule(color="#eceae4", strokeWidth=2, strokeDash=[5, 4]).encode(y="y:Q")
st.altair_chart((bars + rule).properties(height=260), width="stretch")
st.caption(f"The dashed line is the season average, {stats['PPG']:.1f} points.")

st.header("Shot chart")
shot_chart.show(data.shots().query("player_id == @player_id"), data.league_zones(), name)

st.header("Game log")
show_all = len(log) > RECENT and st.toggle(f"Show all {len(log)} games")
shown = log if show_all else log.head(RECENT)
body = ""
for g in shown.to_dict("records"):
    opponent = teams.loc[g["opponent_id"]]
    day = pd.Timestamp(g["tipoff_et"])
    result = "W" if g["won"] else "L"
    cup = "" if g["counts"] else ' <span class="tag">Cup final*</span>'
    cells = "".join(f"<td>{int(g[c])}</td>" for c in (
        "minutes", "points", "rebounds", "assists", "steals", "blocks", "turnovers"))
    cells += "".join(f'<td>{int(g[m])}-{int(g[a])}</td>' for m, a in (("fgm", "fga"), ("fg3m", "fg3a"), ("ftm", "fta")))
    matchup = ui.team_link(opponent, f'<div class="trow">{"vs" if g["home"] else "at"} {ui.logo(opponent, 20)}'
                                     f'<span class="tname">{ui.text(opponent["abbreviation"])}</span></div>')
    body += (f'<tr><td class="l">{day:%b} {day.day}{cup}</td><td class="l">{matchup}</td>'
             f'<td class="l"><span style="color:var(--{"win" if g["won"] else "loss"})">{result}</span> '
             f'{int(g["team_score"])}-{int(g["opponent_score"])}</td>{cells}</tr>')
HEADINGS = [("MIN", "Minutes"), ("PTS", "Points"), ("REB", "Rebounds"), ("AST", "Assists"), ("STL", "Steals"),
            ("BLK", "Blocks"), ("TO", "Turnovers"), ("FG", "Field goals made-attempted"),
            ("3P", "Three-pointers made-attempted"), ("FT", "Free throws made-attempted")]
head = "".join(f"<th>{ui.helped(label, meaning)}</th>" for label, meaning in HEADINGS)
ui.html(f'<div class="scroll"><table class="st"><thead><tr><th class="l">Date</th><th class="l">Opponent</th>'
        f'<th class="l">Result</th>{head}</tr></thead><tbody>{body}</tbody></table></div>')
if not shown["counts"].all():
    st.caption("*The NBA Cup final does not count toward season averages.")
