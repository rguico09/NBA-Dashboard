"""Favourite teams, kept in data/favourites.json so they survive restarts and data refreshes."""

import json

import streamlit as st

from data import DATA

PATH = DATA / "favourites.json"


def load():
    """The favourite team ids, or an empty set when none are saved or the file is unreadable."""
    try:
        return {int(team_id) for team_id in json.loads(PATH.read_text())}
    except (OSError, ValueError, TypeError):
        return set()


def toggle(team_id):
    # Write to a second file first, so an interrupted save cannot lose the existing list.
    draft = PATH.with_suffix(".tmp")
    draft.write_text(json.dumps(sorted(load() ^ {int(team_id)})))
    draft.replace(PATH)


def star(team):
    """A star button that adds or removes a team. The CSS in ui.py draws the star over the label."""
    team_id = int(team["team_id"])
    saved = team_id in load()
    label = f"Remove {team['full_name']} from favourites" if saved else f"Add {team['full_name']} to favourites"
    st.button(label, key=f"fav_{team_id}", type="primary" if saved else "tertiary",
              on_click=toggle, args=(team_id,))
