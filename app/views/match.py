"""One match, opened from Matches: the model's chances on a pitch, its pick against the bookmakers, a thousand
matches played from those chances, why the model leans the way it does, the history and both teams' ratings."""
import json

import altair as alt
import pandas as pd
import streamlit as st

import data
import v2
from style import COLOURS, LEAGUES

PITCH = ('<svg viewBox="0 0 1000 520" preserveAspectRatio="none" aria-hidden="true"><rect x="6" y="6" width="988" '
         'height="508" rx="6"/><line x1="500" y1="6" x2="500" y2="514"/><circle cx="500" cy="260" r="74"/>'
         '<rect x="6" y="130" width="150" height="260"/><rect x="6" y="196" width="50" height="128"/>'
         '<rect x="844" y="130" width="150" height="260"/><rect x="944" y="196" width="50" height="128"/></svg>')

# The zones grow from thirds to the model's chances and the numbers count up
GROW = """
requestAnimationFrame(() => requestAnimationFrame(() => {
  root.querySelectorAll('.v-zones div, .v-plab div').forEach((el, i) => { el.style.width = D.w[i % 3] + '%'; });
  root.querySelectorAll('.v-plab b').forEach((b) => {
    const n = +b.dataset.n, t0 = performance.now();
    const tick = (t) => { const p = reduce ? 1 : Math.min(1, (t - t0) / 1000);
      b.textContent = Math.round(n * (1 - (1 - p) ** 3)) + '%'; if (p < 1) requestAnimationFrame(tick); };
    requestAnimationFrame(tick);
  });
}));
const ball = root.querySelector('.v-ball'), k = D.w.indexOf(Math.max(...D.w));
if (ball && !reduce) {
  setTimeout(() => {
    if (!root.isConnected) return;
    ball.classList.add('in');
    if (k === 1) { ball.classList.add('hop'); return; }
    setTimeout(() => {
      ball.style.left = k === 0 ? '3.2%' : '96.8%';
      setTimeout(() => root.querySelector(k === 0 ? '.v-net.l' : '.v-net.r').classList.add('hit'), 900);
    }, 350);
  }, 1000);
}
"""

# A thousand matches drawn from the model's chances, ten to a square
SIMULATE = """
const bins = root.querySelector('.v-bins'), btn = root.querySelector('.v-btn'), out = root.querySelector('.v-verdict');
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
let timer = 0;
const draw = (c) => { bins.innerHTML = D.names.map((n, j) => `<div class="v-bin ${j === D.k ? 'h' : ''}"><div class="sq">`
  + '<i></i>'.repeat(Math.round(c[j] / 10)) + `</div><div class="n"><span>${esc(n)}</span><b>${c[j]}</b></div></div>`).join(''); };
draw([0, 0, 0]);
btn.addEventListener('click', () => {
  clearInterval(timer);
  const c = [0, 0, 0], p = D.p;
  btn.textContent = 'Playing…';
  timer = setInterval(() => {
    if (!root.isConnected) { clearInterval(timer); return; }
    for (let i = 0; i < (reduce ? 1000 : 25) && c[0] + c[1] + c[2] < 1000; i++) {
      const r = Math.random(); c[r < p[0] ? 0 : r < p[0] + p[1] ? 1 : 2]++; }
    draw(c);
    const n = c[0] + c[1] + c[2];
    out.textContent = `${n} matches played…`;
    if (n >= 1000) {
      clearInterval(timer); btn.textContent = 'Play again';
      const won = c[D.k], v = Math.round(p[D.k] * 100);
      out.textContent = won < 500
        ? `${D.pick}: ${won} of 1,000. Even as the pick, it failed to happen ${1000 - won} times. At ${v}%, it does not happen more often than it does.`
        : `${D.pick}: ${won} of 1,000. The model says ${v}%; play again and the count moves around it.`;
    }
  }, 40);
});
"""


def neighbours(matches, m):
    """The matches in the order Matches lists them (the chosen league's, if this match is in it), and where this
    one sits among them."""
    league = st.session_state.get("league", "all")
    shown = matches if league == "all" or m["league"] != league else matches[matches["league"] == league]
    # Matches still to come first, then the ones under way, as on Matches
    now = pd.Timestamp.now(tz="UTC")
    shown = shown.assign(started=shown["kickoff"].notna() & (shown["kickoff"] <= now))
    shown = shown.sort_values(["started", "match_date", "kickoff", "home"], na_position="last").reset_index(drop=True)
    ids = [v2.match_id(r) for _, r in shown.iterrows()]
    return ids, ids.index(v2.match_id(m))


def bookmakers(m):
    """The bookmakers' average odds as probabilities, with their margin taken out; None if there are no odds."""
    odds = [m["avg_home"], m["avg_draw"], m["avg_away"]]
    if any(pd.isna(o) or o <= 1 for o in odds):
        return None
    inv = [1 / o for o in odds]
    return [x / sum(inv) for x in inv]


def head_to_head(m):
    meetings = data.head_to_head(m["home"], m["away"])
    if meetings.empty:
        return ('<p class="v-lede">First meeting in this data, which covers the Premier League and Championship since '
                "2015/16.</p>")
    last = meetings.tail(10)

    def outcome(r):   # from this match's home side
        mine, theirs = ((r["home_goals"], r["away_goals"]) if r["home"] == m["home"]
                        else (r["away_goals"], r["home_goals"]))
        return "W" if mine > theirs else "L" if mine < theirs else "D"

    res = [outcome(r) for _, r in last.iterrows()]
    n = len(meetings)
    def line(r):
        return v2.esc(f"{r.home} {r.home_goals}–{r.away_goals} {r.away}")

    dots = "".join(f'<span class="v-hd {x}" title="{line(r)}">{x}</span>' for x, r in zip(res, last.itertuples()))
    rows = "".join(f'<div class="v-mt"><span>{pd.Timestamp(r.match_date):%b %Y}</span><span>{line(r)}</span></div>'
                   for r in last.iloc[::-1].head(5).itertuples())
    here = meetings[meetings["home"] == m["home"]]
    here_note = ""
    if not here.empty:
        h = here.iloc[-1]
        season = f"20{h['season'][:2]}/{h['season'][2:]}"
        here_note = (f'<p class="v-note">Last time at {v2.esc(m["home"])}: {v2.esc(m["home"])} {h["home_goals"]}–'
                     f'{h["away_goals"]} {v2.esc(m["away"])}, {season}.</p>')
    return (f'<p class="v-lede">{n} meeting{"" if n == 1 else "s"} in the Premier League and Championship since 2015/16. '
            f'The last {len(last)}, from {v2.esc(m["home"])}\'s side, oldest first: {res.count("W")} won, '
            f'{res.count("D")} drawn, {res.count("L")} lost.</p><div class="v-hh">{dots}</div>'
            f'<div style="margin-top:16px">{rows}</div>{here_note}')


SHORT = [("Home advantage", "Home advantage"), ("Rating gap", "Rating gap"),
         ("Home side's shots on target conceded", "Home: shots faced"), ("Home side's shots on target", "Home: shots"),
         ("Away side's shots on target conceded", "Away: shots faced"), ("Away side's shots on target", "Away: shots")]


def why(m):
    drivers = data.explain(m["home"], m["away"])
    if drivers is None:
        st.markdown('<p class="v-lede">No current form found for one of these teams.</p>', unsafe_allow_html=True)
        return
    drivers["side"] = ["Home" if v > 0 else "Away" for v in drivers["push"]]
    # Short names on the axis so the bars keep their room on a phone; the tooltip gives the full name
    drivers["short"] = [next((s for full, s in SHORT if name.startswith(full)), name) for name in drivers["input"]]
    chart = (
        alt.Chart(drivers)
        .mark_bar(cornerRadius=4, height=16)
        .encode(
            x=alt.X("push:Q", title=f"← {m['away']}  ·  {m['home']} →"),
            y=alt.Y("short:N", sort=None, title=None),
            color=alt.Color("side:N", legend=None, scale=alt.Scale(domain=["Home", "Away"],
                                                                   range=[COLOURS["Model"], COLOURS["Market pre-match"]])),
            tooltip=[alt.Tooltip("input:N", title="Input"), alt.Tooltip("value:N", title="Value"),
                     alt.Tooltip("push:Q", title="Push", format="+.2f")],
        )
        .properties(height=240)
    )
    v2.chart(chart)
    main = drivers.loc[drivers["push"].abs().idxmax()]
    side = m["home"] if main["push"] > 0 else m["away"]
    name = main["input"][0].lower() + main["input"][1:]   # "rating gap (Elo)", keeping Elo's capital
    st.markdown(f'<p class="v-note">The biggest factor is {v2.esc(name)}, which favours '
                f'{v2.esc(side)}. Bars show each input\'s push on the odds of a home win against an away win, from the '
                "logistic regression half of the model; green favours the home side.</p>", unsafe_allow_html=True)


def ratings(m):
    teams = data.teams().set_index("team")
    now_elo = data.team_ratings().set_index("team")["elo"]
    with st.container(key="duo"):
        for side, t in (("h", m["home"]), ("a", m["away"])):
            line = ""
            if t in teams.index:
                hist = data.team_matches(teams.loc[t, "team_id"])
                line = v2.spark(hist.loc[pd.to_datetime(hist["match_date"]) >= "2016-08-01", "elo_after"])
            elo = f"{now_elo[t]:.0f}" if t in now_elo.index else "—"
            v2.linked(f"tile_{side}", f'<div class="v-tile"><span>{v2.esc(t)}</span><b>{elo}</b>{line}'
                      f'<span class="go">Since 2016 · team page →</span></div>', "team", {"team": v2.slug(t)},
                      f"{t}: rating {elo}. Open the team page")


matches = data.upcoming()
wanted = st.query_params.get("m", "")
found = [r for _, r in matches.iterrows() if v2.match_id(r) == wanted]
ids, i = [], 0
if found:
    m = found[0]
    ids, i = neighbours(matches, m)

# The way back, and the pager to the neighbouring matches at the far end of the same line
with st.container(key="mtop", horizontal=True):
    with st.container(key="pill_back", width="content"):
        st.page_link(v2.PAGES["matches"], label="← Matches")
    if ids:
        # Buttons that set the address: a link from this page to itself would change the match but not the
        # address, so a refresh or a shared link would show the wrong one
        def go(match):
            st.query_params["m"] = match

        with st.container(key="pager", horizontal=True):
            st.button("‹", key="prev", help="Previous match", on_click=go, args=(ids[i - 1],))
            st.button("›", key="next", help="Next match", on_click=go, args=(ids[(i + 1) % len(ids)],))
if not found:
    v2.head("Match", "Match not found", lede="It may have been played already. Every match still to come is on "
            "Matches.")
    st.stop()

now = pd.Timestamp.now(tz="UTC")
k, probs = v2.pick_of(m)
w = [round(p * 100) for p in probs]
pick_name = (f"{m['home']} win", "Draw", f"{m['away']} win")[k]
names = [f"{m['home']} win", "Draw", f"{m['away']} win"]

# ---- The duel ----
day = pd.Timestamp(m["match_date"])
with st.container(key="duel"):
    v2.linked("side_h", f'<div class="v-side">{v2.crest(m["home"], 76, "small")}<b>{v2.esc(m["home"])}</b></div>',
              "team", {"team": v2.slug(m["home"])}, f"{m['home']}: open the team page")
    st.markdown(f'<div class="v-mid">{v2.league_img(m["league"], 26)}<span class="k">{v2.kick_time(m)}</span>'
                f'<span>{day:%a} {day.day} {day:%b}</span><span>{v2.esc(v2.status(m["kickoff"], now)[0])}</span></div>',
                unsafe_allow_html=True)
    v2.linked("side_a", f'<div class="v-side">{v2.crest(m["away"], 76, "small")}<b>{v2.esc(m["away"])}</b></div>',
              "team", {"team": v2.slug(m["away"])}, f"{m['away']}: open the team page")
st.markdown(f'<h1 class="v-sr">{v2.esc(m["home"])} v {v2.esc(m["away"])}, {LEAGUES[m["league"]]}</h1>',
            unsafe_allow_html=True)

# ---- The pitch, split by the model's chances ----
label = f"The pitch split by the model's chances: {m['home']} {w[0]}%, draw {w[1]}%, {m['away']} {w[2]}%"
zones = "".join(f'<div class="{"lead" if j == k else ""}" style="width:33.3%"></div>' for j in range(3))
labels = "".join(f'<div class="{"lead" if j == k else ""}" style="width:33.3%"><b data-n="{w[j]}">0%</b>'
                 f'<span>{v2.esc(n)}</span></div>' for j, n in enumerate([m["home"], "Draw", m["away"]]))
v2.widget(f"pitch-{ids[i]}", f'<div class="v-pitch" role="img" aria-label="{v2.esc(label)}"><div class="v-zones">'
          f'{zones}</div>{PITCH}<i class="v-net l"></i><i class="v-net r"></i><i class="v-ball"></i>'
          f'<div class="v-plab">{labels}</div></div>',
          f"const D={json.dumps({'w': [p * 100 for p in probs]})};{GROW}")

# ---- The pick against the bookmakers ----
market = bookmakers(m)
edge = None if market is None else w[k] - round(market[k] * 100)
st.markdown(v2.grid3(v2.stat("The pick", pick_name, cls="w"),
                     v2.stat("Bookmakers", "—" if market is None else v2.pct(market[k])),
                     v2.stat("Difference", "—" if edge is None else f"{edge:+d} pts", cls="up" if edge and edge > 0 else "")),
            unsafe_allow_html=True)

fair = [1 / p for p in probs]
avg = [m["avg_home"], m["avg_draw"], m["avg_away"]]
rows = "".join(f'<div class="v-or{" on" if j == k else ""}"><span>{v2.esc(n)}</span><span>{fair[j]:.2f}</span>'
               f'<span>{"—" if pd.isna(avg[j]) else f"{avg[j]:.2f}"}</span></div>' for j, n in enumerate(names))
odds_head = v2.card_head("Odds", "The model's price", "and the market's.")
st.markdown(f'<div class="v-card">{odds_head}'
            f'<div class="v-odds"><div class="v-or h"><span></span><span>Model, fair</span><span>Bookmakers</span></div>'
            f'{rows}</div><p class="v-note">Fair odds are 1 ÷ the model\'s probability, with no margin. The bookmakers\' '
            "column is the average pre-match price from football-data; their percentage above has the margin taken "
            "out.</p></div>", unsafe_allow_html=True)

# ---- A thousand matches ----
v2.widget(f"sim-{ids[i]}", f'<div class="v-card"><div class="v-ctop"><div>'
          f'{v2.card_head(f"See what {w[k]}% means", "Play it a thousand times.")}</div>'
          '<button class="v-btn" type="button">Play 1,000 matches</button></div><div class="v-bins"></div>'
          '<p class="v-verdict" aria-live="polite">A favourite is not a certainty. Press play and see how often the '
          "pick comes off.</p></div>",
          f"const D={json.dumps({'p': probs, 'k': k, 'pick': pick_name, 'names': [m['home'], 'Draw', m['away']]})};"
          + SIMULATE)

# ---- Why, the history, the ratings ----
with st.container(key="card_why"):
    st.markdown(v2.card_head("Why this prediction", "What the model weighs."), unsafe_allow_html=True)
    why(m)
st.markdown(f'<div class="v-card">{v2.card_head("Head to head", "The history.")}{head_to_head(m)}</div>',
            unsafe_allow_html=True)
with st.container(key="card_ratings"):
    st.markdown(v2.card_head("Ratings", "Where they stand."), unsafe_allow_html=True)
    ratings(m)
st.markdown(f'<p class="v-note">Match {i + 1} of {len(ids)} · use ‹ › to move between matches.</p>',
            unsafe_allow_html=True)
