"""Build data/history_finals.csv, history_games.csv and history_awards.csv from Wikipedia.

Past seasons do not change, so the CSVs are committed and the regular refresh
does not touch them. The "Refresh history and records" workflow runs this every
week. To run it by hand:

    python pipeline/build_history.py

Seasons are stored as the year they end in (2026 is 2025-26). team_id is the
franchise's current ESPN id, blank for franchises that folded. Nothing is
written unless every check passes.

Each Finals and each award winner has a page of its own. Game scores and season
averages already in the CSVs are kept, so only new pages are downloaded. Delete
history_games.csv, or the details in history_awards.csv, to fetch them again.
"""

import io
import re
import ssl
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import Request, urlopen

import certifi
import lxml.html
import pandas as pd

DATA = Path(__file__).resolve().parent.parent / "data"
MAX_ATTEMPTS = 5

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

# Awards whose lists give no numbers. The stats to show for each; the highest is used.
SEASON_STATS = {"MVP": ["PPG"], "Defensive Player": ["BPG", "SPG"], "Rookie": ["PPG"], "Sixth Man": ["PPG"],
                "Most Improved": ["PPG"], "Clutch Player": ["PPG"]}
# Averages the tables do not give. Austin's page has only text; Mutombo's lists his two teams separately
# (2.8 in 49 games and 2.5 in 26).
OTHER_AVERAGES = {("Isaac Austin", 1997): "9.7 PPG", ("Dikembe Mutombo", 2001): "2.7 BPG"}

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
    18: ["New York Knicks", "New York Knickerbockers"],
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
        except OSError as error:
            if attempt == MAX_ATTEMPTS:
                raise
            # Wikipedia says how long to wait when it is asked for too much at once.
            wait = (getattr(error, "headers", None) or {}).get("Retry-After", "")
            time.sleep(min(int(wait), 60) if wait.isdigit() else 3 * attempt)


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


def text(element):
    """An element's text with footnotes removed and one kind of dash."""
    return clean_dashes(re.sub(r"\[[^\]]*\]", "", element.text_content()))


def clean_dashes(value):
    return re.sub("[−-]", "–", " ".join(value.split()))


def finals_page(season):
    return f"{season}_{'BAA' if season < 1950 else 'NBA'}_Finals"


def game_boxes(page, final):
    """The box for each Finals game: {team id: score}, {team id: points by quarter}, whole text.

    Regular-season meetings are listed the same way above them, so only the last ones count.
    """
    boxes = []
    for cell in page.xpath('//td[@colspan="3"]'):
        match = re.match(r"(.+?) (\d+), (.+?) (\d+)\s*(?:\(.*\))?$", text(cell))
        if not match:
            continue
        ids = [team_id(clean(match[i]), final.season) or clean(match[i]) for i in (1, 3)]
        below = cell.getparent().getnext()
        below = "" if below is None else text(below)
        quarters = [sum(int(q[side]) for q in re.findall(r"(\d+)–(\d+)", below)) for side in (0, 1)]
        boxes.append((dict(zip(ids, (int(match[2]), int(match[4])))), dict(zip(ids, quarters)), text(cell) + below))
    count = final.wins + final.losses
    return boxes[-count:] if len(boxes) >= count else []


def build_games(html, final):
    """One row per game of a Finals, from the champion's side."""
    page, season, count = lxml.html.fromstring(html), final.season, final.wins + final.losses
    champion = final.champion if pd.isna(final.champion_id) else final.champion_id
    for table in page.xpath('//table[contains(@class, "wikitable")]'):
        cells = [[text(cell) for cell in row.xpath("./td|./th")] for row in table.xpath(".//tr")]
        games = [row for row in cells if row and re.fullmatch(r"Game \d", row[0])]
        if len(games) == count and len(cells[0]) >= 5:
            break
    else:
        raise ValueError(f"no table of games in {season}")
    first_is_home = cells[0][2].lower().startswith("home")
    boxes, rows, won = game_boxes(page, final), [], 0
    for index, (name, date, first, result, second, *_) in enumerate(games):
        ids = [team_id(clean(t), season) or clean(t) for t in (first, second)]
        match = re.match(r"(\d+)\*?–(\d+)", result)
        require(match and champion in ids, f"unreadable game in {season}: {games[index]}")
        scores = dict(zip(ids, (int(match[1]), int(match[2]))))
        details = result
        if boxes:
            boxed, quarters, note = boxes[index]
            details += note
            if boxed != scores:  # one is a typing mistake, and the quarters show which
                require(quarters in (boxed, scores), f"scores differ in {season} {name}: {scores} v {boxed}")
                scores = quarters
        ours, theirs = scores.pop(champion), *scores.values()
        won += ours > theirs
        # The running score beside each result is a second check on who won.
        tally = re.search(r"\((\d)–(\d)\)", result)
        require(tally and {int(tally[1]), int(tally[2])} == {won, index + 1 - won},
                f"series score differs in {season} {name}: {result}")
        overtime = re.search(r"\((\d?)OT", details)
        rows.append([season, index + 1, date, ours, theirs,
                     "" if season == 2020 else "home" if (ids[0] == champion) == first_is_home else "away",
                     int(overtime[1] or 1) if overtime else 0])
    require(won == final.wins and rows[-1][3] > rows[-1][4], f"wins do not add up in {season}")
    return rows


def winner_pages(html):
    """{name: page} for everyone linked from a table."""
    pages = {}
    for link in lxml.html.fromstring(html).xpath('//table[contains(@class, "wikitable")]//a[@href]'):
        page = link.get("href").split("/wiki/")[-1].removeprefix("./").split("#")[0]
        pages.setdefault(clean(link.text_content()), page)
    return pages


def season_average(html, season, stats):
    """A player's regular-season average, as "31.1 PPG"."""
    label = f"{season - 1}–{season % 100:02d}"
    for table in lxml.html.fromstring(html).xpath('//table[contains(@class, "wikitable")]'):
        heading = table.xpath("preceding::*[self::h2 or self::h3 or self::h4][1]")
        columns = [text(cell) for cell in table.xpath(".//tr[1]/th")]
        if not heading or "college" in text(heading[0]).lower() or "PPG" not in columns:
            continue
        found = [row for row in table.xpath(".//tr[position() > 1]") if len(row) and text(row[0]).startswith((label, f"{season - 1}–{season}"))]
        if not found:
            continue
        # A player traded mid-season has a row for each team, which would each be part of the average.
        require(len(found) == 1 and not found[0][0].get("rowspan"), f"more than one row for {label}")
        row = dict(zip(columns, (text(cell) for cell in found[0]), strict=True))
        value, stat = max(((float(re.match(r"[\d.]+", row[s])[0]), s) for s in stats), key=lambda pair: pair[0])
        return f"{value:.1f} {stat}"
    raise ValueError(f"no averages for {label}")


def saved(name, columns):
    path = DATA / name
    df = pd.read_csv(path, keep_default_na=False) if path.exists() else pd.DataFrame(columns=columns)
    return df if set(columns) <= set(df.columns) else pd.DataFrame(columns=columns)


def build_award(award, tables, pages, last):
    _, winner, details, first = AWARDS[award]
    season_column = "Year" if award == "Finals MVP" else "Season"
    table = find_table(tables, season_column, winner, "Team", *details)
    table = table.dropna(subset=[season_column, winner, "Team"])
    rows = []
    for row in table.to_dict("records"):
        season = season_year(row[season_column])
        if season > last:
            continue  # announced before that season's Finals are over
        names = split_teams(clean(row["Team"]), season)
        detail = " · ".join(
            (f"{float(row[column]):.1f} {label}" if label else clean(row[column]))
            for column, label in details.items())
        rows.append([season, award, clean(row[winner]), " / ".join(names),
                     team_id(names[-1], season), detail, pages.get(clean(row[winner]))])
    out = pd.DataFrame(rows, columns=["season", "award", "winner", "team", "team_id", "detail", "page"])
    require(out["page"].notna().all(), f"{award}: no page for {out.loc[out['page'].isna(), 'winner'].tolist()}")
    missing = set(range(first, last + 1)) ^ set(out["season"])
    require(not missing, f"{award}: unexpected or missing seasons {sorted(missing)}")
    shared = set(out.loc[out["season"].duplicated(), "season"])
    require(shared == {season for name, season in SHARED if name == award},
            f"{award}: unexpected shared seasons {sorted(shared)}")
    return out


def add_averages(awards, pool):
    """Give every award without a number the winner's average that season."""
    known = {(r.award, r.season, r.winner): r.detail
             for r in saved("history_awards.csv", ["award", "season", "winner", "detail", "page"]).itertuples()}
    needed = {}  # row: page to read
    for row in awards[awards["award"].isin(SEASON_STATS)].itertuples():
        detail = known.get((row.award, row.season, row.winner)) or OTHER_AVERAGES.get((row.winner, row.season))
        if detail:
            awards.loc[row.Index, "detail"] = detail
        else:
            needed[row.Index] = row.page
    pages = list(dict.fromkeys(needed.values()))
    html = dict(zip(pages, pool.map(download, pages)))
    problems = []
    for index, page in needed.items():
        award, season, winner = awards.loc[index, ["award", "season", "winner"]]
        try:
            awards.loc[index, "detail"] = season_average(html[page], season, SEASON_STATS[award])
        except (ValueError, KeyError, TypeError) as error:
            problems.append(f"{award} {season}, {winner}: {error}")
    require(not problems, "\n".join(problems))
    # Someone who led the league in scoring has the same average on both lists.
    leaders = {(r.season, r.winner): r.detail for r in awards[awards["award"] == "Points"].itertuples()}
    for row in awards[awards["award"].isin(SEASON_STATS)].itertuples():
        if row.detail.endswith("PPG") and row.season >= 1970:
            require(leaders.get((row.season, row.winner), row.detail) == row.detail,
                    f"{row.award} {row.season}, {row.winner}: {row.detail} v {leaders.get((row.season, row.winner))}")


def main():
    lists = [CHAMPIONS, *(spec[0] for spec in AWARDS.values())]
    with ThreadPoolExecutor(max_workers=3) as pool:
        html = dict(zip(lists, pool.map(download, lists)))
        tables = {page: pd.read_html(io.StringIO(content)) for page, content in html.items()}

        finals = build_finals(tables[CHAMPIONS])
        last = int(finals["season"].max())
        awards = pd.concat([build_award(a, tables[spec[0]], winner_pages(html[spec[0]]), last)
                            for a, spec in AWARDS.items()], ignore_index=True)
        awards["team_id"] = awards["team_id"].astype("Int64")
        add_averages(awards, pool)

        columns = ["season", "game", "date", "champion_score", "runner_up_score", "place", "overtimes"]
        games = saved("history_games.csv", columns)
        new = [final for final in finals.itertuples() if final.season not in set(games["season"])]
        found = [row for final, content in zip(new, pool.map(download, [finals_page(f.season) for f in new]))
                 for row in build_games(content, final)]
        games = pd.concat([games, pd.DataFrame(found, columns=columns)]).sort_values(["season", "game"])
        require(len(games) == (finals["wins"] + finals["losses"]).sum(), "a Finals game is missing")

    # The champions page also names each Finals MVP.
    listed = find_table(tables[CHAMPIONS], "Year", "Finals MVP").dropna(subset=["Finals MVP"])
    listed = {season_year(y): clean(n) for y, n in zip(listed["Year"], listed["Finals MVP"])}
    ours = awards[awards["award"] == "Finals MVP"].set_index("season")["winner"].to_dict()
    require(ours == listed, "Finals MVPs differ between pages: "
            f"{[(s, ours.get(s), listed.get(s)) for s in ours | listed if ours.get(s) != listed.get(s)]}")

    finals.to_csv(DATA / "history_finals.csv", index=False)
    games.to_csv(DATA / "history_games.csv", index=False)
    awards.to_csv(DATA / "history_awards.csv", index=False)
    print(f"finals: {len(finals)} seasons, games: {len(games)}, awards: {len(awards)} rows, through {last - 1}-{last % 100:02d}")


if __name__ == "__main__":
    main()
