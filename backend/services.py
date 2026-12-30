"""Turns a data snapshot into what each page needs. The calculations themselves are in logic.py."""

from datetime import datetime, timezone
from functools import wraps

import pandas as pd

from backend import logic, names, schemas
from backend.logic import SHOOTING, STATS, match_player, season_name

BOX_COLUMNS = [c for c in schemas.BoxNumbers.model_fields]
PLACES = 10  # on each ranking of records


def once(func):
    """Keep a page's data for as long as the snapshot it came from."""
    @wraps(func)
    def wrapper(snap):
        with snap.lock:  # requests that arrive together wait for the first one's answer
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
    if snap.league.key == "ncaa":
        return _colleges(snap)
    division = {abbreviation: name for divisions in logic.DIVISIONS.values()
                for name, members in divisions.items() for abbreviation in members}
    return [{**t, "abbreviation": names.TEAM_CODES.get(t["abbreviation"], t["abbreviation"]),
             "color": accent(t["color"], t["alt_color"]), "division": division.get(t["abbreviation"], ""),
             "conference_name": t["conference"], "league": "nba", "rank": None, "division_one": True}
            for t in rows(snap.teams.sort_values("full_name"))]


def visible(color):
    """A hex color, made lighter if it would be hard to see on the dark cards. Many college colors are navy or black."""
    rgb = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]

    def contrast(rgb):  # as the web's accessibility rules measure it, against a card
        light = sum(w * (c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4) for w, c in zip((0.2126, 0.7152, 0.0722), rgb))
        return (light + 0.05) / (0.0155 + 0.05)

    while contrast(rgb) < 3:
        rgb = [c + 0.08 * (1 - c) for c in rgb]
    return "#" + "".join(f"{round(255 * c):02x}" for c in rgb)


def _colleges(snap):
    unknown = {"conference": "", "conference_name": "", "seed": 0, "wins": 0, "losses": 0, "pct": 0, "games_behind": "", "home": "0-0", "road": "0-0",
               "conf_record": "0-0", "last_ten": "0-0", "streak": None, "point_diff": 0, "rank": None}
    others = snap.tables["teams"][snap.tables["teams"]["division_one"] == 0]
    return [{**t, "color": visible(accent(t["color"], t["alt_color"])), "division": "", "league": "ncaa", "division_one": bool(t["division_one"])}
            for t in rows(snap.teams.sort_values("full_name")) + [{**unknown, **t} for t in rows(others.sort_values("full_name"))]]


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
    return [{"class_year": None, **p, "gp": p["GP"], "stats": None if p["GP"] is None else {s: p[s] for s in STATS}}
            for p in rows(merged)]


def team(snap, team_id):
    found = next((t for t in teams(snap) if t["team_id"] == team_id and t["division_one"]), None)
    return found and {"team": found, "roster": [p for p in roster_players(snap) if p["team_id"] == team_id]}


@once
def stored_schedule(snap):
    out, by_id = [], snap.teams.drop(columns="team_id").to_dict("index")
    for game in rows(snap.games):
        chance, home, away = None, by_id.get(game["home_id"]), by_id.get(game["away_id"])
        neutral = bool(game["neutral"]) if "neutral" in game else logic.is_neutral(game["note"])
        if game["state"] == "pre" and home and away:
            chance = logic.win_chance(home, away, neutral, snap.league.rules)
        out.append({**game, "home_chance": chance, "neutral": neutral, "time_tbd": bool(game.get("time_tbd"))})
    return out


def schedule(snap):
    """Every game, with current scores for those the stored data has no result for."""
    stored = stored_schedule(snap)
    games = snap.league.scoreboard.update(stored)
    if games is stored:
        return stored
    return [{**g, "final": g["state"] == "post" and (g["detail"] or "").startswith("Final"),
             "home_chance": g["home_chance"] if g["state"] == "pre" else None} for g in games]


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
    shots = snap.player_shots(player_id)
    zones = logic.zone_shooting(shots)
    neutral = {g["game_id"]: g["neutral"] for g in stored_schedule(snap)}
    zones["league_pct"] = snap.league_zones["pct"]
    return {
        "player_id": player_id, "name": bio["name"] if bio else averages["player_name"],
        "team_id": (bio or averages)["team_id"], "bio": bio, "averages": averages,
        "log": [{**g, "neutral": neutral[g["game_id"]]} for g in rows(logic.game_log(snap.player_games, snap.games, player_id, snap.league.rules))],
        "shots": rows(shots[["x", "y", "made"]]), "zones": rows(zones.reset_index()),
    }


def leaders(snap, stat, min_games=None):
    minimum = snap.default_min_games if min_games is None else min_games
    ranked = logic.leaders(snap.averages, stat, minimum, snap.league.rules)
    return {"stat": stat, "min_games": minimum, "max_games": int(snap.averages["GP"].max()) if len(snap.averages) else 1,
            "min_makes": snap.league.rules.min_makes.get(stat), "players": [_averages(p) for p in rows(ranked)]}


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


def tournament(snap):
    games = snap.league.scoreboard.update(rows(snap.tables["tournament"].sort_values("tipoff_et")))
    return {"starts": snap.tournament_start, **logic.tournament_bracket(games)}


@once
def injuries(snap):
    # The injury feed has no player ids, so match on team and name; unmatched names stay unlinked.
    rosters = snap.tables["rosters"].rename(columns={"name": "player_name"})
    return rows(snap.tables["injuries"].merge(
        rosters[["team_id", "player_name", "player_id"]], on=["team_id", "player_name"], how="left"))


@once
def transactions(snap):
    # The log uses NBA.com's player ids, so link by name to anyone with a page. A name two players share stays unlinked.
    known = pd.concat([snap.tables["rosters"][["name", "player_id"]],
                       snap.player_games[["player_name", "player_id"]].rename(columns={"player_name": "name"})]).drop_duplicates()
    ids = known.groupby(known["name"].map(logic.plain_name))["player_id"].agg(lambda found: found.iloc[0] if found.nunique() == 1 else None)

    out = {}
    for row in rows(snap.tables["transactions"]):
        name = row["player_name"]
        player_id = ids.get(logic.plain_name(name)) if name else None
        out.setdefault(row["transaction_id"], {**row, "moves": []})["moves"].append({
            **row, "name": name or row["asset"], "called_up": bool(row["called_up"]),
            "player_id": None if pd.isna(player_id) else int(player_id)})
    return sorted(out.values(), key=lambda t: t["date"], reverse=True)


def _match(snap, name, season):
    if snap.league.key == "ncaa" and season < snap.season - 8:
        return None  # nobody stays in college that long, and looking through every roster is slow
    return match_player(name, season, snap.tables["rosters"], snap.season)


@once
def history(snap):
    league, badge = snap.league, snap.league.badge
    finals, awards = snap.finals.sort_values("season", ascending=False), snap.awards
    by_season = {key: rows(group) for key, group in awards.groupby(["season", "award"])}
    games = {season: rows(group) for season, group in snap.finals_games.groupby("season")}

    def cards(titles, season):
        return [{"key": award, "title": title, "winners": [
                    {**w, "badge": badge(w["team"], w["team_id"]), "name": names.without_accents(w["winner"]), "detail": w["detail"].split(" · ")[0],
                     "player_id": None if award == league.coach_award else _match(snap, w["winner"], season)}
                    for w in by_season[season, award]]}
                for award, title in titles.items() if (season, award) in by_season]

    def finalist(row, side):
        return {"name": row[side], "badge": badge(row[side], row[f"{side}_id"]), "team_id": row[f"{side}_id"], "seed": str(row[f"{side}_seed"]),
                "coach": row[f"{side}_coach"]}

    seasons, records = [], rows(finals)
    for row in records:
        season = row["season"]
        # Counted by franchise, so the Lakers’ Minneapolis titles are included.
        key = "champion" if row["champion_id"] is None else "champion_id"
        number_won = sum(r[key] == row[key] and r["season"] <= season and not r.get("vacated") for r in records)
        seasons.append({
            "season": season, "label": season_name(season), "champion": finalist(row, "champion"),
            "runner_up": finalist(row, "runner_up"), "wins": row["wins"], "losses": row["losses"],
            "title_number": 0 if row.get("vacated") else number_won, "vacated": bool(row.get("vacated")), "note": league.notes.get(season), "games": [{**g, "date": " ".join(g["date"].split()[::-1])} for g in games[season]],
            "awards": cards(league.awards, season), "leaders": cards(league.leaders, season)})
    return {"seasons": seasons}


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


# Record: (column of a game's statistics, average that decides the season's title).
STATISTICS = {
    "Points": ("points", "PPG"), "Rebounds": ("rebounds", "RPG"), "Assists": ("assists", "APG"),
    "Steals": ("steals", "SPG"), "Blocks": ("blocks", "BPG"), "Three-pointers": ("fg3m", None),
}


@once
def records(snap):
    league, table = snap.league, snap.records
    lines = logic.counted_lines(snap.player_games, snap.tables["games"], league.rules)
    codes = {} if league.key == "nba" else dict(zip(snap.teams["name"], snap.teams["abbreviation"]))

    def code(team):
        return codes.get(team, team) if codes else names.code(team)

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
        return {"team_id": row["team_id"], "badge": league.badge(row["team"], row["team_id"])}

    def describe_game(row):
        return {"name": names.without_accents(row["name"]), "player_id": active(row), **team_of(row),
                "game": {"team": row["team"], "team_code": code(row["team"]), "opponent": row["opponent"],
                         "opponent_code": code(row["opponent"]), "date": row["date"]}}

    def describe_career(row):
        return {"name": names.without_accents(row["name"]), "player_id": active(row), **team_of(row), "note": row["detail"],
                "full_note": f'{row["detail"]}. ' + (f'Longest with the {row["team"]}.' if league.key == "nba" else f'Played for {row["team"].replace(" / ", ", then ")}.')}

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
            team_id = None if pd.isna(ids[team]) else int(ids[team])
            return {"name": names.without_accents(row["name"]), "player_id": id_of(row), "badge": league.badge(team, team_id),
                    "team_id": team_id, "note": _years(row["seasons"]),
                    "full_note": ", ".join(map(season_name, row["seasons"]))}
        return describe

    def describe_franchise(row):
        known = row["team_id"] in snap.teams.index
        return {"name": snap.teams.loc[row["team_id"], "full_name"] if known else row["name"], "team_id": row["team_id"],
                "badge": league.badge(row["name"], row["team_id"]) if not known else None, "note": f'{row["appearances"]} {league.appearances}', "links_to_team": known}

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
        return [ranking(record, group, describe, league.record_since.get(record) if kind != "team" else None,
                        this_season(record), per_player)
                for record, group in table[table["kind"] == kind].groupby("record", sort=False)]

    def award(key, title):
        won = snap.awards[snap.awards["award"] == key].sort_values("season")
        # A player who changed his name is listed under the later one.
        won = won.assign(name=won["winner"].replace(logic.RENAMED), team=won["team"].str.split(" / ").str[-1])
        def link(row):
            return None if key == league.coach_award else _match(snap, row["name"], row["seasons"][0])
        average = STATISTICS[key][1] if key in STATISTICS else None
        if average:
            leaders = rows(logic.leaders(snap.averages, average, snap.default_min_games, league.rules).head(1))
            now = [{"label": "Leading now", "value": f'{p[average]:.1f}', "name": p["player_name"],
                    "player_id": p["player_id"], "team_id": p["team_id"]} for p in leaders]
        else:
            now = [{"label": f"{season_name(latest)} winner", "value": "", "name": names.without_accents(w["name"]),
                    "player_id": None if key == league.coach_award else _match(snap, w["name"], latest), "team_id": w["team_id"]}
                   for w in rows(won[won["season"] == latest])]
        first = int(won["season"].min())
        return ranking(title, logic.award_counts(snap.awards, key), describe_winner(won, link),
                       first if first > league.first_season else None, now[0] if now else None)

    # A title that was taken away counts for nobody.
    standing = snap.finals[~snap.finals["vacated"]] if "vacated" in snap.finals else snap.finals
    titles = logic.titles_by_franchise(standing).rename(columns={"titles": "value"})
    titles = titles[titles["value"] > 1].copy()
    titles["rank"] = titles["value"].rank(method="min", ascending=False).astype(int)
    champions = standing.rename(columns={"champion": "team", "champion_id": "team_id"}).assign(
        name=standing["champion_coach"]).sort_values("season")
    last = rows(champions)[-1]
    champion = {"label": f'{season_name(last["season"])} champion', "value": "", "team_id": last["team_id"]}
    repeat = [award(key, title) for key, title in league.repeat_awards.items()]
    repeat.append(ranking(league.champion_titles[0], logic.count_wins(champions["name"], champions["season"]),
                          describe_winner(champions), this_season={**champion, "name": last["name"]}))
    repeat.append(ranking(league.champion_titles[1], titles, describe_franchise, this_season={**champion, "name": last["team"]}))

    as_of = _long_date(table["as_of"].iloc[0])
    views = [("game", "Single game", stored("game", describe_game, season_high, per_player=True)),
             ("career", "Career", stored("career", describe_career, season_total)),
             ("team", "Team seasons", stored("team", describe_team, team_now)),
             ("awards", "Awards and titles", repeat)]
    return [{"key": key, "label": label, "rankings": rankings, "note": league.record_notes[key].format(as_of=as_of)}
            for key, label, rankings in views if rankings]
