"""Build data/records.csv, the all-time NBA records, from Wikipedia's lists.

Career totals grow as active players add to them, so run this whenever they
should be brought up to date:

    python pipeline/build_records.py

Only regular-season records are kept. Each ranking holds every row placed 10th
or better, so ties can make it longer than 10. The single-game rankings also hold
the best game of each player who would place 10th or better if everyone counted
once. Seasons still in progress are left out of the team records. Nothing is written unless every check passes.
"""

import io
import re
from datetime import date

import pandas as pd

from build_history import TEAM_IDS, clean, clean_dashes, download_all, find_table, season_year, team_id
from common import DATA, require

PLACES = 10
PLAYOFF_COLOR = "#AFE6BA"  # the lists mark playoff games only by coloring the row or its cells
DATE = r"(?:January|February|March|April|May|June|July|August|September|October|November|December) \d{1,2}, \d{4}"

# record: (page, column holding the number)
SINGLE_GAME = {
    "Points": ("List_of_NBA_single-game_scoring_leaders", "Points"),
    "Rebounds": ("List_of_NBA_single-game_rebounding_leaders", "Rebounds"),
    "Assists": ("List_of_NBA_single-game_assists_leaders", "Assists"),
    "Steals": ("List_of_NBA_single-game_steals_leaders", "Steals"),
    "Blocks": ("List_of_NBA_single-game_blocks_leaders", "Blocks"),
    "Three-pointers": ("List_of_NBA_single-game_3-point_scoring_leaders", "3PM"),
}
# record: (page, player column, total column, per-game column)
CAREER = {
    "Points": ("List_of_NBA_career_scoring_leaders", "Player", "Total points", "Points per game"),
    "Rebounds": ("List_of_NBA_career_rebounding_leaders", "Player", "Total rebounds", "Rebounds per game average"),
    "Assists": ("List_of_NBA_career_assists_leaders", "Player", "Total assists", "Assists per game average"),
    "Steals": ("List_of_NBA_career_steals_leaders", "Player", "Total steals", "Steals per game average"),
    "Blocks": ("List_of_NBA_career_blocks_leaders", "Player", "Total blocks", "Blocks per game average"),
    "Three-pointers": ("List_of_NBA_career_3-point_scoring_leaders", "Name",
                       "Total 3-point field goals made", "3-point field goals made per game"),
    "Games played": ("List_of_NBA_career_games_played_leaders", "Player", "Games played", None),
}
TEAMS = "List_of_NBA_teams_by_single_season_win_percentage"

COLUMNS = ["kind", "record", "rank", "value", "name", "active", "team", "team_id", "opponent",
           "date", "season", "detail", "as_of"]


def ranked(rows, record, ascending=False, by="value", players=False):
    """Rows placed 10th or better, with equal results sharing a place.

    With `players`, also the best row of everyone placed 10th or better among players.
    """
    out = pd.DataFrame(rows)
    out["rank"] = out[by].rank(method="min", ascending=ascending).astype(int)
    out = out.sort_values("rank", kind="stable")
    keep = out["rank"] <= PLACES
    if players:
        best = out[~out["name"].duplicated()]
        keep |= out.index.isin(best.index[best["rank"].rank(method="min") <= PLACES])
    out = out[keep]
    require(len(out) >= PLACES, f"{record}: only {len(out)} rows")
    return out.assign(record=record)


def is_active(name):
    return "^" in str(name)


def played_on(cell, record):
    """The date of a game as written, as YYYY-MM-DD, and the season it was in."""
    found = re.search(DATE, str(cell))
    require(found, f"{record}: unreadable date {cell!r}")
    day = pd.to_datetime(found[0], format="%B %d, %Y")
    return found[0], f"{day:%Y-%m-%d}", day.year + (day.month >= 9)


def save(rankings, name):
    out = pd.concat(rankings, ignore_index=True).assign(as_of=date.today().isoformat())
    for column in ("team_id", "season"):
        out[column] = out[column].astype("Int64")
    out[COLUMNS].to_csv(DATA / name, index=False)
    print(f"records: {len(out)} rows in {out.groupby(['kind', 'record']).ngroups} rankings")


def build_single_game(record, page):
    _, column = SINGLE_GAME[record]
    playoff_dates = {found for row in re.findall(r"<tr\b.*?</tr>", page, flags=re.S) if PLAYOFF_COLOR in row
                     for found in re.findall(DATE, re.sub(r"<[^>]+>", "", row))}
    if "Occurred in playoff competition" in page:
        require(playoff_dates, f"{record}: playoff games are no longer marked the same way")
    table = find_table(pd.read_html(io.StringIO(page)), column, "Player", "Team", "Opponent", "Date")
    rows = []
    for row in table.dropna(subset=[column, "Player", "Date"]).to_dict("records"):
        written, day, season = played_on(row["Date"], record)
        if written in playoff_dates:
            continue
        team = clean(row["Team"])
        rows.append({"value": int(row[column]), "name": clean(row["Player"]), "active": is_active(row["Player"]),
                     "team": team, "team_id": team_id(team, season), "opponent": clean(row["Opponent"]),
                     "date": day, "season": season})
    return ranked(rows, record, players=True).assign(kind="game")


def longest_team(cell):
    """The team a player spent most years with, as in "Utah Jazz (1985–2003) Los Angeles Lakers (2003–2004)".

    Years under a franchise's different names are added together. The latest of those names is returned.
    """
    years, latest = {}, {}
    names = sorted(TEAM_IDS, key=len, reverse=True)
    for text, spans in re.findall(r"([^()]+)\(([^()]*\d{4}[^()]*)\)", re.sub(r"\[[^\]]*\]", "", clean_dashes(cell))):
        # "Philadelphia/San Francisco Warriors" ends in a full name.
        name = next((n for n in names if text.strip().endswith(n)), None)
        if name is None:
            continue  # an ABA team that folded
        for first, end in re.findall(r"(\d{4})(?:–(\d{4}|present))?", spans):
            stop = date.today().year if end == "present" else int(end or int(first) + 1)
            years[TEAM_IDS[name]] = years.get(TEAM_IDS[name], 0) + max(stop - int(first), 1)
            latest[TEAM_IDS[name]] = max(latest.get(TEAM_IDS[name], (0, "")), (stop, name))
    require(years, f"unreadable teams: {cell!r}")
    team = max(years, key=years.get)
    return latest[team][1], team


def build_career(record, page):
    _, player, total, average = CAREER[record]
    table = find_table(pd.read_html(io.StringIO(page)), "Rank", player, total, *([average] if average else []))
    rows = []
    for row in table.dropna(subset=["Rank", player, total]).to_dict("records"):
        value = int(row[total])
        if average is None:
            detail = f"{int(row['Seasons'])} seasons"
        else:
            detail = f"{row[average]:.1f} per game"
            if "Games played" in row:
                games = int(row["Games played"])
                require(abs(value / games - row[average]) < 0.06, f"{record}: average does not match for {row[player]}")
                detail = f"{games:,} games · {detail}"
        team, id_ = longest_team(next(str(row[c]) for c in table.columns if str(c).startswith("Team(s)")))
        rows.append({"value": value, "name": clean(row[player]), "active": is_active(row[player]), "team": team,
                     "team_id": id_, "detail": detail})
    return ranked(rows, record).assign(kind="career")


def build_teams(page, last):
    """Best and worst records by winning percentage, through the last finished season."""
    tables = [t for t in pd.read_html(io.StringIO(page)) if ("Regular season", "PCT") in t.columns]
    require(len(tables) == 2, f"expected best and worst team tables, got {len(tables)}")
    out = []
    for record, table in zip(("Best record", "Worst record"), tables):
        rows = []
        for row in table.to_dict("records"):
            season = season_year(row[("Season", "Season")])
            if season > last:
                continue
            wins, losses = int(row[("Regular season", "W")]), int(row[("Regular season", "L")])
            pct = wins / (wins + losses)
            name = clean(row[("Team", "Team")])
            require(abs(pct - float(row[("Regular season", "PCT")])) < 0.001, f"percentage mismatch: {name} {season}")
            result = clean(row.get(("Postseason", "Results"), ""))
            rows.append({"pct": pct, "value": f"{wins}–{losses}", "name": name, "active": False, "team": name,
                         "team_id": team_id(name, season), "season": season, "detail": result})
        worst = record == "Worst record"
        require((min if worst else max)(r["pct"] for r in rows) == rows[0]["pct"], f"{record}: tables out of order")
        out.append(ranked(rows, record, ascending=worst, by="pct").assign(kind="team"))
    return out


def main():
    last = int(pd.read_csv(DATA / "history_finals.csv")["season"].max())
    pages = download_all([TEAMS, *(spec[0] for spec in [*SINGLE_GAME.values(), *CAREER.values()])])
    save([
        *(build_single_game(record, pages[spec[0]]) for record, spec in SINGLE_GAME.items()),
        *(build_career(record, pages[spec[0]]) for record, spec in CAREER.items()),
        *build_teams(pages[TEAMS], last),
    ], "records.csv")


if __name__ == "__main__":
    main()
