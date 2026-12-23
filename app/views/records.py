from datetime import datetime

import pandas as pd
import streamlit as st

import data
from components import ui
from logic import award_counts, count_wins, match_player, season_name, titles_by_franchise, top_places

VIEWS = {"game": "Single game", "career": "Career", "team": "Team seasons", "awards": "Awards and titles"}
SIZES = {5: "Top 5", 10: "Top 10"}

# Award name in the history data: card title.
AWARDS = {
    "MVP": "MVP awards", "Finals MVP": "Finals MVP awards",
    "Defensive Player": "Defensive Player of the Year awards", "Sixth Man": "Sixth Man of the Year awards",
    "Points": "Scoring titles", "Rebounds": "Rebounding titles", "Assists": "Assists titles",
    "Coach": "Coach of the Year awards",
}

st.markdown("""
<style>
.records { display:grid; gap:.75rem; grid-template-columns:repeat(auto-fill,minmax(min(100%,360px),1fr));
  align-items:start; }
.records h3 { margin:0 0 .25rem; padding:0; font-size:1.3rem; }
.rec { display:flex; align-items:center; gap:.6rem; padding:.45rem 0; border-top:1px solid var(--line); }
.rec .place { width:1.4rem; flex:none; text-align:right; color:var(--muted); }
.rec .who { min-width:0; flex:1; line-height:1.35; }
.rec .who .tname { font-weight:600; }
.rec .who .muted { font-size:.85rem; }
.rec .big { font:600 1.5rem/1.2 'Barlow Condensed',sans-serif; white-space:nowrap; }
.rec.first .big { color:var(--maple); }
.tied { color:var(--muted); font-size:.85rem; padding-top:.45rem; border-top:1px solid var(--line); }
</style>""", unsafe_allow_html=True)

st.title("Records")
teams, rosters, records = data.teams(), data.table("rosters"), data.records()


def crest(team_id):
    return "" if pd.isna(team_id) else ui.logo(teams.loc[team_id], 28)


def player(name, season, active=True):
    """A player's name, linked when they are still playing."""
    label = f'<span class="tname">{ui.text(name)}</span>'
    player_id = match_player(name, season, rosters, data.current_season()) if active else None
    return label if player_id is None else ui.player_link(player_id, label)


def plain(name):
    return f'<span class="tname">{ui.text(name)}</span>'


def card(title, ranking, size, describe):
    """One ranking. `describe` turns a row into (logo, name, small print)."""
    shown, tied = top_places(ranking, size)
    body = ""
    for row in shown.to_dict("records"):
        image, name, note = describe(row)
        value = f'{int(row["value"]):,}' if str(row["value"]).isdigit() else ui.text(row["value"])
        body += (f'<div class="rec{" first" if row["rank"] == 1 else ""}"><span class="place num">{row["rank"]}</span>'
                 f'{image}<div class="who">{name}<div class="muted num">{note}</div></div>'
                 f'<span class="big num">{value}</span></div>')
    if tied:
        body += f'<div class="tied">{tied} more tied at No. {shown["rank"].iloc[-1]}</div>'
    return f'<div class="card"><h3>{ui.text(title)}</h3>{body}</div>'


def describe_game(row):
    day = datetime.strptime(row["date"], "%Y-%m-%d")
    note = f'{ui.text(row["team"])} v {ui.text(row["opponent"])}<br>{day:%b} {day.day}, {day.year}'
    return crest(row["team_id"]), player(row["name"], data.current_season(), row["active"]), note


def describe_career(row):
    return "", player(row["name"], data.current_season(), row["active"]), ui.text(row["detail"])


def describe_team(row):
    note = season_name(int(row["season"])) + (f' · {ui.text(row["detail"])}' if row["detail"] else "")
    return crest(row["team_id"]), plain(row["name"]), note


def seasons_won(row):
    return ", ".join(season_name(year) for year in row["seasons"])


def award_cards(size):
    awards, finals = data.history("awards"), data.history("finals")
    cards = ""
    for award, title in AWARDS.items():
        def describe(row, coach=award == "Coach"):
            name = plain(row["name"]) if coach else player(row["name"], row["seasons"][0])
            return "", name, seasons_won(row)
        cards += card(title, award_counts(awards, award), size, describe)

    cards += card("Championships by a head coach", count_wins(finals["champion_coach"], finals["season"]), size,
                  lambda row: ("", plain(row["name"]), seasons_won(row)))

    titles = titles_by_franchise(finals).rename(columns={"titles": "value"})
    titles = titles[titles["value"] > 1]
    titles["rank"] = titles["value"].rank(method="min", ascending=False).astype(int)

    def describe_franchise(row):
        team = teams.loc[row["team_id"]]
        return crest(row["team_id"]), ui.team_link(team, plain(team["full_name"])), f'{row["appearances"]} Finals'
    return cards + card("Championships by a team", titles, size, describe_franchise)


# The view is in the URL, so it can be linked to and survives a reload.
view = st.query_params.get("view", "game")
view = view if view in VIEWS else "game"
st.session_state.records_view = view


def change_view():
    st.query_params["view"] = st.session_state.records_view or view


with st.container(horizontal=True, horizontal_alignment="distribute"):
    st.segmented_control("Category", list(VIEWS), format_func=VIEWS.get, key="records_view", on_change=change_view)
    size = st.segmented_control("Show", list(SIZES), format_func=SIZES.get, default=5, key="records_size") or 5

if view == "awards":
    cards = award_cards(size)
else:
    describe = {"game": describe_game, "career": describe_career, "team": describe_team}[view]
    cards = "".join(card(record, rows, size, describe)
                    for record, rows in records[records["kind"] == view].groupby("record", sort=False))
ui.html(f'<div class="records">{cards}</div>')

as_of = datetime.strptime(records["as_of"].iloc[0], "%Y-%m-%d")
updated = f"{as_of:%B} {as_of.day}, {as_of.year}"
st.caption({
    "game": f"Regular season only, as of {updated}. Steals and blocks have been counted since 1973-74, "
            "and the three-point line arrived in 1979-80.",
    "career": f"Regular-season totals as of {updated}. Steals and blocks have been counted since 1973-74, "
              "and the three-point line arrived in 1979-80.",
    "team": "Ranked by regular-season winning percentage, because seasons have had different lengths. "
            "The current season is not included.",
    "awards": "Only repeat winners are listed. Before 1969-70, scoring, rebounding and assists titles were decided "
              "by season totals. Titles won before a team moved or changed names count toward today’s team.",
}[view] + " Source: Wikipedia.")
