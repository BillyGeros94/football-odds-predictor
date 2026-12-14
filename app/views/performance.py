"""How: how far the model closes the gap from a naive baseline to the bookmakers, the five steps from data to the
live record, then the one-time final test in detail, calibration, tuning, home advantage and the limitations."""

import altair as alt
import pandas as pd
import streamlit as st

import data
import v2
from style import COLOURS, LEAGUES

NAMES = {"market": "Bookmakers' closing odds", "logistic": "Logistic regression",
         "average": "Average of both (main model)", "boosting": "Gradient boosting",
         "baseline": "Baseline (historical rates)"}
STEPS = [
    ("The data", "Results, shots on target and market odds for every Premier League and Championship match since "
                 "2015/16: over 10,500 matches and 59 teams, loaded into PostgreSQL and refreshed whenever "
                 "football-data changes."),
    ("Ratings", "One Elo strength number per team, updated after every match, on one scale for both leagues. Bigger "
                "wins move ratings more, and each summer every rating moves 40% of the way back to its league's "
                "average."),
    ("The model", "Logistic regression and gradient boosting on the rating gap and recent shots on target, averaged. "
                  "Odds are never an input, only the benchmark."),
    ("The test", "Each season predicted using only the seasons before it. The final test ran once, on {n:,} matches "
                 "never used for any decision, against the bookmakers' closing odds."),
    ("Live", "Every hour a workflow checks for new fixtures and predicts them. Each prediction is committed to the "
             "repository before kick-off, then scored against the market on the same matches."),
]
GROW = "requestAnimationFrame(() => requestAnimationFrame(() => { const i = root.querySelector('.tr i'); i.style.width = i.dataset.w + '%'; }));"

metrics = data.final_metrics()
overall = pd.DataFrame(metrics["overall"]).set_index("model")
loss = overall["log_loss"]
gap = (loss["baseline"] - loss["average"]) / (loss["baseline"] - loss["market"]) * 100
first, last_day = metrics["test_seasons"][0], pd.Timestamp(metrics["run_date"])

v2.head("How it works", f"It closes {gap:.0f}% of the gap", "to the market.",
        "From a baseline that knows only how often home sides win, to the bookmakers' closing odds: log loss on the "
        "final test, lower is better.")
v2.widget("gap", f'<div class="v-gap"><span class="mk" style="left:{gap:.1f}%">Model {loss["average"]:.4f}</span>'
          f'<div class="tr" role="img" aria-label="{gap:.0f}% of the way from the baseline to the closing odds">'
          f'<i data-w="{gap:.1f}"></i></div><div class="ends"><span>Baseline {loss["baseline"]:.4f}<br>historical '
          f'home, draw and away rates</span><span>Closing odds {loss["market"]:.4f}<br>with team news and every bet'
          "</span></div></div>", GROW)
st.markdown(v2.grid3(
    v2.stat("Calibration error, model", f"{overall.loc['average', 'calibration_error']:.4f}",
            f"bookmakers {overall.loc['market', 'calibration_error']:.4f}"),
    v2.stat("Brier score, model", f"{overall.loc['average', 'brier']:.4f}", f"bookmakers {overall.loc['market', 'brier']:.4f}"),
    v2.stat("Test matches", f"{metrics['matches']:,}", f"20{first[:2]}/{first[2:]} to {last_day.day} {last_day:%b %Y}")),
    unsafe_allow_html=True)
st.markdown('<div class="v-steps">' + "".join(
    f'<div class="v-step"><span class="k">{i}</span><div><h3>{h}</h3><p>{p.format(n=metrics["matches"])}</p></div></div>'
    for i, (h, p) in enumerate(STEPS, 1)) + "</div>"
    '<p class="v-note">It does not beat the market, which was expected: closing odds carry team news, line-ups and the '
    "money of everyone betting. When it says 60%, the outcome happens about 60% of the time.</p>",
    unsafe_allow_html=True)

# ---- The final test in detail ----
rows = "".join(f'<div class="v-or{" on" if m == "average" else ""}" style="grid-template-columns:minmax(0,1fr) 80px 80px 96px">'
               f'<span>{NAMES[m]}</span><span>{r.log_loss:.4f}</span><span>{r.brier:.4f}</span>'
               f'<span>{"—" if m == "baseline" else f"{r.calibration_error:.4f}"}</span></div>'
               for m, r in overall.iterrows())
st.markdown(f'<div class="v-card">{v2.card_head("Final test", "Every model, the same matches.")}<div class="v-hscroll">'
            '<div class="v-odds" style="min-width:470px"><div class="v-or h" style="grid-template-columns:minmax(0,1fr) '
            '80px 80px 96px"><span></span><span>Log loss</span><span>Brier</span><span>Calibration</span></div>'
            f'{rows}</div></div><p class="v-note">Lower is better for all three. Logistic regression alone did slightly '
            f'better than the average on this test ({loss["logistic"]:.4f} against {loss["average"]:.4f}), but the '
            "average was chosen beforehand on the tuning seasons, and switching after seeing the test would defeat "
            "its purpose.</p></div>", unsafe_allow_html=True)

with st.container(key="card_seasons"):
    st.markdown(v2.card_head("By season", "Log loss, season by season."), unsafe_allow_html=True)
    seasons = pd.DataFrame(metrics["log_loss_by_season"]).T.reset_index(names="season")
    seasons["season"] = seasons["season"].str[:2] + "/" + seasons["season"].str[2:]
    long = seasons.melt("season", ["average", "market"], var_name="source", value_name="log_loss")
    long["source"] = long["source"].map({"average": "Model", "market": "Market closing"})
    chart = (
        alt.Chart(long)
        .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4, clip=True)
        .encode(
            x=alt.X("season:N", title=None, axis=alt.Axis(labelAngle=0)),
            xOffset="source:N",
            y=alt.Y("log_loss:Q", title=None, scale=alt.Scale(domain=[0.94, 1.08])),
            color=alt.Color("source:N", title=None, legend=alt.Legend(orient="top", direction="horizontal"),
                            scale=alt.Scale(domain=["Model", "Market closing"],
                                            range=[COLOURS["Model"], COLOURS["Market closing"]])),
            tooltip=["season:N", "source:N", alt.Tooltip("log_loss:Q", format=".4f")],
        )
        .properties(height=300)
    )
    v2.chart(chart)
    st.markdown(f'<p class="v-note">The last season covers matches up to {last_day.day} {last_day:%b %Y} only, so it '
                "is the least settled pair.</p>", unsafe_allow_html=True)

with st.container(key="card_calibration"):
    st.markdown(v2.card_head("Calibration", "Does 60% mean 60%?"), unsafe_allow_html=True)
    st.image(str(data.CALIBRATION_CHART), width="stretch")
    st.markdown('<p class="v-note">Points on the diagonal mean that a 60% prediction happens about 60% of the time.'
                "</p>", unsafe_allow_html=True)

tuning = [("Start", "Logistic regression on plain Elo", 1.0348),
          ("Elo", "Bigger wins move ratings more; ratings pulled back each summer", 1.0309),
          ("Features", "Added shots on target (recent goals made it worse)", 1.0293),
          ("Boosting", "Tuned to few, shallow trees learning slowly (from 1.0528)", 1.0292),
          ("Final", "Average of logistic regression and boosting", 1.0271)]
st.markdown(f'<div class="v-card">{v2.card_head("Tuning", "What improved it.")}<div style="margin-top:14px">'
            + "".join(f'<div class="v-mt"><span>{s}</span><span>{c}</span><span class="v-ch">{v:.4f}</span></div>'
                      for s, c, v in tuning)
            + '</div><p class="v-note">Log loss on the tuning seasons, 2019/20–2021/22, where every choice was made '
            "before the final test.</p></div>", unsafe_allow_html=True)

with st.container(key="card_home"):
    st.markdown(v2.card_head("Home advantage", "Season by season."), unsafe_allow_html=True)
    home = data.home_win_rate()
    home["league"] = home["league"].map(LEAGUES)
    home["season"] = home["season"].str[:2] + "/" + home["season"].str[2:]
    chart = (
        alt.Chart(home)
        .mark_line(strokeWidth=2, point=alt.OverlayMarkDef(size=50, filled=True))
        .encode(
            x=alt.X("season:N", title=None, axis=alt.Axis(labelAngle=0)),
            y=alt.Y("home_win_rate:Q", title=None, axis=alt.Axis(format="%"), scale=alt.Scale(zero=False)),
            color=alt.Color("league:N", title=None, legend=alt.Legend(orient="top", direction="horizontal"),
                            scale=alt.Scale(domain=list(LEAGUES.values()),
                                            range=[COLOURS["Premier League"], COLOURS["Championship"]])),
            tooltip=["season:N", "league:N", alt.Tooltip("home_win_rate:Q", format=".1%"), "matches:Q"],
        )
        .properties(height=280)
    )
    v2.chart(chart)
    st.markdown('<p class="v-note">Share of matches won by the home side. The dip in 2020/21 is the season played '
                "without crowds.</p>", unsafe_allow_html=True)

st.markdown(f'<div class="v-card">{v2.card_head("Limitations", "What it does not know.")}<div style="margin-top:14px">'
            + "".join(f'<div class="v-mt" style="grid-template-columns:minmax(0,1fr)"><span style="font-family:inherit;'
                      f'font-size:15px;color:var(--ink2)">{t}</span></div>' for t in [
                          "The live comparison favours the market: a prediction can be made up to four days before "
                          "kick-off, while closing odds include late team news. Pre-match odds are the fairer test.",
                          "Predictions are saved only before kick-off; a match is missed only if no run happens between "
                          "its fixture appearing and kick-off.",
                          "No line-ups, injuries or xG: the model only knows results, shots on target and ratings.",
                          'Data from <a href="https://www.football-data.co.uk" style="color:inherit">football-data.co.uk'
                          "</a>, used under its terms and not redistributed in the repository."])
            + "</div></div>", unsafe_allow_html=True)
