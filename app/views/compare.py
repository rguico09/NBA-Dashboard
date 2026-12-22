import pandas as pd
import streamlit as st

import data
from components import ui
from logic import HELP, STATS, leaders

st.markdown("""
<style>
.cmp { display:grid; grid-template-columns:3.6rem 1fr 3.6rem 1fr 3.6rem; gap:.6rem; align-items:center;
  max-width:820px; margin:0 auto; padding:.45rem 0; border-bottom:1px solid var(--line); }
.cmp .v { font:600 1.35rem/1.2 'Barlow Condensed',sans-serif; text-align:center; color:var(--muted); }
.cmp .v.best { color:var(--maple); }
.cmp .s { text-align:center; color:var(--muted); font-size:.9rem; }
.bar { height:8px; display:flex; background:var(--card); border-radius:2px; }
.bar i { background:#59636c; border-radius:2px; } .bar i.best { background:var(--maple); }
.bar.a { justify-content:flex-end; }
</style>""", unsafe_allow_html=True)

st.title("Compare players")
teams = data.teams()
players = data.averages().sort_values("PPG", ascending=False).set_index("player_id")
labels = {
    pid: f'{p["player_name"]} ({teams.loc[p["team_id"], "abbreviation"]})' for pid, p in players.iterrows()
}
options = list(labels)
# Start with the league's top two scorers who have played enough games.
top_two = leaders(data.averages(), "PPG", data.default_min_games())["player_id"].head(2).map(options.index)
left, right = st.columns(2)
first = players.loc[left.selectbox("First player", options, index=int(top_two[0]), format_func=labels.get)]
second = players.loc[right.selectbox("Second player", options, index=int(top_two[1]), format_func=labels.get)]

rows = '<div class="trow" style="max-width:820px;margin:0 auto;justify-content:space-between">' + "".join(
    ui.player_link(p.name, f'<span class="tname">{ui.text(p["player_name"])}</span>') for p in (first, second)
) + "</div>"
for stat in ["GP", *STATS]:
    a, b = first[stat], second[stat]
    known = pd.notna(a) and pd.notna(b)
    lower_wins = stat == "TOPG"
    a_best = known and stat != "GP" and (a < b if lower_wins else a > b)
    b_best = known and stat != "GP" and (b < a if lower_wins else b > a)
    top = max([v for v in (a, b) if pd.notna(v)], default=0) or 1

    def cell(value, best):
        shown = "–" if pd.isna(value) else f"{value:.0f}" if stat == "GP" else f"{value:.1f}"
        return f'<span class="v{" best" if best else ""}">{shown}</span>'

    def bar(value, best, side):
        width = 0 if pd.isna(value) else 100 * value / top
        return f'<span class="bar {side}"><i class="{"best" if best else ""}" style="width:{width:.0f}%"></i></span>'

    rows += (f'<div class="cmp">{cell(a, a_best)}{bar(a, a_best, "a")}<span class="s">{ui.helped(stat, HELP[stat])}</span>'
             f'{bar(b, b_best, "b")}{cell(b, b_best)}</div>')
ui.html(f'<div style="margin-bottom:.75rem">{rows}</div>')
st.caption("Gold marks the better value. Fewer turnovers is better.")
