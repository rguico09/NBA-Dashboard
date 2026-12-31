"""Build data/ncaa_records.csv, the NCAA Division I records, from Wikipedia's lists.

The college counterpart of build_records.py. Run it after refresh_ncaa.py whenever the records should be brought up to date:

    python pipeline/build_ncaa_records.py

There are no rankings of three-pointers in a game or of team seasons, because no maintained list of either was found.
"""

import io
import re

import pandas as pd

from build_history import clean_dashes, download_all
from build_ncaa_history import LIST, readable, school, school_ids, tidy
from build_records import is_active, played_on, ranked, save
from common import require

SINGLE_GAME = {
    "Points": "players_with_60_or_more_points_in_a_game", "Rebounds": "players_with_30_or_more_rebounds_in_a_game",
    "Assists": "players_with_20_or_more_assists_in_a_game", "Steals": "players_with_11_or_more_steals_in_a_game",
    "Blocks": "players_with_13_or_more_blocks_in_a_game",
}
# record: (page, column holding the total)
CAREER = {
    "Points": ("career_scoring_leaders", "Points"), "Rebounds": ("career_rebounding_leaders", "Rebounds"),
    "Assists": ("career_assists_leaders", "Assists"), "Steals": ("career_steals_leaders", "Steals"),
    "Blocks": ("career_blocks_leaders", "Blocks"), "Three-pointers": ("career_3-point_scoring_leaders", "3PM"),
}


def tables_with(page, *columns):
    tables = [t.rename(columns=str) for t in pd.read_html(io.StringIO(readable(page)))]
    found = [t for t in tables if set(columns) <= set(t.columns)]
    require(found, f"no table with columns {columns}")
    return found


def build_single_game(record, page, ids):
    tables = tables_with(page, record, "Player", "Team", "Opponent", "Date")
    if record == "Points":
        tables = tables[:1]  # the second is of games against teams outside Division I
    rows = []
    for row in pd.concat(tables).dropna(subset=[record, "Player", "Date"]).to_dict("records"):
        _, day, season = played_on(row["Date"], record)
        team, team_id = school(row["Team"], ids)
        rows.append({"value": int(re.match(r"\d+", str(row[record]))[0]), "name": tidy(row["Player"]), "active": is_active(row["Player"]),
                     "team": team, "team_id": team_id, "opponent": school(row["Opponent"], ids)[0], "date": day, "season": season})
    rows.sort(key=lambda row: -row["value"])
    return ranked(rows, record, players=True).assign(kind="game")


def build_career(record, page, ids):
    _, column = CAREER[record]
    table = tables_with(page, "Player", column, "Games played")[0]  # the first is of all time
    rows = []
    for row in table.dropna(subset=["Player", column]).to_dict("records"):
        value, games = int(row[column]), int(row["Games played"])
        schools = [school(name, ids) for name in re.split(r"\s+/\s+", clean_dashes(str(row.get("Team", row.get("Team(s)")))))]
        rows.append({"value": value, "name": tidy(row["Player"]), "active": is_active(row["Player"]),
                     "team": " / ".join(name for name, _ in schools), "team_id": schools[-1][1],
                     "detail": f"{games:,} games · {value / games:.1f} per game"})
    return ranked(rows, record).assign(kind="career")


def main():
    ids = school_ids()
    pages = download_all([LIST + page for page in [*SINGLE_GAME.values(), *(page for page, _ in CAREER.values())]])
    save([
        *(build_single_game(record, pages[LIST + page], ids) for record, page in SINGLE_GAME.items()),
        *(build_career(record, pages[LIST + page], ids) for record, (page, _) in CAREER.items()),
    ], "ncaa_records.csv")


if __name__ == "__main__":
    main()
