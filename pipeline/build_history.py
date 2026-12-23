"""Build data/history_finals.csv and data/history_awards.csv from Wikipedia's NBA lists.

Past seasons do not change, so the CSVs are committed and the regular refresh
does not touch them. Run this once a year, after the Finals and awards:

    python pipeline/build_history.py

Seasons are stored as the year they end in (2026 is 2025-26). team_id is the
franchise's current ESPN id, blank for franchises that folded. Nothing is
written unless every check passes.
"""

import io
import re
import ssl
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import Request, urlopen

import certifi
import pandas as pd

DATA = Path(__file__).resolve().parent.parent / "data"
MAX_ATTEMPTS = 3

CHAMPIONS = "List_of_NBA_champions"
# award: (page, column holding the winner, {column: label} shown beside the winner, first season)
AWARDS = {
    "MVP": ("NBA_Most_Valuable_Player", "Player", {}, 1956),
    "Finals MVP": ("NBA_Finals_Most_Valuable_Player", "Player",
                   {"PPG": "PPG", "RPG": "RPG", "APG": "APG"}, 1969),
    "Defensive Player": ("NBA_Defensive_Player_of_the_Year", "Player", {}, 1983),
    "Rookie": ("NBA_Rookie_of_the_Year", "Player", {}, 1953),
    "Sixth Man": ("NBA_Sixth_Man_of_the_Year", "Player", {}, 1983),
    "Most Improved": ("NBA_Most_Improved_Player", "Player", {}, 1986),
    "Clutch Player": ("NBA_Clutch_Player_of_the_Year", "Player", {}, 2023),
    "Coach": ("NBA_Coach_of_the_Year", "Coach", {"W–L": ""}, 1963),
    "Points": ("List_of_NBA_annual_scoring_leaders", "Player", {"Points per game": "PPG"}, 1947),
    "Rebounds": ("List_of_NBA_annual_rebounding_leaders", "Player", {"Rebounds per game": "RPG"}, 1951),
    "Assists": ("List_of_NBA_annual_assists_leaders", "Player", {"Assists per game": "APG"}, 1947),
}

# Honors that really were shared. Any other duplicate means the page was misread.
SHARED = {("Rookie", 1971), ("Rookie", 1995), ("Rookie", 2000), ("Rebounds", 1952)}

# Every name each current franchise has used, by ESPN team id.
FRANCHISES = {
    1: ["Atlanta Hawks", "St. Louis Hawks", "Milwaukee Hawks", "Tri-Cities Blackhawks"],
    2: ["Boston Celtics"],
    3: ["New Orleans Pelicans", "New Orleans Hornets", "New Orleans/Oklahoma City Hornets"],
    4: ["Chicago Bulls"],
    5: ["Cleveland Cavaliers"],
    6: ["Dallas Mavericks"],
    7: ["Denver Nuggets"],
    8: ["Detroit Pistons", "Fort Wayne Pistons"],
    9: ["Golden State Warriors", "San Francisco Warriors", "Philadelphia Warriors"],
    10: ["Houston Rockets", "San Diego Rockets"],
    11: ["Indiana Pacers"],
    12: ["Los Angeles Clippers", "San Diego Clippers", "Buffalo Braves"],
    13: ["Los Angeles Lakers", "Minneapolis Lakers"],
    14: ["Miami Heat"],
    15: ["Milwaukee Bucks"],
    16: ["Minnesota Timberwolves"],
    17: ["Brooklyn Nets", "New Jersey Nets", "New York Nets"],
    18: ["New York Knicks"],
    19: ["Orlando Magic"],
    20: ["Philadelphia 76ers", "Syracuse Nationals"],
    21: ["Phoenix Suns"],
    22: ["Portland Trail Blazers"],
    23: ["Sacramento Kings", "Kansas City Kings", "Kansas City–Omaha Kings", "Cincinnati Royals",
         "Rochester Royals"],
    24: ["San Antonio Spurs"],
    25: ["Oklahoma City Thunder", "Seattle SuperSonics"],
    26: ["Utah Jazz", "New Orleans Jazz"],
    27: ["Washington Wizards", "Washington Bullets", "Capital Bullets", "Baltimore Bullets",
         "Chicago Zephyrs", "Chicago Packers"],
    28: ["Toronto Raptors"],
    29: ["Memphis Grizzlies", "Vancouver Grizzlies"],
    30: ["Charlotte Hornets", "Charlotte Bobcats"],
}
TEAM_IDS = {name: team_id for team_id, names in FRANCHISES.items() for name in names}
FOLDED = {"Chicago Stags", "Washington Capitols", "Providence Steamrollers", "Indianapolis Olympians",
          "St. Louis Bombers"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def download(page):
    """The HTML of a Wikipedia page."""
    request = Request(f"https://en.wikipedia.org/wiki/{page}",
                      headers={"User-Agent": "nba-history-builder/1.0"})
    context = ssl.create_default_context(cafile=certifi.where())
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            with urlopen(request, timeout=30, context=context) as response:
                return response.read().decode("utf-8")
        except OSError:
            if attempt == MAX_ATTEMPTS:
                raise
            time.sleep(2 * attempt)


def fetch(page):
    """All tables on a Wikipedia page."""
    return pd.read_html(io.StringIO(download(page)))


def clean(value):
    """Drop footnotes, win counts and the symbols marking active or Hall of Fame players."""
    value = re.sub(r"\[[^\]]*\]|\([^)]*\)|[*^†‡§]", "", str(value))
    return " ".join(value.split())


def season_year(value):
    """'2025–26' and '2026' both become 2026."""
    match = re.match(r"(\d{4})(–\d{2})?", str(value))
    require(match, f"unreadable season: {value!r}")
    return int(match[1]) + bool(match[2])


def team_id(name, season):
    # The first Baltimore Bullets folded in 1954; the later team became the Wizards.
    if name in FOLDED or (name == "Baltimore Bullets" and season < 1960):
        return None
    require(name in TEAM_IDS, f"unknown team in {season}: {name!r}")
    return TEAM_IDS[name]


def split_teams(cell, season):
    """Team names in a cell, in order. A player traded mid-season has more than one."""
    names = sorted([*TEAM_IDS, *FOLDED], key=len, reverse=True)
    pattern = "|".join(re.escape(name) for name in names)
    found = re.findall(pattern, cell)
    require(found and not re.sub(pattern, "", cell).strip(" /,"), f"unknown team in {season}: {cell!r}")
    return found


def find_table(tables, *columns):
    """The first table with these columns, ignoring footnote marks in headings."""
    for table in tables:
        table = table.rename(columns=lambda c: re.sub(r"\[[^\]]*\]", "", str(c)))
        if set(columns) <= set(table.columns):
            return table
    raise ValueError(f"no table with columns {columns}")


def build_finals(tables):
    table = find_table(tables, "Western champion", "Eastern champion", "Result")
    rows = []
    for row in table.to_dict("records"):
        season = season_year(row["Year"])
        west_wins, east_wins = (int(n) for n in row["Result"].split("–"))
        sides = []
        for column, coach in (("Western champion", "Coach"), ("Eastern champion", "Coach.1")):
            name = clean(row[column])
            seed = int(re.search(r"\((\d+)\)", row[column])[1])
            sides.append((name, team_id(name, season), seed, clean(row[coach])))
        winner, loser = sides if west_wins > east_wins else sides[::-1]
        rows.append([season, *winner, *loser, max(west_wins, east_wins), min(west_wins, east_wins)])
    out = pd.DataFrame(rows, columns=[
        "season", "champion", "champion_id", "champion_seed", "champion_coach",
        "runner_up", "runner_up_id", "runner_up_seed", "runner_up_coach", "wins", "losses"])

    last = int(out["season"].max())
    require(out["season"].tolist() == list(range(1947, last + 1)), "Finals seasons have gaps")
    require((out["wins"] == 4).all(), "a Finals winner does not have four wins")
    # The same page counts titles per franchise in a separate table.
    records = find_table(tables, "Team", "Wins", "Year(s) won")
    stated = {}
    for row in records.to_dict("records"):
        for year in re.findall(r"\d{4}", str(row["Year(s) won"])):
            stated[int(year)] = clean(row["Team"])
    for row in out.itertuples():
        if pd.notna(row.champion_id):
            require(TEAM_IDS.get(stated.get(row.season)) == row.champion_id,
                    f"champion mismatch in {row.season}: {row.champion} v {stated.get(row.season)}")
    for column in ("champion_id", "runner_up_id"):
        out[column] = out[column].astype("Int64")
    return out


def build_award(award, tables, last):
    _, winner, details, first = AWARDS[award]
    season_column = "Year" if award == "Finals MVP" else "Season"
    table = find_table(tables, season_column, winner, "Team", *details)
    table = table.dropna(subset=[season_column, winner, "Team"])
    rows = []
    for row in table.to_dict("records"):
        season = season_year(row[season_column])
        names = split_teams(clean(row["Team"]), season)
        detail = " · ".join(
            (f"{float(row[column]):.1f} {label}" if label else clean(row[column]))
            for column, label in details.items())
        rows.append([season, award, clean(row[winner]), " / ".join(names),
                     team_id(names[-1], season), detail])
    out = pd.DataFrame(rows, columns=["season", "award", "winner", "team", "team_id", "detail"])
    missing = set(range(first, last + 1)) ^ set(out["season"])
    require(not missing, f"{award}: unexpected or missing seasons {sorted(missing)}")
    shared = set(out.loc[out["season"].duplicated(), "season"])
    require(shared == {season for name, season in SHARED if name == award},
            f"{award}: unexpected shared seasons {sorted(shared)}")
    return out


def main():
    pages = [CHAMPIONS, *(spec[0] for spec in AWARDS.values())]
    with ThreadPoolExecutor(max_workers=4) as pool:
        tables = dict(zip(pages, pool.map(fetch, pages)))

    finals = build_finals(tables[CHAMPIONS])
    last = int(finals["season"].max())
    awards = pd.concat([build_award(a, tables[spec[0]], last) for a, spec in AWARDS.items()],
                       ignore_index=True)
    awards["team_id"] = awards["team_id"].astype("Int64")

    # The champions page also names each Finals MVP.
    listed = find_table(tables[CHAMPIONS], "Year", "Finals MVP").dropna(subset=["Finals MVP"])
    listed = {season_year(y): clean(n) for y, n in zip(listed["Year"], listed["Finals MVP"])}
    ours = awards[awards["award"] == "Finals MVP"].set_index("season")["winner"].to_dict()
    require(ours == listed, "Finals MVPs differ between pages: "
            f"{[(s, ours.get(s), listed.get(s)) for s in ours | listed if ours.get(s) != listed.get(s)]}")

    finals.to_csv(DATA / "history_finals.csv", index=False)
    awards.to_csv(DATA / "history_awards.csv", index=False)
    print(f"finals: {len(finals)} seasons, awards: {len(awards)} rows, through {last - 1}-{last % 100:02d}")


if __name__ == "__main__":
    main()
