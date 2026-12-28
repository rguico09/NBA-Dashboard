"""Turns a data snapshot into what each page needs. The calculations themselves are in logic.py."""

from datetime import datetime, timezone
from functools import wraps

import pandas as pd

from backend import logic, names, schemas
from backend.logic import SHOOTING, STATS, match_player, season_name

BOX_COLUMNS = [c for c in schemas.BoxNumbers.model_fields]
PLACES = 10  # on each ranking of records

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

# Award name in the history data: ranking title on the Records page.
REPEAT_AWARDS = {
    "MVP": "MVP awards", "Finals MVP": "Finals MVP awards",
    "Defensive Player": "Defensive Player of the Year awards", "Sixth Man": "Sixth Man of the Year awards",
    "Points": "Scoring titles", "Rebounds": "Rebounding titles", "Assists": "Assists titles",
    "Coach": "Coach of the Year awards",
}


def once(func):
    """Keep a page's data for as long as the snapshot it came from."""
    @wraps(func)
    def wrapper(snap):
        if func.__name__ not in snap.pages:
            snap.pages[func.__name__] = func(snap)
        return snap.pages[func.__name__]
    return wrapper


def rows(df):
    """Records of plain Python values, with every missing value as None."""
    return df.astype(object).where(df.notna(), None).to_dict("records")


def number(value):
    return None if pd.isna(value) else float(value)


def accent(color, alternate):
    """The team's color, or its alternate when the primary is too dark for the background."""
    for value in (color, alternate):
        if value and len(value) == 6:
            r, g, b = (int(value[i:i + 2], 16) for i in (0, 2, 4))
            if 0.299 * r + 0.587 * g + 0.114 * b > 45:
                return f"#{value}"
    return "#a3a9ae"


def meta(snap):
    return {"season": snap.season, "season_label": season_name(snap.season), "updated": snap.updated.isoformat(),
            "injuries_updated": snap.injuries_updated.isoformat(), "default_min_games": snap.default_min_games,
            "stats": [{"key": key, "meaning": meaning} for key, meaning in logic.HELP.items()]}


def health(snap, source):
    age = datetime.now(timezone.utc) - snap.updated
    return {"status": "ok", "updated": snap.updated.isoformat(), "age_minutes": int(age.total_seconds() // 60),
            "source": source}


@once
def teams(snap):
    division = {abbreviation: name for divisions in logic.DIVISIONS.values()
                for name, members in divisions.items() for abbreviation in members}
    return [{**t, "abbreviation": names.TEAM_CODES.get(t["abbreviation"], t["abbreviation"]),
             "color": accent(t["color"], t["alt_color"]), "division": division.get(t["abbreviation"], "")}
            for t in rows(snap.teams.sort_values("full_name"))]


def _averages(row):
    return {"player_id": row["player_id"], "player_name": row["player_name"], "team_id": row["team_id"],
            "gp": row["GP"], "stats": {s: row[s] for s in STATS}}


@once
def players(snap):
    return [_averages(p) for p in rows(snap.averages.sort_values("PPG", ascending=False))]


@once
def roster_players(snap):
    """Every rostered player with their averages, if they have played."""
    merged = snap.tables["rosters"].merge(
        snap.averages.drop(columns=["team_id", "player_name"]), on="player_id", how="left"
    ).sort_values(["PPG", "name"], ascending=[False, True])
    return [{**p, "gp": p["GP"], "stats": None if p["GP"] is None else {s: p[s] for s in STATS}}
            for p in rows(merged)]


def team(snap, team_id):
    found = next((t for t in teams(snap) if t["team_id"] == team_id), None)
    return found and {"team": found, "roster": [p for p in roster_players(snap) if p["team_id"] == team_id]}


@once
def schedule(snap):
    out = []
    for game in rows(snap.games):
        chance = None
        if game["state"] == "pre":
            chance = logic.win_chance(snap.teams.loc[game["home_id"]], snap.teams.loc[game["away_id"]],
                                      logic.is_neutral(game["note"]))
        out.append({**game, "home_chance": chance})
    return out


def game(snap, game_id):
    found = next((g for g in schedule(snap) if g["game_id"] == game_id and g["final"]), None)
    if found is None:
        return None
    lines = logic.box_score(snap.tables["player_games"], game_id)
    sides = [found["away_id"], found["home_id"]]
    box = None
    if set(sides) <= set(lines["team_id"]):
        box = []
        for team_id in sides:
            mine = lines[lines["team_id"] == team_id]
            totals, absent = logic.team_totals(mine), mine["minutes"].isna()
            box.append({
                "team_id": team_id, "players": rows(mine[~absent]), "did_not_play": mine.loc[absent, "player_name"].tolist(),
                "totals": {**{c: float(totals[c]) for c in BOX_COLUMNS},
                           "percentages": {s: number(totals[s]) for s in SHOOTING}}})
    return {"game": found, "box": box}


def player(snap, player_id):
    bio = next((p for p in roster_players(snap) if p["player_id"] == player_id), None)
    averages = next((p for p in players(snap) if p["player_id"] == player_id), None)
    if bio is None and averages is None:
        return None
    shots = snap.shots[snap.shots["player_id"] == player_id]
    zones = logic.zone_shooting(shots)
    zones["league_pct"] = snap.league_zones["pct"]
    return {
        "player_id": player_id, "name": bio["name"] if bio else averages["player_name"],
        "team_id": (bio or averages)["team_id"], "bio": bio, "averages": averages,
        "log": rows(logic.game_log(snap.tables["player_games"], snap.games, player_id)),
        "shots": rows(shots[["x", "y", "made"]]), "zones": rows(zones.reset_index()),
    }


def leaders(snap, stat, min_games=None):
    minimum = snap.default_min_games if min_games is None else min_games
    ranked = logic.leaders(snap.averages, stat, minimum)
    return {"stat": stat, "min_games": minimum, "max_games": int(snap.averages["GP"].max()) if len(snap.averages) else 1,
            "min_makes": logic.MIN_MAKES.get(stat), "players": [_averages(p) for p in rows(ranked)]}


@once
def bracket(snap):
    out = []
    seeds = {conference: {int(t["seed"]): t for t in rows(snap.teams[snap.teams["conference"] == conference])}
             for conference in ("West", "East")}
    odds = logic.playoff_odds(seeds)
    for conference, teams_by_seed in seeds.items():
        built = logic.build_bracket({seed: t["team_id"] for seed, t in teams_by_seed.items()})

        def slot(value):
            return value if isinstance(value, str) else {
                "seed": value["seed"], "team_id": value["team"], "provisional": value["provisional"]}

        out.append({
            "conference": conference,
            "play_in": [{"label": g["label"], "teams": [slot(t) for t in g["teams"]]} for g in built["play_in"]],
            "first_round": [[slot(high), slot(low)] for high, low in built["first_round"]],
            "odds": [{"team_id": teams_by_seed[seed]["team_id"], "seed": seed, **chances}
                     for seed, chances in odds[conference].items()]})
    return out


@once
def injuries(snap):
    # The injury feed has no player ids, so match on team and name; unmatched names stay unlinked.
    rosters = snap.tables["rosters"].rename(columns={"name": "player_name"})
    return rows(snap.tables["injuries"].merge(
        rosters[["team_id", "player_name", "player_id"]], on=["team_id", "player_name"], how="left"))


def _match(snap, name, season):
    return match_player(name, season, snap.tables["rosters"], snap.season)


@once
def history(snap):
    finals, awards = snap.finals.sort_values("season", ascending=False), snap.awards
    by_season = {key: rows(group) for key, group in awards.groupby(["season", "award"])}
    games = {season: rows(group) for season, group in snap.finals_games.groupby("season")}

    def cards(titles, season):
        return [{"key": award, "title": title, "winners": [
                    {**w, "badge": names.badge(w["team"]), "name": names.without_accents(w["winner"]), "detail": w["detail"].split(" · ")[0],
                     "player_id": None if award == "Coach" else _match(snap, w["winner"], season)}
                    for w in by_season[season, award]]}
                for award, title in titles.items() if (season, award) in by_season]

    def finalist(row, side):
        return {"name": row[side], "badge": names.badge(row[side]), "team_id": row[f"{side}_id"], "seed": str(row[f"{side}_seed"]),
                "coach": row[f"{side}_coach"]}

    seasons, records = [], rows(finals)
    for row in records:
        season = row["season"]
        # Counted by franchise, so the Lakers’ Minneapolis titles are included.
        key = "champion" if row["champion_id"] is None else "champion_id"
        number_won = sum(r[key] == row[key] and r["season"] <= season for r in records)
        seasons.append({
            "season": season, "label": season_name(season), "champion": finalist(row, "champion"),
            "runner_up": finalist(row, "runner_up"), "wins": row["wins"], "losses": row["losses"],
            "title_number": number_won, "note": NOTES.get(season), "games": [{**g, "date": " ".join(g["date"].split()[::-1])} for g in games[season]],
            "awards": cards(AWARDS, season), "leaders": cards(LEADERS, season)})

    table = logic.titles_by_franchise(snap.finals)
    titles = []
    for row in rows(table[table["titles"] > 0]):
        name = row["name"] if row["team_id"] is None else snap.teams.loc[row["team_id"], "full_name"]
        titles.append({**row, "name": name, "years_won": row["years_won"][::-1]})
    won = {t["team_id"] for t in titles}
    return {"seasons": seasons, "titles": titles,
            "waiting": [t["team_id"] for t in teams(snap) if t["team_id"] not in won]}


def _long_date(value):
    day = datetime.strptime(value, "%Y-%m-%d")
    return f"{day.day} {day:%B %Y}"


def _years(seasons):
    """The years seasons ended in, with runs joined: "1987–93, 1996–98"."""
    runs = []
    for season in seasons:
        if runs and season == runs[-1][1] + 1:
            runs[-1][1] = season
        else:
            runs.append([season, season])
    return ", ".join(str(a) if a == b else f"{a}–{b % 100:02d}" for a, b in runs)


# Record: (column of a game's statistics, average that decides the season's title, first season it was counted).
STATISTICS = {
    "Points": ("points", "PPG", None), "Rebounds": ("rebounds", "RPG", None), "Assists": ("assists", "APG", None),
    "Steals": ("steals", "SPG", 1974), "Blocks": ("blocks", "BPG", 1974), "Three-pointers": ("fg3m", None, 1980),
}


@once
def records(snap):
    table = snap.records
    lines = logic.counted_lines(snap.tables["player_games"], snap.tables["games"])
    latest = int(snap.awards["season"].max())

    def ranking(title, ranked, describe, since=None, this_season=None, per_player=False):
        def described(ranked):
            out = []
            for row in rows(ranked[ranked["rank"] <= PLACES]):
                value = str(row["value"])
                out.append({"rank": row["rank"], "value": f"{int(value):,}" if value.isdigit() else value, **describe(row)})
            return out
        players = described(logic.one_per_player(ranked)) if per_player else None
        return {"title": title, "since": since and season_name(since), "rows": described(ranked), "players": players,
                "floor": players[-1]["value"] if players and len(players) < PLACES else None, "this_season": this_season}

    def active(row):
        return _match(snap, row["name"], snap.season) if row["active"] else None

    def team_of(row):
        return {"team_id": row["team_id"], "badge": names.badge(row["team"])}

    def describe_game(row):
        return {"name": names.without_accents(row["name"]), "player_id": active(row), **team_of(row),
                "game": {"team": row["team"], "team_code": names.code(row["team"]), "opponent": row["opponent"],
                         "opponent_code": names.code(row["opponent"]), "date": row["date"]}}

    def describe_career(row):
        return {"name": names.without_accents(row["name"]), "player_id": active(row), **team_of(row), "note": row["detail"],
                "full_note": f'{row["detail"]}. Longest with the {row["team"]}.'}

    def describe_team(row):
        season = season_name(int(row["season"]))
        short = row["detail"]
        for long, brief in (("Won NBA Championship", "Champions"), ("Lost in NBA Finals", "Lost Finals"),
                            ("Eastern Conference", "East"), ("Western Conference", "West"), ("Semifinals", "semis"), ("1st round", "first round"),
                            ("East Finals", "East finals"), ("West Finals", "West finals"),
                            ("Did not qualify", "Missed playoffs")):
            short = short.replace(long, brief)
        return {"name": row["name"], **team_of(row), "note": " · ".join(filter(None, [season, short])),
                "full_note": f'{season}. {row["detail"]}' if row["detail"] else None}

    def describe_winner(won, id_of=lambda row: None):
        """Says when someone won, beside the team they did it with most often. `won` has a name, season and team."""
        teams = won.groupby("name")["team"].agg(lambda t: t.mode().iloc[-1])
        ids = dict(zip(won["team"], won["team_id"]))

        def describe(row):
            team = teams[row["name"]]
            return {"name": names.without_accents(row["name"]), "player_id": id_of(row), "badge": names.badge(team),
                    "team_id": None if pd.isna(ids[team]) else int(ids[team]), "note": _years(row["seasons"]),
                    "full_note": ", ".join(map(season_name, row["seasons"]))}
        return describe

    def describe_franchise(row):
        return {"name": snap.teams.loc[row["team_id"], "full_name"], "team_id": row["team_id"],
                "note": f'{row["appearances"]} Finals', "links_to_team": True}

    def best(label, amounts, **details):
        """This season's highest of `amounts`, which has a row per game or player."""
        top = amounts[amounts["amount"] == amounts["amount"].max()]
        if top.empty or top["amount"].iloc[0] <= 0:
            return None
        row = rows(top)[0]
        return {"label": label, "value": f'{int(row["amount"]):,}', "name": row["player_name"], "others": len(top) - 1,
                "player_id": row["player_id"], "team_id": row["team_id"], **{key: row[c] for key, c in details.items()}}

    def season_high(record):
        return best("Season high", lines.assign(amount=lines[STATISTICS[record][0]]), game_id="game_id", date="game_date")

    def season_total(record):
        if record not in STATISTICS:
            return None  # games played: too many have played them all
        totals = lines.groupby("player_id").agg(
            player_name=("player_name", "last"), team_id=("team_id", "last"), amount=(STATISTICS[record][0], "sum"))
        return best("This season", totals.reset_index())

    def team_now(record):
        order = snap.teams[snap.teams["wins"] + snap.teams["losses"] > 0].sort_values("pct", ascending=record == "Worst record")
        if order.empty:
            return None
        team = order.iloc[0]
        return {"label": "This season", "value": f'{team["wins"]}–{team["losses"]}', "name": team["full_name"],
                "others": int((order["pct"] == team["pct"]).sum()) - 1, "team_id": int(team["team_id"])}

    def stored(kind, describe, this_season, per_player=False):
        return [ranking(record, group, describe, STATISTICS.get(record, (None, None, None))[2] if kind != "team" else None,
                        this_season(record), per_player)
                for record, group in table[table["kind"] == kind].groupby("record", sort=False)]

    def award(key, title):
        won = snap.awards[snap.awards["award"] == key].sort_values("season")
        # A player who changed his name is listed under the later one.
        won = won.assign(name=won["winner"].replace(logic.RENAMED), team=won["team"].str.split(" / ").str[-1])
        def link(row):
            return None if key == "Coach" else _match(snap, row["name"], row["seasons"][0])
        average = STATISTICS[key][1] if key in STATISTICS else None
        if average:
            leaders = rows(logic.leaders(snap.averages, average, snap.default_min_games).head(1))
            now = [{"label": "Leading now", "value": f'{p[average]:.1f}', "name": p["player_name"],
                    "player_id": p["player_id"], "team_id": p["team_id"]} for p in leaders]
        else:
            now = [{"label": f"{season_name(latest)} winner", "value": "", "name": names.without_accents(w["name"]),
                    "player_id": None if key == "Coach" else _match(snap, w["name"], latest), "team_id": w["team_id"]}
                   for w in rows(won[won["season"] == latest])]
        first = int(won["season"].min())
        return ranking(title, logic.award_counts(snap.awards, key), describe_winner(won, link),
                       first if first > 1947 else None, now[0] if now else None)

    titles = logic.titles_by_franchise(snap.finals).rename(columns={"titles": "value"})
    titles = titles[titles["value"] > 1].copy()
    titles["rank"] = titles["value"].rank(method="min", ascending=False).astype(int)
    champions = snap.finals.rename(columns={"champion": "team", "champion_id": "team_id"}).assign(
        name=snap.finals["champion_coach"]).sort_values("season")
    last = rows(champions)[-1]
    champion = {"label": f'{season_name(last["season"])} champion', "value": "", "team_id": last["team_id"]}
    repeat = [award(key, title) for key, title in REPEAT_AWARDS.items()]
    repeat.append(ranking("Championships by a head coach", logic.count_wins(champions["name"], champions["season"]),
                          describe_winner(champions), this_season={**champion, "name": last["name"]}))
    repeat.append(ranking("Championships by a team", titles, describe_franchise, this_season={**champion, "name": last["team"]}))

    as_of = _long_date(table["as_of"].iloc[0])
    return [
        {"key": "game", "label": "Single game", "rankings": stored("game", describe_game, season_high, per_player=True),
         "note": f"Regular season only, as of {as_of}. Source: Wikipedia."},
        {"key": "career", "label": "Career", "rankings": stored("career", describe_career, season_total),
         "note": f"Regular-season totals as of {as_of}. Each player is shown with the team they spent most years with. "
                 "Source: Wikipedia."},
        {"key": "team", "label": "Team seasons", "rankings": stored("team", describe_team, team_now),
         "note": "Ranked by regular-season winning percentage, because seasons have had different lengths. "
                 "The current season is not included. Source: Wikipedia."},
        {"key": "awards", "label": "Awards and titles", "rankings": repeat,
         "note": "Only repeat winners are listed, with the years their seasons ended. Before 1969-70, scoring, rebounding "
                 "and assists titles were decided by season totals. Titles won before a team moved or changed names count "
                 "toward today’s team. Source: Wikipedia."},
    ]
