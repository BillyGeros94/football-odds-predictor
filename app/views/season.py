"""Table: the league table today and each club's chances of every finish, from playing the rest of the season
many times with the model. A club opens its team page."""
import streamlit as st

import data
import v2
from style import LEAGUES
from src.simulate import N_SIMS

CSS = """<style>
.st-key-tbl { gap: 0; }
.v-trow, .v-thd { grid-template-columns: 30px minmax(0, 1fr) 40px 48px 44px repeat(var(--cols), 66px); }
/* phones: played and goal difference make way, so every chance stays on screen */
@media (max-width: 620px) {
  .v-trow, .v-thd { grid-template-columns: 20px minmax(0, 1fr) 28px repeat(var(--cols), 48px); gap: 6px; padding: 9px 2px; }
  .v-trow .wide, .v-thd .wide { display: none; }
  .v-trow { font-size: 14px; }
  .v-pc span { min-width: 0; width: 100%; padding: 2px 4px; font-size: 13px; }
}
/* the smallest phones: a small crest, narrower chance columns, a size smaller; a long name may take two lines but
   never breaks inside a word (2026-12-15: the crests were hidden here, and "Middlesbrough" would split) */
@media (max-width: 400px) {
  .v-trow, .v-thd { grid-template-columns: 16px minmax(0, 1fr) 24px repeat(var(--cols), 38px); gap: 4px; }
  .v-trow .v-club { gap: 5px; }
  .v-trow .v-club img.crest, .v-trow .v-club .v-cr { width: 14px !important; height: 14px !important; flex: 0 0 14px; }
  .v-trow .v-club span { white-space: normal; line-height: 1.2; font-size: 12.5px; overflow-wrap: normal;
    word-break: normal; hyphens: auto; }
  .v-trow, .v-thd { font-size: 13px; }
  .v-pc span { font-size: 11.5px; padding: 2px 2px; }
}
</style>"""

# Lines under the places that decide something: the top four and the drop in the Premier League; promotion, the
# play-offs and the drop in the Championship
CUTS = {"E0": [4, 17], "E1": [2, 6, 21]}
COLUMNS = {"E0": [("p_title", "Title"), ("p_top4", "Top 4"), ("p_relegation", "Down")],
           "E1": [("p_title", "Title"), ("p_promotion", "Top 2"), ("p_playoffs", "Play-offs"), ("p_relegation", "Down")]}


def share(x):
    return "–" if x <= 0 else "<1%" if x < 0.005 else ">99%" if x > 0.995 else f"{x * 100:.0f}%"


st.markdown(CSS, unsafe_allow_html=True)
try:
    latest = data.simulation_latest()
except Exception:   # the table does not exist until the first simulation run
    latest = None
if latest is None or latest.empty:
    v2.head("Season", "Season chances", lede="The first simulation runs with the next update after new results.")
    st.stop()

code = st.session_state.get("table_league", "E0")
season = str(latest["season"].iloc[0]) if "season" in latest else ""
v2.head(f"Season 20{season[:2]}/{season[2:]} · {LEAGUES[code]}" if season else LEAGUES[code], "Season chances",
        lede=f"The table today, and how often each club finishes where, when the rest of the season is played "
             f"{N_SIMS:,} times with the model.")
code = v2.switch("tlg", v2.league_options(with_all=False), "table_league", "E0")

table = latest[latest["league"] == code].copy()
if table.empty:
    st.markdown(f'<p class="v-lede">{LEAGUES[code]} not simulated in this run, usually because not every team has '
                "played yet.</p>", unsafe_allow_html=True)
    st.stop()

gd = data.goal_difference()
table["gd"] = table["team"].map(gd).fillna(0).astype(int)
table = table.sort_values(["points", "gd", "team"], ascending=[False, False, True]).reset_index(drop=True)
cols = COLUMNS[code]

with st.container(key="tbl"):
    st.markdown(f'<div class="v-thd" style="--cols:{len(cols)}"><span>#</span><span>Club</span><span class="n wide">Pl</span>'
                '<span class="n wide">GD</span><span class="n">Pts</span>'
                + "".join(f'<span class="n">{name}</span>' for _, name in cols) + "</div>", unsafe_allow_html=True)
    for i, r in table.iterrows():
        pcs = "".join(f'<span class="v-pc"><span style="--w:{r[c] * 100:.1f}%">{share(r[c])}</span></span>'
                      for c, _ in cols)
        row = (f'<div class="v-trow{" cut" if i + 1 in CUTS[code] else ""}" style="--cols:{len(cols)}">'
               f'<span class="pos">{i + 1}</span><span class="v-club">{v2.crest(r["team"], 20)}<span>{v2.esc(r["team"])}'
               f'</span></span><span class="n wide">{r["played"]}</span><span class="n wide">{r["gd"]:+d}</span>'
               f'<span class="n">{r["points"]}</span>{pcs}</div>').replace(">+0<", ">0<")
        chances = ", ".join(f"{name} {share(r[c])}" for c, name in cols)
        v2.linked(f"t{i}", row, "team", {"team": v2.slug(r["team"])},
                  f"{i + 1}. {r['team']}, {r['points']} points. {chances}. Open the team page")

run_at = latest["run_at"].max()
st.markdown(f'<p class="v-note">Simulated {run_at:%d %b %Y, %H:%M} UTC. Each remaining match is played with the '
            "model's probabilities. Ratings and form stay as they are now; ties on points are broken by current goal "
            "difference, then at random; points deductions are not included; the play-off final is not simulated. "
            "Open a club for its rating history and how its chances have moved.</p>", unsafe_allow_html=True)
