"""Reading NBA.com's log of player movement."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
from transactions import shape_transactions  # noqa: E402

TEAMS = {"Utah Jazz": 26, "Denver Nuggets": 7}


def log(*items):
    return [{"TRANSACTION_DATE": f"{day}T00:00:00", "TRANSACTION_DESCRIPTION": text, "PLAYER_ID": player, "GroupSort": f"Move {i}"}
            for i, (day, player, text) in enumerate(items)]


def shape(*items, since="2026-07-01"):
    return shape_transactions(log(*items), TEAMS, since)


def test_sentences_are_split_into_their_parts():
    trade, pick, cut = shape(
        ("2026-12-01", 1.0, "Utah Jazz waived guard Gary Trent Jr.."),
        ("2026-12-02", 0.0, "Utah Jazz received draft consideration from Denver Nuggets."),
        ("2026-12-03", 2.0, "Denver Nuggets received forward-center Kel'el Ware from Utah Jazz."))
    assert (cut["kind"], cut["player_name"], cut["position"], cut["team_id"]) == ("waived", "Gary Trent Jr.", "guard", 26)
    assert (pick["player_name"], pick["asset"], pick["from_team_id"]) == (None, "draft consideration", 7)
    assert (trade["kind"], trade["player_name"], trade["position"]) == ("trade", "Kel'el Ware", "forward-center")


@pytest.mark.parametrize("after, expected", [
    ([(1.0, "Utah Jazz re-signed guard A B to a Rest-of-Season Contract.")], 1),
    ([(1.0, "Utah Jazz converted the contract of guard A B to an NBA Contract.")], 1),
    ([(1.0, "Utah Jazz re-signed guard A B to a Two-Way Contract.")], 0),
    ([(1.0, "Denver Nuggets signed guard A B to a Contract.")], 0),
    ([(1.0, "Utah Jazz waived guard A B."), (1.0, "Utah Jazz signed guard A B to a Contract.")], 0),
    ([(1.0, "Denver Nuggets received guard A B from Utah Jazz."), (1.0, "Denver Nuggets signed guard A B to a Contract.")], 1),
])
def test_a_call_up_follows_a_two_way_contract_with_the_same_team(after, expected):
    # The two-way contract is from before the days that are kept.
    before = ("2026-02-01", 1.0, "Utah Jazz signed guard A B to a Two-Way Contract.")
    rows = shape(before, *[(f"2026-12-0{i}", player, text) for i, (player, text) in enumerate(after, 1)])
    assert len(rows) == len(after) and rows[0]["called_up"] == expected


def test_a_sentence_it_cannot_read_is_an_error_only_when_it_would_be_shown():
    assert shape(("2020-01-01", 1.0, "Something new happened")) == []
    with pytest.raises(ValueError, match="Something new"):
        shape(("2026-12-01", 1.0, "Something new happened"))
