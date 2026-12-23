import pandas as pd
import streamlit as st

import data
from components import ui
from logic import match_player, season_name, titles_by_franchise

VIEWS = {"season": "By season", "champions": "All champions", "titles": "Titles by team"}

AWARDS = {
    "MVP": "Most Valuable Player", "Finals MVP": "Finals MVP", "Defensive Player": "Defensive Player of the Year",
    "Rookie": "Rookie of the Year", "Sixth Man": "Sixth Man of the Year", "Most Improved": "Most Improved Player",
    "Clutch Player": "Clutch Player of the Year", "Coach": "Coach of the Year",
}
LEADERS = {"Points": "Points", "Rebounds": "Rebounds", "Assists": "Assists"}

# What made a season unusual, for reading its results in context.
NOTES = {
    1947: "The league’s first season, played as the Basketball Association of America (BAA).",
    1950: "First season as the NBA, after the BAA merged with the National Basketball League.",
    1955: "The 24-second shot clock was introduced.",
    1977: "Four ABA teams joined: the Nuggets, Pacers, Nets and Spurs.",
    1980: "The three-point line was introduced.",
    1999: "A lockout shortened the season to 50 games.",
    2012: "A lockout shortened the season to 66 games.",
    2020: "The season paused in March for COVID-19 and finished in a bubble at Walt Disney World.",
    2021: "The season was shortened to 72 games because of COVID-19.",
    2024: "First season of the in-season tournament, now the NBA Cup.",
}

st.markdown("""
<style>
.hero.champ { flex-wrap:wrap; }
.hero.champ .final { margin-left:auto; text-align:right; }
.hero.champ .final b { display:block; font:600 2.6rem/1.1 'Barlow Condensed',sans-serif; }
@media (max-width:640px) { .hero.champ .final { margin-left:0; text-align:left; width:100%; } }
.years { display:flex; flex-wrap:wrap; gap:.1rem .7rem; white-space:normal; min-width:220px; }
</style>""", unsafe_allow_html=True)

st.title("History")
teams, rosters = data.teams(), data.table("rosters")
finals, awards = data.history("finals"), data.history("awards")
seasons = finals["season"].tolist()[::-1]


def crest(team_id, size=24):
    return "" if pd.isna(team_id) else ui.logo(teams.loc[team_id], size)


def color(team_id):
    return "#a3a9ae" if pd.isna(team_id) else ui.accent(teams.loc[team_id])


def season_link(season, inner):
    return f'<a href="/history?season={season}" target="_self"><span class="tname num">{inner}</span></a>'


def person(name, season):
    """A winner's name, linked when they are still playing."""
    label = f'<span class="tname">{ui.text(name)}</span>'
    player_id = match_player(name, season, rosters, data.current_season())
    return label if player_id is None else ui.player_link(player_id, label)


def winner_cards(labels, season):
    cards = ""
    for award, title in labels.items():
        winners = awards[(awards["season"] == season) & (awards["award"] == award)]
        if winners.empty:
            continue
        body = ""
        for row in winners.to_dict("records"):
            name = row["winner"]
            linked = f'<span class="tname">{ui.text(name)}</span>' if award == "Coach" else person(name, season)
            detail = f'<div class="muted num">{ui.text(row["detail"])}</div>' if row["detail"] else ""
            body += (f'<div class="trow">{crest(row["team_id"])}{linked}</div>'
                     f'<div class="muted">{ui.text(row["team"])}</div>{detail}')
        shared = " (shared)" if len(winners) > 1 else ""
        cards += f'<div class="card"><div class="meta"><span class="tag">{title}{shared}</span></div>{body}</div>'
    if cards:
        ui.html(f'<div class="grid gap">{cards}</div>')
    else:
        ui.html('<div class="empty">None of these awards existed yet.</div>')


def show_season(season):
    final = finals[finals["season"] == season].iloc[0]
    # Counted by franchise, so the Lakers’ Minneapolis titles are included.
    same = (finals["champion"] == final["champion"] if pd.isna(final["champion_id"])
            else (finals["champion_id"] == final["champion_id"]).fillna(False))
    number = int((same & (finals["season"] <= season)).sum())
    title = "First title in franchise history" if number == 1 else f"Franchise title No. {number}"
    note = f'<div class="muted">{ui.text(NOTES[season])}</div>' if season in NOTES else ""
    ui.html(f"""
        <div class="card hero champ" style="--team:{color(final["champion_id"])}">{crest(final["champion_id"], 76)}
        <div><div class="tag">{season_name(season)} champions</div><h1>{ui.text(final["champion"])}</h1>
        <div>{title} · No. {final["champion_seed"]} seed · Coach {ui.text(final["champion_coach"])}</div>{note}</div>
        <div class="final"><b class="num">{final["wins"]}–{final["losses"]}</b>
        <div>over the {ui.text(final["runner_up"])}</div>
        <div class="muted">No. {final["runner_up_seed"]} seed · Coach {ui.text(final["runner_up_coach"])}</div>
        </div></div>""")

    st.header("Awards")
    winner_cards(AWARDS, season)
    st.header("Statistical leaders")
    winner_cards(LEADERS, season)
    if season < 1970:
        st.caption("Before 1969-70, leaders were decided by season totals, not per-game averages.")


def show_champions():
    st.caption("Select a season to see its awards and leaders.")
    named = {award: awards[awards["award"] == award].set_index("season")["winner"]
             for award in ("Finals MVP", "MVP")}
    body = ""
    for row in finals.sort_values("season", ascending=False).to_dict("records"):
        season = row["season"]
        people = "".join(
            f'<td class="l">{person(named[a][season], season) if season in named[a] else "–"}</td>' for a in named)
        body += (f'<tr><td class="l">{season_link(season, season_name(season))}</td>'
                 f'<td class="l"><div class="trow">{crest(row["champion_id"])}'
                 f'<span class="tname">{ui.text(row["champion"])}</span></div></td>'
                 f'<td>{row["wins"]}–{row["losses"]}</td><td class="l">{ui.text(row["runner_up"])}</td>{people}</tr>')
    ui.html('<div class="scroll"><table class="st"><thead><tr><th class="l">Season</th><th class="l">Champion</th>'
            '<th>Finals</th><th class="l">Runner-up</th><th class="l">Finals MVP</th><th class="l">MVP</th></tr>'
            f"</thead><tbody>{body}</tbody></table></div>")


def show_titles():
    table = titles_by_franchise(finals)
    body = ""
    for row in table[table["titles"] > 0].to_dict("records"):
        name = row["name"] if pd.isna(row["team_id"]) else teams.loc[row["team_id"], "full_name"]
        cell = f'<div class="trow">{crest(row["team_id"])}<span class="tname">{ui.text(name)}</span></div>'
        if not pd.isna(row["team_id"]):
            cell = ui.team_link(teams.loc[row["team_id"]], cell)
        years = "".join(season_link(year, year) for year in reversed(row["years_won"]))
        body += (f'<tr><td class="l">{cell}</td><td>{row["titles"]}</td><td>{row["appearances"]}</td>'
                 f'<td class="l"><div class="years">{years}</div></td></tr>')
    ui.html('<div class="scroll"><table class="st"><thead><tr><th class="l">Team</th><th>Titles</th>'
            f'<th>Finals</th><th class="l">Years won</th></tr></thead><tbody>{body}</tbody></table></div>')
    waiting = sorted(set(teams.index) - set(table.loc[table["titles"] > 0, "team_id"].dropna()),
                     key=lambda i: teams.loc[i, "full_name"])
    names = ", ".join(teams.loc[i, "full_name"] for i in waiting)
    st.caption(f"Titles won before a team moved or changed names count toward today’s team. "
               f"Still waiting for a first title: {names}.")


# The URL decides what is shown, so season links and the back button work.
requested = st.query_params.get("season", "")
season = int(requested) if requested.isdigit() and int(requested) in seasons else seasons[0]
view = st.query_params.get("view", "season")
view = view if view in VIEWS else "season"
st.session_state.history_view, st.session_state.history_season = view, season


def change_view():
    chosen = st.session_state.history_view or view
    st.query_params.from_dict({"season": str(season)} if chosen == "season"
                              else {"view": chosen, "season": str(season)})


def go_to(year=None):
    st.query_params.from_dict({"season": str(year or st.session_state.history_season)})


st.segmented_control("View", list(VIEWS), format_func=VIEWS.get, key="history_view", on_change=change_view)
if view == "season":
    with st.container(horizontal=True, vertical_alignment="bottom"):
        st.button("Previous", icon=":material/chevron_left:", disabled=season == seasons[-1],
                  on_click=go_to, args=(season - 1,))
        st.button("Next", icon=":material/chevron_right:", icon_position="right", disabled=season == seasons[0],
                  on_click=go_to, args=(season + 1,))
        st.selectbox("Season", seasons, format_func=season_name, key="history_season", on_change=go_to, width=170)
    show_season(season)
elif view == "champions":
    show_champions()
else:
    show_titles()
st.caption("Source: Wikipedia’s lists of NBA champions, award winners and season leaders. Logos are each "
           "franchise’s current one; team and player names are from the time.")
