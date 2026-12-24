"""The game details dialog: final score, team stats and box scores."""

from datetime import datetime

import pandas as pd
import streamlit as st

import data
from components import ui
from logic import SHOOTING, box_score, team_totals

# Label, column in the team totals, and whether the higher number is the better one.
TEAM_STATS = [
    ("FG%", "FG%", True), ("3P%", "3P%", True), ("FT%", "FT%", True),
    ("Rebounds", "rebounds", True), ("Assists", "assists", True), ("Steals", "steals", True),
    ("Blocks", "blocks", True), ("Turnovers", "turnovers", False),
]
COLUMNS = [
    ("MIN", "minutes", "Minutes"), ("PTS", "points", "Points"), ("REB", "rebounds", "Rebounds"),
    ("AST", "assists", "Assists"), ("STL", "steals", "Steals"), ("BLK", "blocks", "Blocks"),
    ("TO", "turnovers", "Turnovers"),
]
SHOTS = [("FG", "fgm", "fga", "Field goals made-attempted"),
         ("3P", "fg3m", "fg3a", "Three-pointers made-attempted"),
         ("FT", "ftm", "fta", "Free throws made-attempted")]


def open_if_requested(game_id):
    """Open the dialog for a finished game; ignore ids that are missing or not final."""
    if not str(game_id or "").isdigit():
        return
    games = data.games()
    match = games[(games["game_id"] == int(game_id)) & games["final"]]
    if match.empty:
        return
    game, teams = match.iloc[0], data.teams()
    away, home = teams.loc[game["away_id"]], teams.loc[game["home_id"]]
    st.dialog(f"{away['name']} at {home['name']}", width="large")(_show)(game, away, home)


def _show(game, away, home):
    ui.html(_scoreboard(game, away, home))
    lines = box_score(data.table("player_games"), game["game_id"])
    if not {away["team_id"], home["team_id"]} <= set(lines["team_id"]):
        ui.html('<div class="empty">The box score for this game has not been downloaded yet. '
                "Select “Refresh data” on the Home page to get it.</div>")
        return

    st.subheader("Team stats")
    totals = {t["team_id"]: team_totals(lines[lines["team_id"] == t["team_id"]]) for t in (away, home)}
    ui.html(_comparison(away, home, totals))

    st.subheader("Box score")
    for tab, team in zip(st.tabs([away["full_name"], home["full_name"]]), (away, home)):
        with tab:
            ui.html(_box_table(lines[lines["team_id"] == team["team_id"]], totals[team["team_id"]]))
    st.caption("Team totals add up the players' numbers, so rebounds and turnovers "
               "credited to the whole team are not included.")


def _scoreboard(game, away, home):
    day = datetime.strptime(game["game_date"], "%Y-%m-%d")
    facts = [ui.text(game["detail"]), f"{day:%a, %b} {day.day}, {day.year}",
             ", ".join(p for p in (ui.text(game["venue"]), ui.text(game["city"])) if p), ui.text(game["note"])]
    sides = ""
    for team, score, other in ((away, game["away_score"], game["home_score"]),
                               (home, game["home_score"], game["away_score"])):
        won = score > other
        sides += ui.team_link(team, (
            f'<div class="side {"won" if won else "lost"}">{ui.logo(team, 52)}<div>'
            f'<div class="trow">{ui.team_name(team)}{ui.WIN_BADGE if won else ""}</div>'
            f'<div class="score">{int(score)}</div></div></div>'))
    return (f'<div class="meta">{" · ".join(f for f in facts if f)}</div>'
            f'<div class="scoreboard">{sides}</div>')


def _comparison(away, home, totals):
    rows = ""
    for label, column, higher in TEAM_STATS:
        values = [totals[t["team_id"]][column] for t in (away, home)]
        best = max(values) if higher else min(values)
        cells = []
        for team, value in zip((away, home), values):
            shown = "–" if pd.isna(value) else f"{value:.1f}%" if column in SHOOTING else f"{value:.0f}"
            if column in SHOOTING and not pd.isna(value):
                made, attempted = (totals[team["team_id"]][c] for c in SHOOTING[column])
                shown += f' <span class="muted">{made:.0f}-{attempted:.0f}</span>'
            better = values[0] != values[1] and value == best
            cells.append(f'<td{" class=better" if better else ""}>{shown}</td>')
        rows += f'<tr>{cells[0]}<th scope="row">{label}</th>{cells[1]}</tr>'
    heads = [f'<th scope="col"><span class="trow">{ui.logo(t)}{ui.text(t["abbreviation"])}</span></th>'
             for t in (away, home)]
    return (f'<table class="versus"><thead><tr>{heads[0]}<td></td>{heads[1]}</tr></thead>'
            f"<tbody>{rows}</tbody></table>")


def _box_table(lines, totals):
    def cells(row):
        counts = [f'<td>{row[column]:.0f}</td>' for _, column, _ in COLUMNS]
        shots = [f'<td>{row[made]:.0f}-{row[attempted]:.0f}</td>' for _, made, attempted, _ in SHOTS]
        # Shots go right after minutes and points.
        return "".join(counts[:2] + shots + counts[2:])

    labels = [(label, meaning) for label, _, meaning in COLUMNS]
    labels[2:2] = [(label, meaning) for label, _, _, meaning in SHOTS]
    heads = "".join(f"<th>{ui.helped(label, meaning)}</th>" for label, meaning in labels)
    played = lines[lines["minutes"].notna()]
    rows = "".join(
        f'<tr><td class="l">{ui.player_link(p["player_id"], f"""<span class="tname">{ui.text(p["player_name"])}</span>""")}'
        f"</td>{cells(p)}</tr>" for p in played.to_dict("records"))
    absent = ", ".join(ui.text(n) for n in lines.loc[lines["minutes"].isna(), "player_name"])
    absent = f'<div class="muted dnp">Did not play: {absent}</div>' if absent else ""
    return (f'<div class="scroll"><table class="st"><thead><tr><th class="l">Player</th>{heads}</tr></thead>'
            f'<tbody>{rows}<tr class="total"><td class="l">Total</td>{cells(totals)}</tr></tbody></table></div>{absent}')
