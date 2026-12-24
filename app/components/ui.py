"""Shared styling and HTML building blocks."""

from datetime import datetime
from html import escape

import pandas as pd
import streamlit as st

from logic import HELP

WIN_BADGE = '<span class="wbadge" title="Winner">W</span>'

CSS = """
<style>
:root { --card:#1d2227; --line:#30373e; --muted:#a3a9ae; --maple:#e0a45e; --win:#6fbf8b; --loss:#e58a7b; }
.block-container, .stMainBlockContainer { max-width:1440px; padding-top:4.75rem; }
.stMainBlockContainer h1 { padding-top:0; }
.nba a { color:inherit !important; text-decoration:none !important; }
.nba a:hover .tname, .nba a:focus-visible .tname { text-decoration:underline; text-underline-offset:3px; }
.nba img { object-fit:contain; flex:none; }
.nba .muted { color:var(--muted); }
.nba .num { font-variant-numeric:tabular-nums; }
.nba .empty { color:var(--muted); padding:.75rem 0; }
.grid { display:grid; gap:.75rem; grid-template-columns:repeat(auto-fill,minmax(250px,1fr)); }
.card { background:var(--card); border:1px solid var(--line); border-radius:6px; padding:.75rem .9rem; }
.trow { display:flex; align-items:center; gap:.55rem; line-height:1.9; min-width:0; }
.trow .tname { overflow:hidden; text-overflow:ellipsis; white-space:nowrap; font-weight:600; }
.trow .end { margin-left:auto; font-variant-numeric:tabular-nums; white-space:nowrap; }
.trow .score { font:600 1.35rem/1.4 'Barlow Condensed',sans-serif; }
.lost { color:var(--muted); }
.won .score { color:var(--win); }
.wbadge { flex:none; width:1.35rem; border-radius:4px; text-align:center; font-size:.8rem; font-weight:700; line-height:1.35rem;
  color:var(--win); background:color-mix(in srgb, var(--win) 20%, transparent); }
.meta { color:var(--muted); font-size:.85rem; display:flex; gap:.5rem; flex-wrap:wrap; margin-bottom:.3rem; }
.tag { color:var(--maple); font-weight:600; }
.team { border-left:4px solid var(--team); display:flex; align-items:center; gap:.75rem; }
.team > div { min-width:0; }
.team .tname { font-weight:600; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.hero { border-left:6px solid var(--team); overflow:hidden;
  background:linear-gradient(100deg, color-mix(in srgb, var(--team) 38%, var(--card)), var(--card) 75%); display:flex; gap:1.25rem; align-items:center; margin-bottom:1rem; }
.hero h1 { margin:0; padding:0; font-size:2.2rem; line-height:1.1; }
/* Favourite stars: each button sits in the corner of its card. The label stays for screen readers. */
.st-key-team_grid { display:grid; gap:.75rem; align-items:start; }
/* Wide enough for the longest team name on one line, so every team card is the same size. */
.st-key-team_grid, .grid.teams { grid-template-columns:repeat(auto-fill,minmax(min(100%,305px),1fr)); }
/* Streamlit pulls Markdown up by 1rem, which would close the gaps between rows. */
.st-key-team_grid [data-testid="stMarkdownContainer"] { margin-bottom:0; }
[class*="st-key-starred_"] { position:relative; }
[class*="st-key-starred_"] .team, [class*="st-key-starred_"] .hero { padding-right:3.25rem; }
[class*="st-key-fav_"] { position:absolute; top:0; right:.25rem; bottom:0; width:44px !important;
  display:flex; align-items:center; z-index:1; }
.st-key-starred_hero [class*="st-key-fav_"] { right:.5rem; }
[class*="st-key-fav_"] button { width:44px; min-height:44px; padding:0; background:none !important;
  border-color:transparent !important; color:var(--muted) !important; }
[class*="st-key-fav_"] button * { font-size:0 !important; }
[class*="st-key-fav_"] button::before { content:"☆"; font-size:1.5rem; line-height:1; }
[class*="st-key-fav_"] button[data-testid="stBaseButton-primary"]::before { content:"★"; }
[class*="st-key-fav_"] button[data-testid="stBaseButton-primary"],
[class*="st-key-fav_"] button:hover { color:var(--maple) !important; }
.result { display:block; border-radius:6px; }
.result:hover .card, .result:focus-visible .card { border-color:var(--maple); }
.nba a.result:hover .tname, .nba a.result:focus-visible .tname { text-decoration:none; }
.result .more { margin-left:auto; }
.result:hover .more, .result:focus-visible .more { color:var(--maple); }
/* Game details: a large card that leaves the page visible around it. */
[data-testid="stDialog"] > div:has(.scoreboard) { width:min(900px, 94vw); max-width:none; }
/* Only the details scroll, so the title and close button stay in view. */
[role="dialog"]:has(.scoreboard) { width:100%; max-height:82vh; }
[role="dialog"] > div:has(.scoreboard) { overflow-y:auto; min-height:0; }
.scoreboard, table.versus { margin-bottom:1rem !important; }
.scoreboard { display:grid; grid-template-columns:1fr 1fr; gap:.75rem; }
.scoreboard .side { display:flex; align-items:center; gap:.9rem; background:var(--card);
  border:1px solid var(--line); border-radius:6px; padding:.75rem .9rem; }
.scoreboard .side > div { min-width:0; }
.scoreboard .score { font:600 2.6rem/1 'Barlow Condensed',sans-serif; }
table.versus { width:100%; border-collapse:collapse; table-layout:fixed; margin:0; font-variant-numeric:tabular-nums; }
table.versus th, table.versus td { border:0; border-bottom:1px solid var(--line); padding:.4rem .5rem; text-align:center; }
table.versus tbody th { color:var(--muted); font-weight:500; }
table.versus thead .trow { justify-content:center; }
table.versus .better { color:var(--win); font-weight:700; }
table.versus .better .muted { font-weight:400; }
table.st tr.total td { font-weight:700; }
.dnp { font-size:.9rem; margin-top:.6rem; }
.scroll { overflow-x:auto; }
table.st { border-collapse:collapse; width:100%; font-variant-numeric:tabular-nums; margin:0; }
table.st th { color:var(--muted); font-weight:500; font-size:.85rem; text-align:right; }
table.st td { text-align:right; }
table.st th, table.st td { padding:.45rem .7rem; border:0; border-bottom:1px solid var(--line); white-space:nowrap; }
table.st .l { text-align:left; }
[title].help { text-decoration:underline dotted; text-underline-offset:4px; cursor:help; }
.shot { align-self:flex-end; margin:-.25rem 0 -.75rem; }
.tiles { display:grid; gap:.5rem; grid-template-columns:repeat(11,minmax(0,1fr)); margin-bottom:1rem; }
@media (max-width:1000px) { .tiles { grid-template-columns:repeat(auto-fill,minmax(90px,1fr)); } }
.tiles .card { padding:.75rem .25rem; }
.gap { margin-bottom:.75rem; }
.tiles .card { text-align:center; }
.tiles b { display:block; font:600 1.8rem/1.2 'Barlow Condensed',sans-serif; }
table.st td:first-child, table.st th:first-child { position:sticky; left:0; background:#14171b; }
table.st tr.playoff td:first-child { box-shadow:inset 3px 0 var(--win); }
table.st tr.playin td:first-child { box-shadow:inset 3px 0 var(--maple); }
.key { display:flex; gap:1.25rem; flex-wrap:wrap; color:var(--muted); font-size:.9rem; margin:.75rem 0; }
.key i { display:inline-block; width:3px; height:1em; margin-right:.5rem; vertical-align:-.15em; }
.short { display:none; }
@media (max-width:640px) {
  .block-container, .stMainBlockContainer { padding-left:1rem; padding-right:1rem; }
  .full { display:none; } .short { display:inline; }
  .scoreboard .side { gap:.6rem; padding:.6rem; } .scoreboard .side img { width:36px; height:36px; }
  .hero { gap:.8rem; } .hero h1 { font-size:1.7rem; }
  table.st th, table.st td { padding:.45rem .5rem; }
}
</style>
"""


def inject_css():
    st.markdown(CSS, unsafe_allow_html=True)


def html(markup):
    # Collapse newlines: Markdown would treat indented lines as code blocks.
    flat = " ".join(line.strip() for line in markup.splitlines())
    st.markdown(f'<div class="nba">{flat}</div>', unsafe_allow_html=True)


def text(value, fallback=""):
    return fallback if value is None or pd.isna(value) else escape(str(value))


def accent(team):
    """The team's color, or its alternate when the primary is too dark for the background."""
    for color in (team["color"], team["alt_color"]):
        if color and len(color) == 6:
            r, g, b = (int(color[i:i + 2], 16) for i in (0, 2, 4))
            if 0.299 * r + 0.587 * g + 0.114 * b > 45:
                return f"#{color}"
    return "#a3a9ae"


def logo(team, size=24):
    return f'<img src="{text(team["logo"])}" width="{size}" height="{size}" alt="">'


def team_link(team, inner):
    return f'<a href="/teams?team={int(team["team_id"])}" target="_self">{inner}</a>'


def team_card(team):
    return team_link(team, f'<div class="card team" style="--team:{accent(team)}">{logo(team, 44)}'
                           f'<div><div class="tname">{text(team["full_name"])}</div>'
                           f'<div class="muted num">{record(team)} · No. {team["seed"]} {team["conference"]}'
                           f'</div></div></div>')


def game_link(game, inner):
    """Opens the game's details over the current page, or over the schedule in a new tab."""
    href = f'/schedule?day={game["game_date"]}&amp;game={int(game["game_id"])}'
    return f'<a class="result" href="{href}" target="_self">{inner}</a>'


def player_link(player_id, inner):
    return f'<a href="/player?player={int(player_id)}" target="_self">{inner}</a>'


def headshot(url, width):
    """A resized headshot URL, or None when the player has no photo."""
    if url is None or pd.isna(url) or "espncdn.com/i/" not in url:
        return None
    path = url.split("espncdn.com", 1)[1]
    return f"https://a.espncdn.com/combiner/i?img={path}&w={width}&h={round(width * 0.727)}"


def helped(label, meaning):
    return f'<span class="help" title="{escape(meaning)}">{escape(label)}</span>'


def team_name(team):
    """Full name on wide screens, abbreviation on phones."""
    return (f'<span class="tname"><span class="full">{text(team["full_name"])}</span>'
            f'<span class="short">{text(team["abbreviation"])}</span></span>')


def record(team):
    return f'{int(team["wins"])}-{int(team["losses"])}'


def day_label(day, with_year=False):
    value = datetime.strptime(day, "%Y-%m-%d")
    return f"{value:%A, %B} {value.day}" + (f", {value.year}" if with_year else "")


def tipoff(game):
    value = datetime.fromisoformat(game["tipoff_et"])
    return f"{value.hour % 12 or 12}:{value:%M %p} ET"


def game_card(game, teams, show_date=False):
    final, pre = game["final"], game["state"] == "pre"
    if final:
        status = text(game["detail"])
    elif pre:
        status = tipoff(game)
    else:
        status = text(game["detail"])
    meta = [f"<span>{status}</span>"]
    if show_date:
        day = datetime.strptime(game["game_date"], "%Y-%m-%d")
        meta.insert(0, f"<span>{day:%a, %b} {day.day}</span>")
    if "Cup" in (game["note"] or ""):
        meta.append(f'<span class="tag">{text(game["note"])}</span>')

    rows = ""
    for side, other in (("away", "home"), ("home", "away")):
        team = teams.loc[game[f"{side}_id"]]
        if pre:
            end, result, badge = f'<span class="end muted">{record(team)}</span>', "", ""
        else:
            score = game[f"{side}_score"]
            end = f'<span class="end score">{"–" if pd.isna(score) else int(score)}</span>'
            won = final and score > game[f"{other}_score"]
            lost = final and score < game[f"{other}_score"]
            result = " won" if won else " lost" if lost else ""
            badge = WIN_BADGE if won else ""
        row = (f'<div class="trow{result}">{logo(team)}'
               f'<span class="tname">{text(team["name"])}</span>{badge}{end}</div>')
        # A finished game's whole card is one link, and links cannot be nested.
        rows += row if final else team_link(team, row)
    place = ""
    if pre:
        parts = [text(game["tv"]), text(game["venue"])]
        place = f'<div class="meta" style="margin:.3rem 0 0">{" · ".join(p for p in parts if p)}</div>'
    if final:
        meta.append('<span class="more">Box score ›</span>')
    card = f'<div class="card"><div class="meta">{"".join(meta)}</div>{rows}{place}</div>'
    return game_link(game, card) if final else card


def game_grid(games, teams, show_date=False):
    cards = "".join(game_card(g, teams, show_date) for g in games.to_dict("records"))
    html(f'<div class="grid">{cards}</div>')


def stat_columns(stats):
    """Column settings for st.dataframe: one decimal everywhere, meaning on hover."""
    return {s: st.column_config.NumberColumn(s, format="%.1f", width=58, help=HELP[s]) for s in stats}


def player_table(df, columns, column_config, key, **kwargs):
    """A sortable table that opens a player's page when any cell is selected."""
    event = st.dataframe(
        df[columns], hide_index=True, placeholder="–", key=key, on_select="rerun",
        selection_mode="single-cell", column_config=column_config, **kwargs)
    if event.selection.cells:
        row = event.selection.cells[0][0]
        st.switch_page("views/player.py", query_params={"player": str(int(df.iloc[row]["player_id"]))})
