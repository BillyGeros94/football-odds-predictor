"""Matches: this round day by day, each with the model's chances and its pick; a match opens its own page.
Then the matches already under way, and the biggest upset on this date."""
import pandas as pd
import streamlit as st

import data
import v2
from style import LEAGUES, crest_img

CSS = """<style>
.stApp p.v-none { color: var(--muted); margin: 28px 0 0; max-width: 62ch; }
.v-otd { margin-top: 36px; display: grid; grid-template-columns: auto minmax(0, 1fr); gap: 16px; align-items: center;
  background: var(--soft); border: 1px solid var(--line); border-radius: 8px; padding: 18px 20px; }
.v-otd .pair { display: flex; } .v-otd .pair img + img { margin-left: -8px; }
.stApp .v-otd p { margin: 2px 0 0; color: var(--ink2); font-size: 16px; }
.stApp .v-otd p.v-label { margin: 0; color: var(--muted); font-size: 13px; }
</style>"""


def date_range(days):
    first, last = min(days), max(days)
    if (first.year, first.month) == (last.year, last.month):
        return f"{first.day}–{last.day} {first:%B %Y}" if first != last else f"{first.day} {first:%B %Y}"
    return f"{first.day} {first:%B} – {last.day} {last:%B %Y}"


def on_this_day(today):
    o = data.on_this_day(today.month, today.day)
    if not o:
        return ""
    home_won = o["result"] == "H"
    score = f'{o["home_goals"]}–{o["away_goals"]}' if home_won else f'{o["away_goals"]}–{o["home_goals"]}'
    line = f'{o["home"]} beat {o["away"]} {score}' if home_won else f'{o["away"]} won {score} at {o["home"]}'
    return (f'<div class="v-otd"><span class="pair">{crest_img(o["home"], 40)}{crest_img(o["away"], 40)}</span><div>'
            f'<p class="v-label">On this day · {today.day} {today:%B} {pd.Timestamp(o["match_date"]).year}</p>'
            f'<p>{v2.esc(line)} in the {LEAGUES[o["league"]]}: the biggest upset by rating on this date '
            f'since 2015/16.</p></div></div>')


st.markdown(CSS, unsafe_allow_html=True)
matches = data.upcoming()
if matches.empty:
    v2.head("Next fixtures", "No matches yet",
            lede="Predictions are published within hours of the next fixtures appearing.")
    st.stop()

days = list(pd.to_datetime(matches["match_date"]).dt.date)
v2.head(f"{date_range(days)} · kick-off times are UK time",
        "This weekend" if any(d.weekday() >= 5 for d in days) else "This week",
        lede="The model's chances for every match, its pick lit green. Predictions refresh every hour until "
             "kick-off. Open a match to set it against the bookmakers.")
chosen = v2.switch("league", v2.league_options(), "league", "all")


@st.fragment(run_every="60s")   # the countdowns stay right
def week():
    now = pd.Timestamp.now(tz="UTC")
    shown = matches if chosen == "all" else matches[matches["league"] == chosen]
    started = shown["kickoff"].notna() & (shown["kickoff"] <= now)
    ahead, past = shown[~started], shown[started]
    for day, games in ahead.groupby(pd.to_datetime(ahead["match_date"]), sort=True):
        n = len(games)
        st.markdown(f'<p class="v-day"><span>{day:%A} {day.day} {day:%B}</span>'
                    f'<span>{n} match{"" if n == 1 else "es"}</span></p>', unsafe_allow_html=True)
        for i, m in games.sort_values(["kickoff", "home"], na_position="last").iterrows():
            v2.match_link(f"m{i}", m, now)
    if ahead.empty:
        st.markdown('<p class="v-none">Every match in this round has kicked off. The next fixtures appear once '
                    "football-data publishes them.</p>", unsafe_allow_html=True)
    if not past.empty:
        st.markdown(f'<p class="v-day"><span>Kicked off · results arrive with the next update</span>'
                    f'<span>{len(past)}</span></p>', unsafe_allow_html=True)
        for i, m in past.sort_values("kickoff").iterrows():
            v2.match_link(f"m{i}", m, now)
    st.markdown(on_this_day(pd.Timestamp.now(tz=v2.UK)), unsafe_allow_html=True)


week()
