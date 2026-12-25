"""A player's shots drawn on a half court, with shooting by area next to it."""

import numpy as np
import pandas as pd
import streamlit as st

from components import ui
from logic import HOOP_X, zone_shooting

DEPTH = 32  # feet out from the hoop that the chart shows

# The court in feet with the hoop at (0, 0), seen facing the hoop: baseline, sidelines, lane,
# free throw circle, restricted area, three-point line, backboard and rim.
COURT = """
M-25 -5.25H25 M-25 -5.25V32 M25 -5.25V32
M-8 -5.25V13.75H8V-5.25 M-6 13.75A6 6 0 0 0 6 13.75
M-4 -1.25V0A4 4 0 0 0 4 0V-1.25
M-22 -5.25V8.95A23.75 23.75 0 0 0 22 8.95V-5.25
M-3 -1.25H3 M-.75 0A.75 .75 0 1 0 .75 0A.75 .75 0 1 0 -.75 0
"""

CSS = """
<style>
.court { display:block; width:100%; max-width:640px; height:auto; background:var(--card); border-radius:6px; }
.court path { fill:none; }
.court .lines { stroke:#59636c; stroke-width:.2; }
.court .miss, .shotkey .miss { stroke:#8b949c; stroke-width:.2; }
.court .make, .shotkey .make { stroke:var(--maple); stroke-width:.85; stroke-linecap:round; }
.court .miss, .court .make { opacity:.8; }
.shotkey { display:flex; gap:1.25rem; color:var(--muted); font-size:.9rem; margin:.5rem 0; }
.shotkey span { display:flex; align-items:center; gap:.4rem; }
.shotkey svg { width:14px; height:14px; } .shotkey path { fill:none; }
</style>"""


def _court(shots):
    # Positions are whole feet, so shots from one spot are spread out slightly to stay visible.
    # The fixed seed keeps every shot in the same place each time the page is drawn.
    nudge = np.random.default_rng(0).uniform(-0.45, 0.45, (len(shots), 2))
    points = pd.DataFrame({
        "x": (shots["x"] - HOOP_X + nudge[:, 0]).clip(-24.6, 24.6),
        "y": (shots["y"] + nudge[:, 1]).clip(lower=-4.8), "made": shots["made"] == 1})
    makes = "".join(f"M{p.x:.1f} {p.y:.1f}h.01" for p in points[points["made"]].itertuples())
    misses = "".join(f"M{p.x - .3:.1f} {p.y - .3:.1f}l.6 .6m0 -.6l-.6 .6"
                     for p in points[~points["made"]].itertuples())
    return (f'<path class="lines" d="{" ".join(COURT.split())}"></path>'
            f'<path class="miss" d="{misses}"></path><path class="make" d="{makes}"></path>')


def _zone_table(zones, league):
    body = ""
    for zone, row in zones.iterrows():
        pct = "–" if pd.isna(row["pct"]) else f'{row["pct"]:.1f}'
        average = league.loc[zone, "pct"]
        body += (f'<tr><td class="l">{zone}</td><td>{row["made"]:.0f}-{row["attempts"]:.0f}</td><td>{pct}</td>'
                 f'<td>{"–" if pd.isna(average) else f"{average:.1f}"}</td><td>{row["share"]:.0f}%</td></tr>')
    headings = [("FG", "Field goals made-attempted"), ("FG%", "Field goal percentage from this area"),
                ("NBA", "League field goal percentage from this area"), ("Shots", "Share of this player's shots")]
    head = "".join(f"<th>{ui.helped(label, meaning)}</th>" for label, meaning in headings)
    ui.html(f'<div class="scroll"><table class="st"><thead><tr><th class="l">Area</th>{head}</tr></thead>'
            f"<tbody>{body}</tbody></table></div>")


def show(shots, league, name):
    if shots.empty:
        ui.html('<div class="empty">No shots recorded this season.</div>')
        return
    st.markdown(CSS, unsafe_allow_html=True)
    shown = shots[shots["y"] <= DEPTH - 0.5]
    chart, table = st.columns([3, 2], gap="large")
    with chart:
        label = f'Shot chart for {ui.text(name)}: {int(shots["made"].sum())} makes from {len(shots)} shots'
        ui.html(f'<svg class="court" viewBox="-25.2 -5.45 50.4 {DEPTH + 5.45}" role="img" aria-label="{label}">'
                f"{_court(shown)}</svg>"
                '<div class="shotkey"><span><svg viewBox="-.7 -.7 1.4 1.4"><path class="make" d="M0 0h.01"></path></svg>'
                'Made</span><span><svg viewBox="-.7 -.7 1.4 1.4"><path class="miss" d="M-.4 -.4l.8 .8m0 -.8l-.8 .8">'
                "</path></svg>Missed</span></div>")
        far = len(shots) - len(shown)
        note = f" {far} longer {'shot is' if far == 1 else 'shots are'} not drawn." if far else ""
        st.caption(f"Seen facing the hoop. Positions are accurate to about a foot.{note}")
    with table:
        _zone_table(zone_shooting(shots), league)
        st.caption("Regular season only. End-of-quarter heaves are left out because they do not count "
                   "as a player's attempts.")
