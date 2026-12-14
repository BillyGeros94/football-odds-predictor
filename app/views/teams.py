"""One team, opened from the Table or a match: its rating now and at its peak, its Elo since 2015/16 with the
division it played in, its next match, its last ten and how its season chances have moved."""
import json

import altair as alt
import pandas as pd
import streamlit as st

import data
import v2
from style import COLOURS, LEAGUES

# The rating after every match, drawn to the box's width; a strip under the line shows the division
ELO_CHART = """
const svg = root.querySelector('svg'), tip = root.querySelector('.v-tip'), P = D.pts;
const DAY = 864e5, t = (d) => Date.parse(d + 'T12:00:00Z');
const draw = () => {
  const W = svg.clientWidth, H = svg.clientHeight, L = 46, R = 12, T = 16, B = 46;
  if (W === 0 || H === 0) return;
  const x0 = t(P[0][0]), x1 = t(P[P.length - 1][0]);
  const vals = P.map((p) => p[1]);
  const lo = Math.floor((Math.min(...vals) - 15) / 50) * 50, hi = Math.ceil((Math.max(...vals) + 15) / 50) * 50;
  const X = (d) => L + (t(d) - x0) / Math.max(1, x1 - x0) * (W - L - R), Y = (v) => T + (hi - v) / (hi - lo) * (H - T - B);
  let d = '';
  P.forEach((p, i) => { d += (i && t(p[0]) - t(P[i - 1][0]) <= 180 * DAY ? 'L' : 'M') + X(p[0]).toFixed(1) + ' ' + Y(p[1]).toFixed(1); });
  const step = (hi - lo) / 50 > 6 ? 100 : 50, ys = [];
  for (let v = lo; v <= hi; v += step) ys.push(v);
  const y0 = +P[0][0].slice(0, 4), y1 = +P[P.length - 1][0].slice(0, 4), every = W > 520 ? 1 : 2, xs = [];
  for (let y = y0 + 1; y <= y1; y += every) xs.push(y);
  const strip = P.map((p, i) => {
    const nx = P[i + 1] && t(P[i + 1][0]) - t(p[0]) <= 180 * DAY ? X(P[i + 1][0]) : X(p[0]) + 2;
    return `<rect x="${X(p[0]).toFixed(1)}" y="${H - B + 10}" width="${Math.max(1, nx - X(p[0])).toFixed(1)}" height="6" fill="${p[2] === 'E0' ? 'var(--ink)' : 'var(--faint)'}"/>`;
  }).join('');
  const pk = P.reduce((a, b) => (b[1] > a[1] ? b : a)), px = X(pk[0]), py = Y(pk[1]);
  const anchor = px > W - 150 ? 'end' : px < L + 100 ? 'start' : 'middle';
  svg.setAttribute('viewBox', `0 0 ${W} ${H}`);
  svg.innerHTML = ys.map((v) => `<line x1="${L}" x2="${W - R}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--line)"/><text x="${L - 8}" y="${Y(v) + 4}" text-anchor="end">${v}</text>`).join('')
    + xs.map((y) => `<text x="${X(y + '-01-01')}" y="${H - 8}" text-anchor="middle">${y}</text>`).join('')
    + strip + `<path d="${d}" fill="none" stroke="var(--ink)" stroke-width="2" stroke-linejoin="round"/>`
    + `<circle cx="${px}" cy="${py}" r="5" fill="var(--accent)" stroke="var(--bg)" stroke-width="2"/><text x="${px}" y="${py - 12}" text-anchor="${anchor}" style="fill:var(--accent)">Peak ${Math.round(pk[1])}, ${pk[0].slice(0, 4)}</text>`
    + `<line class="cx" y1="${T}" y2="${H - B}" stroke="var(--line2)" opacity="0"/><circle class="cd" r="5" fill="var(--ink)" stroke="var(--bg)" stroke-width="2" opacity="0"/>`
    + `<rect class="hit" x="${L}" y="0" width="${W - L - R}" height="${H}" fill="transparent"/>`;
  const cx = svg.querySelector('.cx'), cd = svg.querySelector('.cd'), hit = svg.querySelector('.hit');
  const move = (e) => {
    const mx = e.clientX - svg.getBoundingClientRect().left;
    let best = 0; P.forEach((p, i) => { if (Math.abs(X(p[0]) - mx) < Math.abs(X(P[best][0]) - mx)) best = i; });
    const p = P[best], x = X(p[0]), y = Y(p[1]);
    cx.setAttribute('x1', x); cx.setAttribute('x2', x); cx.setAttribute('opacity', 1);
    cd.setAttribute('cx', x); cd.setAttribute('cy', y); cd.setAttribute('opacity', 1);
    const when = new Date(t(p[0])).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' });
    tip.textContent = `${when} · ${p[3]} · ${Math.round(p[1])} · ${D.leagues[p[2]]}`;
    tip.style.opacity = 1; tip.style.left = Math.max(0, Math.min(W - tip.offsetWidth, x - tip.offsetWidth / 2)) + 'px';
  };
  const out = () => { tip.style.opacity = 0; cx.setAttribute('opacity', 0); cd.setAttribute('opacity', 0); };
  hit.addEventListener('pointermove', move); hit.addEventListener('pointerdown', move); hit.addEventListener('pointerleave', out);
};
draw();
let wd = svg.clientWidth;
new ResizeObserver(() => { if (svg.clientWidth !== wd) { wd = svg.clientWidth; draw(); } }).observe(svg);
"""


def season_label(s):
    return f"20{s[:2]}/{s[2:]}"


def last_ten(history):
    rows = []
    for r in history.iloc[::-1].head(10).itertuples():
        where = "v" if r.venue == "H" else "at"
        rows.append(f'<div class="v-mt"><span>{pd.Timestamp(r.match_date):%d %b %y}</span>'
                    f'<span style="display:flex;align-items:center;gap:9px"><span class="v-hd {r.result}">{r.result}</span>'
                    f'{where} {v2.esc(r.opponent)} · {r.scored}–{r.conceded}</span>'
                    f'<span class="v-ch">{r.elo_after - r.elo_before:+.1f}</span></div>')
    return "".join(rows)


def chances(team):
    """How the team's season chances moved, run by run."""
    try:
        history = data.simulation_history()
    except Exception:   # no simulation yet
        return
    mine = history[history["team"] == team]
    if mine["run_at"].nunique() < 2:
        return
    league = mine["league"].iloc[-1]
    outcomes = {"p_title": "Title", "p_relegation": "Down"}
    outcomes.update({"p_top4": "Top 4"} if league == "E0" else {"p_promotion": "Top 2", "p_playoffs": "Play-offs"})
    trend = mine.melt("run_at", list(outcomes), var_name="outcome", value_name="chance")
    trend["outcome"] = trend["outcome"].map(outcomes)
    names = list(outcomes.values())
    colours = [COLOURS["Model"], COLOURS["Market closing"], COLOURS["Market pre-match"], COLOURS["Fourth"]][:len(names)]
    colour = alt.Color("outcome:N", title=None, scale=alt.Scale(domain=names, range=colours),
                       legend=alt.Legend(orient="top", direction="horizontal"))
    x = alt.X("run_at:T", title=None, axis=alt.Axis(format="%-d %b", labelAngle=0, tickCount=mine["run_at"].nunique()))
    y = alt.Y("chance:Q", title=None, axis=alt.Axis(format="%"), scale=alt.Scale(domain=[0, 1]))
    lines = alt.Chart(trend).mark_line(strokeWidth=2, point=alt.OverlayMarkDef(size=60, filled=True)).encode(
        x=x, y=y, color=colour,
        # the fourth colour is pale on the light theme, so its line is dashed as well
        strokeDash=alt.StrokeDash("outcome:N", legend=None, scale=alt.Scale(
            domain=names, range=[[1, 0], [1, 0], [1, 0], [6, 4]][:len(names)])),
        tooltip=[alt.Tooltip("run_at:T", title="Run"), "outcome:N", alt.Tooltip("chance:Q", format=".0%")])
    with st.container(key="card_chances"):
        st.markdown(v2.card_head("Season chances", "How they moved.", "One point per simulation run."),
                    unsafe_allow_html=True)
        v2.chart(lines.properties(height=260))


# ---- Which team ----
all_teams = data.teams()
by_slug = {v2.slug(t): t for t in all_teams["team"]}
team = by_slug.get(st.query_params.get("team", ""))
with st.container(key="pill_back", width="content"):
    st.page_link(v2.PAGES["table"], label="← Table")
if team is None:
    v2.head("Teams", "Pick a team", lede="Its rating since 2015/16, its next match and its last ten.")
    choice = st.selectbox("Team", list(all_teams["team"]), index=None, placeholder="Choose a team")
    if choice:
        st.query_params["team"] = v2.slug(choice)
        st.rerun()
    st.stop()

info = all_teams.set_index("team").loc[team]
history = data.team_matches(info["team_id"])
ratings = data.team_ratings().set_index("team")
now_elo = ratings["elo"].get(team, history["elo_after"].iloc[-1] if len(history) else float("nan"))

st.markdown(f'<div class="v-thead v-anim">{v2.crest(team, 84, "small")}<div><p class="v-label">'
            f'{LEAGUES.get(info["league"], "")}</p><h1>{v2.esc(team)}</h1></div></div>', unsafe_allow_html=True)
if history.empty:
    st.stop()

peak = history.loc[history["elo_after"].idxmax()]
top_flight = history.loc[history["league"] == "E0", "season"].nunique()
st.markdown(v2.grid3(v2.stat("Rating now", f"{now_elo:.0f}"),
                     v2.stat("Peak", f"{peak['elo_after']:.0f}", f"{pd.Timestamp(peak['match_date']):%B %Y}", "up"),
                     v2.stat("Premier League", f"{top_flight}", "seasons since 2015/16")),
            unsafe_allow_html=True)

# ---- The rating chart ----
pts = [[f"{pd.Timestamp(r.match_date):%Y-%m-%d}", round(float(r.elo_after), 1), r.league,
        f"{'v' if r.venue == 'H' else 'at'} {r.opponent} {r.scored}–{r.conceded}"] for r in history.itertuples()]
first = history.iloc[0]
label = (f"{team}'s Elo rating after every match since {pd.Timestamp(first['match_date']).year}, peak "
         f"{peak['elo_after']:.0f} in {pd.Timestamp(peak['match_date']).year}")
v2.widget(f"elo-{v2.slug(team)}", f'<div class="v-chart"><svg role="img" aria-label="{v2.esc(label)}"></svg>'
          '<div class="v-tip"></div></div>', f"const D={json.dumps({'pts': pts, 'leagues': LEAGUES})};{ELO_CHART}")
gaps = (pd.to_datetime(history["match_date"]).diff() > pd.Timedelta(days=180)).any()
st.markdown('<div class="v-legend"><span><i style="background:var(--ink);border-radius:2px"></i>Premier League</span>'
            '<span><i style="background:var(--faint);border-radius:2px"></i>Championship</span>'
            "<span>Strip under the line: the division at each match</span></div>"
            '<p class="v-note">Ratings use the app\'s own Elo formula, run over every Premier League and Championship '
            "match since 2015/16; each summer every rating moves 40% of the way back to its league's average."
            + (" Gaps are seasons outside the top two divisions, which this data does not cover." if gaps else "")
            + "</p>", unsafe_allow_html=True)

# ---- Next match ----
upcoming = data.upcoming()
mine = upcoming[(upcoming["home"] == team) | (upcoming["away"] == team)].sort_values(["match_date", "kickoff"])
if not mine.empty:
    now = pd.Timestamp.now(tz="UTC")
    nxt = mine.iloc[0]
    day = pd.Timestamp(nxt["match_date"])
    st.markdown('<p class="v-day"><span>Next match</span><span></span></p>', unsafe_allow_html=True)
    v2.match_link("next", nxt, now, small=f"{day:%a} {day.day} {day:%b}")

# ---- Last ten, chances ----
st.markdown(f'<div class="v-card">{v2.card_head("Last 10 matches", "Form.", "Rating change after each.")}'
            f'<div style="margin-top:14px">{last_ten(history)}</div></div>', unsafe_allow_html=True)
chances(team)
