"""Record: every prediction published before kick-off, scored against the results and the bookmakers on the same
matches. Match days as dots, cards that turn over to show each result, the running log loss and the biggest
disagreements; then the season's earlier matches, predicted walk-forward, kept apart from the live record."""
import json

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

import data
import v2
from style import COLOURS, crest_img

OUTCOMES = ["home", "draw", "away"]

# A dot per match by day; pick a day and its cards appear, face down until revealed
CARDS = """
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const day = (d, o) => new Date(d + 'T12:00:00Z').toLocaleDateString('en-GB', { ...o, timeZone: 'UTC' });
const long = { weekday: 'long', day: 'numeric', month: 'long' };
const map = root.querySelector('.v-map'), card = root.querySelector('.v-rc'), shown = new Set();
let sel = D.dates[D.dates.length - 1];
const pickName = (g) => g.k === 0 ? g.home + ' win' : g.k === 2 ? g.away + ' win' : 'Draw';
const team = (t, score) => `<span class="v-fl">${D.crest[t] || ''}${esc(t)}${score === undefined ? '' : `<span class="sc">${score}</span>`}</span>`;
const drawMap = () => {
  let mon = '';
  map.innerHTML = D.dates.map((d) => {
    const g = D.games[d], m = d.slice(5, 7), lab = m !== mon ? day(d, { month: 'short' }) : '';
    mon = m;
    const r = g.filter((x) => x.ok).length;
    return `<button type="button" class="v-md${d === sel ? ' sel' : ''}" data-md="${d}" aria-pressed="${d === sel}" aria-label="${esc(day(d, long))}: ${r} of ${g.length} right"><em>${esc(lab)}</em>`
      + g.map((x) => `<i class="${x.ok ? 'r' : ''}"></i>`).join('') + `<small>${+d.slice(8)}</small></button>`;
  }).join('');
};
const flip = (g, on) => {
  const lab = `${g.home} v ${g.away}. Pick ${pickName(g)}, ${g.pp}%.` + (on ? ` Final score ${g.hg}–${g.ag}. ${g.ok ? 'Called it' : 'Missed it'}.` : ' Tap to reveal the result.');
  return `<button type="button" class="v-flip${on ? ' on' : ''}" aria-label="${esc(lab)}"><span class="v-fi">`
    + `<span class="v-fc">${team(g.home)}${team(g.away)}<span class="v-fm"><span>Pick: ${esc(pickName(g))} ${g.pp}%</span><span>Tap to reveal</span></span></span>`
    + `<span class="v-fc bk${g.ok ? ' ok' : ''}">${team(g.home, g.hg)}${team(g.away, g.ag)}<span class="v-fm"><span class="${g.ok ? 'ok' : ''}">${g.ok ? 'Called it' : 'Missed it'} · picked ${['home', 'draw', 'away'][g.k]}</span>`
    + (g.up === null ? '' : `<span class="v-tag">Upset · bookmakers gave it ${g.up}%</span>`) + '</span></span></span></button>';
};
const drawCard = () => {
  const g = D.games[sel], on = shown.has(sel), r = g.filter((x) => x.ok).length, n = g.length;
  card.innerHTML = `<div class="v-ctop"><div><p class="v-label">${esc(day(sel, long))}</p><h2 class="v-h2">`
    + (on ? `${r} of ${n} called.` : `${n} match${n === 1 ? '' : 'es'}. <em>Called or missed?</em>`) + '</h2></div>'
    + (on ? '' : '<button class="v-btn" type="button">Reveal the results</button>') + '</div>'
    + `<div class="v-cards">${g.map((x) => flip(x, on)).join('')}</div>`;
};
map.addEventListener('click', (e) => {
  const b = e.target.closest('.v-md'); if (!b) return;
  sel = b.dataset.md; drawMap(); drawCard();
});
card.addEventListener('click', (e) => {
  if (e.target.closest('.v-btn')) {
    const cards = [...card.querySelectorAll('.v-flip:not(.on)')], at = sel;
    cards.forEach((c, i) => setTimeout(() => c.classList.add('on'), reduce ? 0 : i * 110));
    shown.add(at);
    setTimeout(() => { if (sel === at) drawCard(); }, reduce ? 0 : cards.length * 110 + 800);
    return;
  }
  const f = e.target.closest('.v-flip'); if (f) f.classList.toggle('on');
});
drawMap(); drawCard();
const s = map.querySelector('.sel'); if (s) map.scrollLeft = s.offsetLeft - map.clientWidth + s.offsetWidth + 8;
"""


def probs(df, source):
    return df[[f"{source}_{o}" for o in OUTCOMES]].to_numpy(dtype=float)


def picks_right(df, source):
    return (np.array(list("HDA"))[probs(df, source).argmax(axis=1)] == df["result"].to_numpy())


def log_loss(df, source):
    p = probs(df, source)[np.arange(len(df)), df["result"].map({"H": 0, "D": 1, "A": 2}).to_numpy()]
    return float(-np.log(p).mean())


def cards(key, df):
    """The dot map and the cards for these matches, all in the page: picking a day or revealing draws no rerun."""
    model, market = probs(df, "model"), probs(df, "pre")
    res = df["result"].map({"H": 0, "D": 1, "A": 2}).to_numpy()
    games = {}
    for j, r in enumerate(df.itertuples()):
        k = int(model[j].argmax())
        on_result = market[j, res[j]]
        games.setdefault(f"{pd.Timestamp(r.match_date):%Y-%m-%d}", []).append({
            "home": r.home, "away": r.away, "k": k, "pp": round(model[j, k] * 100), "ok": bool(k == res[j]),
            "hg": int(r.home_goals), "ag": int(r.away_goals),
            "up": round(on_result * 100) if on_result < 0.25 else None})
    teams = set(df["home"]) | set(df["away"])
    payload = {"dates": sorted(games), "games": games, "crest": {t: crest_img(t, 22) for t in teams}}
    v2.widget(key, '<div class="v-map" role="group" aria-label="Match days"></div>'
              '<div class="v-legend"><span><i style="background:var(--accent)"></i>Pick right</span>'
              '<span><i style="background:var(--faint)"></i>Pick wrong</span><span>One dot per match · pick a day</span>'
              '</div><div class="v-card v-rc"></div>', f"const D={json.dumps(payload)};{CARDS}")


def headline(df, model_ll, pre_ll):
    right, n = int(picks_right(df, "model").sum()), len(df)
    tail = ("Ahead of the bookmakers so far." if model_ll < pre_ll
            else "The market still leads, narrowly." if model_ll - pre_ll < 0.01 else "The market still leads.")
    return right, n, tail


def day_range(dates):
    first, last = pd.Timestamp(dates.min()), pd.Timestamp(dates.max())
    return f"{first.day} {first:%B} to {last.day} {last:%B}"


def running(matches):
    out = pd.DataFrame({"match_date": matches["match_date"]})
    for label, column in [("Model", "model_loss"), ("Pre-match", "pre_loss"), ("Closing", "close_loss")]:
        out[label] = matches[column].expanding().mean().to_numpy()
    out = out.groupby("match_date").last().reset_index()   # one point per match day
    long = out.melt("match_date", var_name="source", value_name="log_loss")
    names = ["Model", "Pre-match", "Closing"]   # bookmakers before the match and at kick-off
    return (
        alt.Chart(long)
        .mark_line(strokeWidth=2, point=alt.OverlayMarkDef(size=50, filled=True))
        .encode(
            x=alt.X("match_date:T", title=None, axis=alt.Axis(format="%-d %b", labelAngle=0)),
            y=alt.Y("log_loss:Q", title=None, scale=alt.Scale(zero=False)),
            color=alt.Color("source:N", title=None, legend=alt.Legend(orient="top", direction="horizontal"),
                            scale=alt.Scale(domain=names, range=[COLOURS[k] for k in
                                                                 ("Model", "Market pre-match", "Market closing")])),
            tooltip=[alt.Tooltip("match_date:T", title="Date"), "source:N", alt.Tooltip("log_loss:Q", format=".4f")],
        )
        .properties(height=300)
    )


def disagreements(matches):
    gap = np.abs(probs(matches, "model") - probs(matches, "pre")).max(axis=1) * 100
    res = matches["result"].map({"H": 0, "D": 1, "A": 2}).to_numpy()
    idx = np.arange(len(matches))
    model_closer = probs(matches, "model")[idx, res] > probs(matches, "pre")[idx, res]
    top = matches.assign(gap=gap, closer=model_closer).nlargest(10, "gap")
    rows = []
    for r in top.itertuples():
        m = " / ".join(f"{getattr(r, f'model_{o}') * 100:.0f}" for o in OUTCOMES)
        k = " / ".join(f"{getattr(r, f'pre_{o}') * 100:.0f}" for o in OUTCOMES)
        rows.append(f'<div class="v-mt"><span>{pd.Timestamp(r.match_date):%d %b}</span>'
                    f'<span>{v2.esc(r.home)} {int(r.home_goals)}–{int(r.away_goals)} {v2.esc(r.away)}'
                    f'<br><small style="color:var(--muted);font-size:13px">Model {m} · bookmakers {k} · '
                    f'{r.gap:.0f} pts apart</small></span><span class="v-ch">{"Model" if r.closer else "Market"}'
                    "</span></div>")
    share = model_closer.mean() * 100
    return "".join(rows), share


live = data.live()
if live is None:
    v2.head("Live record", "No results yet", lede="Tracking started in November 2026. Results appear once the "
            "first predicted matches are played.")
    st.stop()

matches = live["matches"].reset_index(drop=True)
scores = live["scores"].set_index("model")["log_loss"]
model_ll, pre_ll, close_ll = scores["average"], scores["market pre-match"], scores["market closing"]
right, n, tail = headline(matches, model_ll, pre_ll)
fav = int(picks_right(matches, "pre").sum())
v2.head(f"Live record · {n} matches, {day_range(matches['match_date'])}", f"{right} of {n} picks right.", tail)
st.markdown(
    v2.grid3(v2.stat("Model right", v2.pct(right / n), f"{right} of {n} matches"),
             v2.stat("Favourite right", v2.pct(fav / n), "bookmakers' favourite, same matches"),
             v2.stat("To score", f"{live['unscored']}", "played, result not loaded yet"))
    + v2.grid3(v2.stat("Log loss", f"{model_ll:.4f}", "model · lower is better"),
               v2.stat("Pre-match", f"{pre_ll:.4f}", "bookmakers, the fairer test"),
               v2.stat("Closing", f"{close_ll:.4f}", "bookmakers, with team news")),
    unsafe_allow_html=True)
cards("live", matches)

with st.container(key="card_running"):
    st.markdown(v2.card_head("Running log loss", "How it settles."), unsafe_allow_html=True)
    v2.chart(running(matches))
    st.markdown('<p class="v-note">The average log loss so far, after each match day, lower is better. Pre-match and '
                "closing are the bookmakers' odds before the match and at kick-off. It settles over a few hundred "
                "matches; early values move more.</p>",
                unsafe_allow_html=True)

rows, share = disagreements(matches)
st.markdown(f'<div class="v-card">{v2.card_head("Disagreements", "Where the model and the market split.")}'
            f'<div style="margin-top:14px">{rows}</div><p class="v-note">Chances are home / draw / away; the right '
            f"column names the side that gave the actual result more. Across all {n} scored matches the model gave "
            f"it more than the bookmakers did in {share:.0f}% of them.</p></div>", unsafe_allow_html=True)
if live["superseded"]:
    st.markdown(f'<p class="v-note">{live["superseded"]} earlier prediction(s) were replaced by one made for a '
                "rescheduled date; only the latest prediction for each match is scored.</p>", unsafe_allow_html=True)

# ---- The season before the live record, kept apart ----
back = data.backtest()
if back is not None:   # scored like the live record: only matches with both sets of odds
    back = back.dropna(subset=["pre_home", "close_home", "home_goals"]).reset_index(drop=True)
if back is not None and not back.empty:
    b_right, b_n, _ = headline(back, 0, 0)
    b_ll, b_pre, b_close = log_loss(back, "model"), log_loss(back, "pre"), log_loss(back, "close")
    st.markdown(f'<div class="v-head" style="margin-top:56px"><p class="v-label">Backtest · {b_n} matches, '
                f'{day_range(back["match_date"])}</p><h2 class="v-h2">Before the live record: {b_right} of {b_n}. '
                "<em>Not live.</em></h2><p class=\"v-lede\">This season's earlier matches, each predicted walk-forward "
                "with only the matches before it, exactly as the live model would have. Nothing here was published "
                "before kick-off, so it is kept apart from the record above.</p></div>"
                + v2.grid3(v2.stat("Log loss", f"{b_ll:.4f}", "model"),
                           v2.stat("Pre-match", f"{b_pre:.4f}", "bookmakers"),
                           v2.stat("Closing", f"{b_close:.4f}", "bookmakers")), unsafe_allow_html=True)
    cards("backtest", back)
