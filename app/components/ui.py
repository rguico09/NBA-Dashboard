"""Shared styling and HTML building blocks."""

from datetime import datetime
from html import escape
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

from data import EASTERN
from logic import HELP, is_neutral, win_chance

UK = ZoneInfo("Europe/London")
WIN_BADGE = '<span class="wbadge" title="Winner">W</span>'

CSS = """
<style>
:root { --card:#1d2227; --line:#30373e; --muted:#a3a9ae; --maple:#e0a45e; --win:#6fbf8b; --loss:#e58a7b; }
.block-container, .stMainBlockContainer { max-width:1440px; padding-top:4.75rem; }
.stMainBlockContainer h1 { padding-top:0; }
/* Line the navbar up with the page below it: the same centred width and 5rem side padding. */
@media (min-width:calc(736px + 8rem)) { /* where Streamlit adds that padding */
  [data-testid="stToolbar"] { box-sizing:border-box; padding-left:calc(max(0px, (100vw - 1440px) / 2) + 3.5rem) !important;
    padding-right:calc(max(0px, (100vw - 1440px) / 2) + 3.5rem) !important; }
}
/* Home: one gap between sections, and a smaller one between a heading and its content. */
.stMainBlockContainer:has(.st-key-home_header) h2 { padding:2.25rem 0 .75rem; line-height:1.1; }
.stMainBlockContainer:has(.st-key-home_header) [data-testid="stColumn"] > div > :first-child h2 { padding-top:1rem; }
.st-key-home_header h1 { padding-bottom:0; }
/* The refresh button shows only its icon. The label stays for screen readers. */
.st-key-refresh_compact button { width:44px; min-height:44px; padding:0; }
.st-key-refresh_compact button [data-testid="stMarkdownContainer"] { position:absolute; width:1px; height:1px;
  overflow:hidden; clip-path:inset(50%); }
.stack { display:grid; gap:.75rem; grid-template-columns:minmax(0,1fr); }
.nba .after { margin-top:.75rem; }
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
/* Win chance: a pill where the score will go. Maple marks the favourite, as green means an actual win. */
.trow .chance { display:inline-block; min-width:3rem; margin-left:.6rem; border-radius:4px; text-align:center;
  font:600 1.2rem/1.6rem 'Barlow Condensed',sans-serif; background:var(--line); }
.trow .chance.favoured { color:var(--maple); background:color-mix(in srgb, var(--maple) 20%, transparent); }
.lost { color:var(--muted); }
.won .score { color:var(--win); }
.wbadge { flex:none; width:1.35rem; border-radius:4px; text-align:center; font-size:.8rem; font-weight:700; line-height:1.35rem;
  color:var(--win); background:color-mix(in srgb, var(--win) 20%, transparent); }
.meta { color:var(--muted); font-size:.85rem; display:flex; gap:.5rem; flex-wrap:wrap; margin-bottom:.3rem; }
.tag { color:var(--maple); font-weight:600; }
.team { border-left:4px solid var(--team); display:flex; align-items:center; gap:.75rem; }
.team > div { min-width:0; }
.team .tname { font-weight:600; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.team:has(.details) { flex-wrap:wrap; }
.team:has(.details) > div:not(.details) { flex:1 1 0; }
.team .details { flex:0 0 100%; display:grid; grid-template-columns:auto 1fr; gap:.15rem .75rem;
  border-top:1px solid var(--line); padding-top:.6rem; font-size:.9rem; }
.details .win { color:var(--win); } .details .loss { color:var(--loss); }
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


def team_card(team, details=""):
    return team_link(team, f'<div class="card team" style="--team:{accent(team)}">{logo(team, 44)}'
                           f'<div><div class="tname">{text(team["full_name"])}</div>'
                           f'<div class="muted num">{record(team)} · No. {team["seed"]} {team["conference"]}'
                           f'</div></div>{details}</div>')


def favourite_card(team, last, coming, teams, today):
    """A team card with its streak, latest result and next game."""
    def opponent(game):
        home = game["home_id"] == team["team_id"]
        other = teams.loc[game["away_id"] if home else game["home_id"]]
        return f'{"vs" if home else "at"} {text(other["abbreviation"])}'

    result = "No games yet"
    if last is not None:
        mine, theirs = last["home_score"], last["away_score"]
        if last["away_id"] == team["team_id"]:
            mine, theirs = theirs, mine
        won = mine > theirs
        result = (f'<b class="{"win" if won else "loss"}">{"Won" if won else "Lost"}</b> '
                  f'{int(mine)}–{int(theirs)} {opponent(last)}')

    label, upcoming = "Next", "None scheduled"
    if coming is not None and coming["state"] == "in":
        label, upcoming = "Live", f'{opponent(coming)} · {text(coming["detail"])}'
    elif coming is not None:
        day = "Today" if coming["game_date"] == today else short_day(coming["game_date"], weekday=False)
        upcoming = f"{opponent(coming)} · {day}, {tipoff(coming)}"

    rows = (("Streak", text(team["streak"], "–")), ("Last", result), (label, upcoming))
    details = "".join(f'<span class="muted">{name}</span><span>{value}</span>' for name, value in rows)
    return team_card(team, f'<div class="details num">{details}</div>')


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


def short_day(day, weekday=True):
    value = datetime.strptime(day, "%Y-%m-%d")
    return (f"{value:%a}, " if weekday else "") + f"{value:%b} {value.day}"


def clock_times(moment):
    """An aware datetime as "7:30 PM ET (12:30 AM UK)"."""
    et, uk = (moment.astimezone(zone) for zone in (EASTERN, UK))
    return f"{et.hour % 12 or 12}:{et:%M %p} ET ({uk.hour % 12 or 12}:{uk:%M %p} UK)"


def tipoff(game):
    return clock_times(datetime.fromisoformat(game["tipoff_et"]).replace(tzinfo=EASTERN))


def game_card(game, teams, show_date=False, show_chance=False):
    final, pre = game["final"], game["state"] == "pre"
    if final:
        status = text(game["detail"])
    elif pre:
        status = tipoff(game)
    else:
        status = text(game["detail"])
    meta = [f"<span>{status}</span>"]
    if show_date:
        meta.insert(0, f'<span>{short_day(game["game_date"])}</span>')
    if "Cup" in (game["note"] or ""):
        meta.append(f'<span class="tag">{text(game["note"])}</span>')

    chances = {}
    if pre and show_chance:
        home = win_chance(teams.loc[game["home_id"]], teams.loc[game["away_id"]], is_neutral(game["note"]))
        chances = {"home": home, "away": 100 - home}

    rows = ""
    for side, other in (("away", "home"), ("home", "away")):
        team = teams.loc[game[f"{side}_id"]]
        if pre:
            chance = ""
            if chances:
                favoured = " favoured" if chances[side] > 50 else ""
                chance = (f'<span class="chance{favoured}" title="Estimated chance to win">'
                          f'{chances[side]}%</span>')
            end, result, badge = f'<span class="end muted">{record(team)}{chance}</span>', "", ""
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


def game_grid(games, teams, show_date=False, show_chance=False):
    cards = "".join(game_card(g, teams, show_date, show_chance) for g in games.to_dict("records"))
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
