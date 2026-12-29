"""Turns NBA.com's log of player movement, which is written in sentences, into rows for the transactions table."""

import re
from datetime import date

URL = "https://stats.nba.com/js/data/playermovement/NBA_Player_Movement.json"
TWO_WAY = "Two-Way Contract"
LONGEST_TWO_WAY = 731  # days. They last two seasons at most.

# "Utah Jazz signed guard Cam Thomas to a Rest-of-Season Contract."
# "Denver Nuggets received draft consideration from Cleveland Cavaliers."
SENTENCE = re.compile(
    r"^(?P<team>.+?) (?P<kind>re-signed|signed|waived|claimed|received|converted the contract of) +"
    r"(?:(?P<position>(?:guard|forward|center)(?:-(?:guard|forward|center))?) )?(?P<what>.+?)"
    r"(?: to an? (?P<contract>.+)| off waivers| from (?P<source>[A-Z0-9].+))?\.$")
KINDS = {"received": "trade", "converted the contract of": "converted"}


def shape_transactions(log, team_ids, since):
    """A row for each player or asset that moved from `since` on, newest first. `team_ids` is keyed by full name.

    The whole log is read, because a call-up is only recognised by the two-way contract the player had before it.
    """
    rows, two_way = [], {}  # player: (team, date) of the two-way contract they are on
    for item in sorted(log, key=lambda item: (item["TRANSACTION_DATE"], item["GroupSort"])):
        day, player = item["TRANSACTION_DATE"][:10], item["PLAYER_ID"]
        match = SENTENCE.match(item["TRANSACTION_DESCRIPTION"])
        if not match:
            if day >= since:
                raise ValueError(f"cannot read {item['TRANSACTION_DESCRIPTION']!r}")
            continue
        kind, contract = KINDS.get(match["kind"], match["kind"]), match["contract"]

        called_up = False
        if player:
            before = two_way.pop(player, None)
            if kind == "trade" and before:
                two_way[player] = (match["team"], before[1])
            elif contract == TWO_WAY:
                two_way[player] = (match["team"], day)
            elif kind in ("signed", "re-signed", "converted") and before and before[0] == match["team"]:
                called_up = (date.fromisoformat(day) - date.fromisoformat(before[1])).days <= LONGEST_TWO_WAY

        if day >= since:
            rows.append({
                "transaction_id": item["GroupSort"],  # shared by everything in one trade
                "date": day,
                "kind": kind,
                "team_id": team_ids[match["team"]],
                "from_team_id": team_ids[match["source"]] if match["source"] else None,
                "player_name": match["what"] if player else None,  # None for draft picks and cash
                "asset": None if player else match["what"],
                "position": match["position"],
                "contract": contract,
                "called_up": int(called_up),
            })
    return rows[::-1]
