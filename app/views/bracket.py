import streamlit as st

import data
from components import ui
from logic import build_bracket

st.markdown("""
<style>
.bracket { display:grid; grid-template-columns:minmax(0,1fr) 120px minmax(0,1fr); gap:1.5rem; align-items:center; }
.conf h3 { padding:0 0 .5rem; margin:0; }
.conf.right h3 { text-align:right; }
.tree { display:flex; gap:24px; }
.right .tree { flex-direction:row-reverse; }
.round { flex:1; min-width:0; display:flex; flex-direction:column; }
.pair { flex:1; display:flex; flex-direction:column; position:relative; }
.cell { flex:1; display:flex; align-items:center; position:relative; padding:.4rem 0; }
.match { width:100%; background:var(--card); border:1px solid var(--line); border-radius:6px; padding:.25rem .55rem; }
.match.tbd { background:none; border:1px dashed var(--line); color:#8a9197; font-size:.85rem;
  text-align:center; padding:.6rem 0; }
.match .trow { line-height:1.8; gap:.4rem; }
.match .seed { color:var(--muted); width:1ch; font-variant-numeric:tabular-nums; }
.match .prov { color:var(--maple); }
.pair.join::after { content:""; position:absolute; top:25%; bottom:25%; right:-12px; width:12px;
  border:1px solid #59636c; border-left:0; }
.cell.in::before { content:""; position:absolute; top:50%; left:-12px; width:12px; border-top:1px solid #59636c; }
.finals { text-align:center; }
.playin { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:.75rem; margin-bottom:1rem; }
@media (min-width:1001px) {
  .right .pair.join::after { right:auto; left:-12px; border:1px solid #59636c; border-right:0; }
  .right .cell.in::before { left:auto; right:-12px; }
}
@media (max-width:1000px) {
  .bracket { grid-template-columns:minmax(0,1fr); }
  .right .tree { flex-direction:row; } .conf.right h3 { text-align:left; }
  .playin { grid-template-columns:minmax(0,1fr); }
}
@media (max-width:640px) { .tree .match .end { display:none; } }
</style>""", unsafe_allow_html=True)

TBD = '<div class="match tbd">TBD</div>'


def team_line(slot, name="abbreviation"):
    team = slot["team"]
    mark = " prov" if slot["provisional"] else ""
    return ui.team_link(team, f'<div class="trow"><span class="seed{mark}">{slot["seed"]}</span>'
                              f'{ui.logo(team, 22)}<span class="tname">{ui.text(team[name])}</span>'
                              f'<span class="end muted">{ui.record(team)}</span></div>')


def conference_tree(name, bracket, side):
    matches = [f'<div class="cell"><div class="match">{team_line(a)}{team_line(b)}</div></div>'
               for a, b in bracket["first_round"]]
    first = "".join(f'<div class="pair join">{"".join(matches[i:i + 2])}</div>' for i in (0, 2))
    waiting = f'<div class="cell in">{TBD}</div>'
    return (f'<div class="conf {side}"><h3>{name}</h3><div class="tree"><div class="round">{first}</div>'
            f'<div class="round"><div class="pair join">{waiting * 2}</div></div>'
            f'<div class="round"><div class="pair">{waiting}</div></div></div></div>')


def play_in(name, bracket):
    cards = ""
    for game in bracket["play_in"]:
        lines = "".join(
            f'<div class="trow muted">{t}</div>' if isinstance(t, str)
            else team_line({**t, "provisional": False}, "name") for t in game["teams"])
        cards += f'<div class="card"><div class="meta">{game["label"]}</div>{lines}</div>'
    st.subheader(name)
    ui.html(f'<div class="playin">{cards}</div>')


teams = data.teams()
brackets = {}
for conference in ("West", "East"):
    rows = teams[teams["conference"] == conference].to_dict("records")
    brackets[conference] = build_bracket({t["seed"]: t for t in rows})

st.title("If the season ended today")
updated = data.last_updated()
st.caption(f"Based on standings as of {updated:%B} {updated.day}. Each side runs from the "
           "first round to the conference finals.")
ui.html(f"""<div class="bracket">{conference_tree("West", brackets["West"], "left")}
    <div class="finals"><h3>NBA Finals</h3>{TBD}</div>
    {conference_tree("East", brackets["East"], "right")}</div>
    <div class="key"><span><i style="background:var(--maple)"></i>Seeds 7 and 8 (gold numbers) are
    provisional. The play-in decides them.</span></div>""")

st.header("Play-in tournament")
for conference in ("West", "East"):
    play_in(conference, brackets[conference])
