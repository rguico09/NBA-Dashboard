"""Build data/ncaa_history_finals.csv, ncaa_history_games.csv and ncaa_history_awards.csv from Wikipedia.

The college counterpart of build_history.py. Run it once a year, after the title game and awards, and after
refresh_ncaa.py, whose list of schools it uses:

    python pipeline/build_ncaa_history.py

team_id is a school's ESPN id, blank for schools outside today's Division I. Nothing is written unless every check passes.
"""

import io
import re
import sqlite3
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

from build_history import DATA, clean_dashes, download, find_table, require, season_year, winner_pages

LIST = "List_of_NCAA_Division_I_men%27s_basketball_"
CHAMPIONS = f"{LIST}champions"
# award: (page, season column, winner column, school column, column for the number beside the winner, its label, first season)
AWARDS = {
    "MOP": ("NCAA_basketball_tournament_Most_Outstanding_Player", "Year", "Player", "School", None, None, 1939),
    "Player": ("Associated_Press_College_Basketball_Player_of_the_Year", "Season", "Player", "School", None, None, 1961),
    "Defensive Player": ("NABC_Defensive_Player_of_the_Year", "Season", "Player", "School", None, None, 1987),
    "Coach": ("Associated_Press_College_Basketball_Coach_of_the_Year", "Season", "Coach", "School", "W", None, 1967),
    "Points": (f"{LIST}season_scoring_leaders", "Season", "Player", "Team", "PPG", "PPG", 1948),
    "Rebounds": (f"{LIST}season_rebounding_leaders", "Season", "Player", "Team", "RPG", "RPG", 1951),
    "Assists": (f"{LIST}season_assists_leaders", "Season", "Player", "Team", "APG", "APG", 1951),
}
OVERTIMES = {1944: 1, 1957: 3, 1961: 1, 1963: 1, 1989: 1, 1997: 1, 2008: 1, 2019: 1}  # of title games through 2026
NO_WINNER = re.compile(r"^(No |Tournament )", re.I)

# Wikipedia's name for a school: ESPN's.
ALIASES = {
    "Albany": "UAlbany", "American": "American University", "Appalachian State": "App State", "Connecticut": "UConn",
    "Detroit": "Detroit Mercy", "FIU": "Florida International", "Grambling State": "Grambling", "Hawaii": "Hawai'i",
    "Hawaiʻi": "Hawai'i", "IU Indy": "IU Indianapolis", "LIU": "Long Island University", "LIU Brooklyn": "Long Island University",
    "Louisiana-Monroe": "UL Monroe", "Northeast Louisiana": "UL Monroe", "Loyola (Illinois)": "Loyola Chicago",
    "Loyola (Maryland)": "Loyola Maryland", "Loyola (MD)": "Loyola Maryland", "Memphis State": "Memphis", "Miami (Florida)": "Miami", "Miami (FL)": "Miami",
    "Miami (Ohio)": "Miami (OH)", "New Orleans": "LSU New Orleans", "Oklahoma A&M": "Oklahoma State", "Penn": "Pennsylvania",
    "Queens": "Queens University", "Sam Houston State": "Sam Houston", "San Jose State": "San José State",
    "Seattle": "Seattle U", "Southeastern Louisiana": "SE Louisiana", "Southwestern Louisiana": "Louisiana",
    "St. Mary's": "Saint Mary's", "St. Mary's (California)": "Saint Mary's", "Saint Mary's (California)": "Saint Mary's",
    "Texas Western": "UTEP", "Texas-Pan American": "UT Rio Grande Valley", "UMass": "Massachusetts",
    "USC Upstate": "South Carolina Upstate", "St. John's (New York)": "St. John's",
}
# Schools that are not in Division I today, or never were.
OUTSIDE = {
    "Albertson", "Arkansas-Monticello", "Armstrong Atlantic", "Assumption", "Brandeis", "Bridgewater (VA)", "Charleston (WV)", "CCNY", "Centenary",
    "Freed-Hardeman", "George Fox", "Jarvis Christian", "John Carroll", "Louisiana College", "McKendree", "Morris Harvey",
    "NYU", "Naval Air Materials Center", "Newberry", "Northeastern Illinois", "Oklahoma City", "Pacific Lutheran",
    "Pine Manor", "Rocky Mountain", "Rust", "SAGU AIC", "Saint Francis", "Saint Francis (PA)", "Saint Xavier", "Southern Oregon", "St. Francis",
    "St. Francis Brooklyn", "St. Francis (PA)", "St. Francis (NY)", "St. Mary's (MD)", "Tufts", "Tuskegee", "U.S. International",
    "Washington and Lee", "Western New Mexico", "Wilkes",
}


def school_ids():
    conn = sqlite3.connect(f"file:{DATA / 'ncaa.db'}?mode=ro", uri=True)
    try:
        return dict(conn.execute("SELECT location, team_id FROM teams WHERE division_one"))
    finally:
        conn.close()


def readable(html):
    """The page without footnotes, and with the malformed cell spans that pandas cannot read repaired."""
    html = re.sub(r"<sup\b.*?</sup>", "", html, flags=re.S)
    return re.sub(r'\b(rowspan|colspan)="(\d+)[^"]*"', r'\1="\2"', html)


def tidy(value):
    """A name without win counts such as "(2)" or the symbols that mark honors."""
    value = clean_dashes(re.sub(r"\[[^\]]*\]|\(\d+\)|[*#^†‡§]", "", str(value)))
    return value.replace("’", "'").replace("–", "-").strip()


def school(cell, ids):
    """(name, team_id) for a school. The name stays as it was at the time."""
    name = tidy(cell)
    known = ALIASES.get(name) or name
    if known in ids:
        return name, ids[known]
    require(name in OUTSIDE, f"unknown school: {name!r}")
    return name, None


def build_finals(page, ids):
    # Overtime is a small raised "3OT" beside the score, which readable() would remove as a footnote.
    def keep_overtime(mark):
        found = re.search(r"\d?OT\b", re.sub(r"<[^>]*>", "", mark[0]))
        return f" {found[0]}" if found else ""
    page = re.sub(r"<sup\b.*?</sup>", keep_overtime, page, flags=re.S)
    table = find_table(pd.read_html(io.StringIO(readable(page))), "Year", "Champion", "Score", "Runner-up")
    finals, games = [], []
    for row in table.dropna(subset=["Champion"]).to_dict("records"):
        if NO_WINNER.match(str(row["Champion"])):
            continue
        season = int(str(row["Year"])[:4])
        score = re.match(r"(\d+)–(\d+)", clean_dashes(str(row["Score"])))
        require(score and int(score[1]) > int(score[2]), f"unreadable score in {season}: {row['Score']!r}")
        overtime = re.search(r"\b(\d?)OT\b", str(row["Score"]))
        champion, runner_up = school(row["Champion"], ids), school(row["Runner-up"], ids)
        vacated = [side for side in ("Champion", "Runner-up") if "*" in str(row[side])]
        finals.append([season, *champion, "", tidy(row["Winning head coach"]), *runner_up, "", tidy(row["Losing head coach"]), 1, 0,
                       "Champion" in vacated, "Runner-up" in vacated])
        games.append([season, 1, "", int(score[1]), int(score[2]), "", int(overtime[1] or 1) if overtime else 0])
    finals = pd.DataFrame(finals, columns=[
        "season", "champion", "champion_id", "champion_seed", "champion_coach", "runner_up", "runner_up_id", "runner_up_seed",
        "runner_up_coach", "wins", "losses", "vacated", "runner_up_vacated"])
    last = int(finals["season"].max())
    require(finals["season"].tolist() == [s for s in range(1939, last + 1) if s != 2020], "title games have gaps")
    require(finals.loc[finals["vacated"], "season"].tolist() == [2013], "the vacated titles have changed")
    require({g[0]: g[6] for g in games if g[6] and g[0] <= 2026} == OVERTIMES, "the overtime title games have changed")
    games = pd.DataFrame(games, columns=["season", "game", "date", "champion_score", "runner_up_score", "place", "overtimes"])
    return finals, games


def build_award(award, html, ids):
    _, season_column, winner, team, number, label, first = AWARDS[award]
    page = readable(html)
    # The men's table comes first. Scoring leaders before 1948 are unofficial and in a table of their own.
    tables = pd.read_html(io.StringIO(page))
    columns = {season_column, winner, team, *([number] if number else [])}
    table = next(t for t in tables if columns <= set(t.columns) and len(t) >= 30)
    pages = {tidy(name): link for name, link in winner_pages(page).items()}
    rows = []
    for row in table.dropna(subset=[season_column, winner, team]).to_dict("records"):
        name = tidy(row[winner])
        if NO_WINNER.match(name):
            continue
        season = season_year(clean_dashes(str(row[season_column])))
        if award == "Coach":
            detail = f"{int(row['W'])}–{int(row['L'])}"
        else:
            detail = f"{float(row[number]):.1f} {label}" if number else ""
        require(name in pages, f"{award}: no page for {name!r}")
        rows.append([season, award, name, *school(row[team], ids), detail, pages[name]])
    out = pd.DataFrame(rows, columns=["season", "award", "winner", "team", "team_id", "detail", "page"]).drop_duplicates()
    require(out["season"].min() == first, f"{award}: starts in {out['season'].min()}, expected {first}")
    return out


def main():
    ids = school_ids()
    lists = [CHAMPIONS, *(spec[0] for spec in AWARDS.values())]
    with ThreadPoolExecutor(max_workers=3) as pool:
        html = dict(zip(lists, pool.map(download, lists)))
    finals, games = build_finals(html[CHAMPIONS], ids)
    awards = pd.concat([build_award(award, html[spec[0]], ids) for award, spec in AWARDS.items()], ignore_index=True)

    last = int(finals["season"].max())
    for award, group in awards.groupby("award"):
        seasons = set(group["season"])
        gaps = sorted(set(range(min(seasons), last + 1)) - seasons - ({2020} if award == "MOP" else set()))
        shared = sorted(set(group.loc[group["season"].duplicated(), "season"]))
        require(last in seasons and (award == "Assists" or not gaps), f"{award}: missing seasons {gaps}")
        print(f"  {award}: {len(group)} rows, shared in {shared or 'no season'}{f', none in {gaps}' if gaps else ''}")

    for frame, columns in ((finals, ("champion_id", "runner_up_id")), (awards, ("team_id",))):
        for column in columns:
            frame[column] = frame[column].astype("Int64")
    finals.to_csv(DATA / "ncaa_history_finals.csv", index=False)
    games.to_csv(DATA / "ncaa_history_games.csv", index=False)
    awards.to_csv(DATA / "ncaa_history_awards.csv", index=False)
    print(f"finals: {len(finals)} seasons, awards: {len(awards)} rows, through {last - 1}-{last % 100:02d}")


if __name__ == "__main__":
    main()
