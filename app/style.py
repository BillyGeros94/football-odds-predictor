"""Shared look for every page: league names and logos, team crests, chart colours and table column formats."""
import csv
import html
from pathlib import Path

import streamlit as st

LEAGUES = {"E0": "Premier League", "E1": "Championship"}

# ---- Crests and league logos ----
# Links built by src/logos.py (images from TheSportsDB, not stored here). A team with no link shows no image.


def _load_logos():
    path = Path(__file__).parent / "logos.csv"
    teams, leagues = {}, {}
    if path.exists():
        with path.open(encoding="utf-8") as f:
            for row in csv.DictReader(f):
                (leagues if row["kind"] == "league" else teams)[row["name"]] = row["url"]
    return teams, leagues


TEAM_LOGOS, LEAGUE_LOGOS = _load_logos()


def crest(team, size="tiny"):
    """A team's crest link: "tiny" (50 px) for tables, "small" (250 px) for larger images. None if unknown."""
    url = TEAM_LOGOS.get(team)
    return f"{url}/{size}" if url else None


def league_logo(code, size="tiny"):
    """A league's logo link, by code ("E0", "E1"). None if unknown."""
    url = LEAGUE_LOGOS.get(code)
    return f"{url}/{size}" if url else None


def crest_img(team, px=22, size="tiny"):
    """An <img> of a team's crest for HTML text, or nothing if the team has no crest."""
    url = crest(team, size)
    if not url:
        return ""
    return (f'<img class="crest" src="{html.escape(url)}" alt="" width="{px}" height="{px}" '
            f'loading="lazy">')


def team_label(team, px=22):
    """A crest followed by the team's name, as HTML."""
    return f'<span class="team">{crest_img(team, px)}{html.escape(team)}</span>'


def crest_column(label=""):
    """A narrow table column showing a crest or logo from a link."""
    return st.column_config.ImageColumn(label, width="small")


LOGO_CSS = """
.crest { object-fit: contain; vertical-align: middle; flex: none; }
.team { display: inline-flex; align-items: center; gap: .45rem; }
.fixture { display: flex; align-items: center; justify-content: center; gap: 1.6rem; margin: .4rem 0 1rem;
  padding: 1.1rem 0; border-top: 1px solid var(--line); border-bottom: 1px solid var(--line); }
.fixture .side { display: flex; flex-direction: column; align-items: center; gap: .5rem; width: 11rem; }
.fixture .side b { font-size: 1rem; font-weight: 600; letter-spacing: -.02em; color: var(--ink); text-align: center; }
.fixture .v { font-family: var(--mono); font-size: .72rem; letter-spacing: .06em; text-transform: uppercase;
  color: var(--muted); }
.club { display: flex; align-items: center; gap: 1rem; margin: .3rem 0 1rem; }
.club b { font-size: 1.6rem; font-weight: 600; letter-spacing: -.035em; color: var(--ink); }
.league-head { display: flex; align-items: center; gap: .6rem; margin: .2rem 0 .7rem; }
.league-head span { font-family: var(--mono); font-size: .72rem; letter-spacing: .06em; text-transform: uppercase;
  color: var(--muted); }
@media (max-width: 640px) { .fixture { gap: .6rem; } .fixture .side { width: 8rem; } }
"""


def fixture_html(home, away, note=""):
    """Two crests facing each other with the team names, for one match."""
    def side(team):
        return f'<div class="side">{crest_img(team, 64, "small")}<b>{html.escape(team)}</b></div>'
    middle = f'<div class="v">{html.escape(note) if note else "v"}</div>'
    return f'<div class="fixture">{side(home)}{middle}{side(away)}</div>'


def club_html(team, subtitle=""):
    """A large crest and a team's name, as a heading."""
    sub = f'<div class="mono">{html.escape(subtitle)}</div>' if subtitle else ""
    return f'<div class="club">{crest_img(team, 56, "small")}<div>{sub}<b>{html.escape(team)}</b></div></div>'


def league_head(code):
    """A league's logo and name, above that league's table."""
    logo = league_logo(code, "small")
    img = f'<img class="crest" src="{html.escape(logo)}" alt="" width="34" height="34">' if logo else ""
    return f'<div class="league-head">{img}<span>{LEAGUES[code]}</span></div>'

# One colour per series, used in every chart so the same thing always looks the same: the model in ink, the
# rest in a fixed order of accents. Charts are always drawn with the light colours; chart_css() swaps each for its
# dark partner in the browser when the theme is dark (the device's, or Dark chosen in Streamlit's menu), at once.
THEMES = {
    "light": {"Model": "#0b0b0b", "Market pre-match": "#eb6834", "Market closing": "#1baf7a",
              "Premier League": "#2a78d6", "Championship": "#eb6834", "Rule": "#c3c2b7", "Muted": "#a3a29c"},
    "dark": {"Model": "#ededea", "Market pre-match": "#d95926", "Market closing": "#199e70",
             "Premier League": "#3987e5", "Championship": "#d95926", "Rule": "#383835", "Muted": "#6b6a65"},
}
COLOURS = dict(THEMES["light"])


def chart_css() -> str:
    """CSS that gives the charts their dark colours in the dark theme. Streamlit draws Altair charts as SVG, with each
    colour in a fill or stroke attribute; light-dark() picks by the theme the page shows, so no rerun is needed."""
    pairs = {THEMES["light"][k].lower(): THEMES["dark"][k] for k in THEMES["light"]}
    rules = []
    for light, dark in pairs.items():
        for prop in ("fill", "stroke"):
            rules.append(f'[data-testid="stVegaLiteChart"] [{prop}="{light}" i] {{ {prop}: light-dark({light}, {dark}); }}')
    return "\n".join(rules)


def league_filter(key):
    """League selector. Returns the league codes to show."""
    choice = st.segmented_control("League", ["All", *LEAGUES.values()], default="All",
                                  key=key, label_visibility="collapsed")
    if choice in (None, "All"):
        return list(LEAGUES)
    return [code for code, name in LEAGUES.items() if name == choice]


def percent(label, help=None):
    """A table column that shows a 0–100 value as a filled bar with a percentage."""
    return st.column_config.ProgressColumn(label, min_value=0, max_value=100,
                                           format="%.0f%%", help=help)


def odds(label):
    """A table column for decimal odds."""
    return st.column_config.NumberColumn(label, format="%.2f")
