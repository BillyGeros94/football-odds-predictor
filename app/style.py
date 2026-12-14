"""Shared look for every page: league names and logos, team crests and chart colours."""
import csv
import html
from pathlib import Path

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
    """A team's crest link: "tiny" (50 px) for rows, "small" (250 px) for larger images. None if unknown."""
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


# ---- Chart colours ----
# One colour per series, used in every chart so the same thing always looks the same: the model in green, the
# market in ink (closing) and grey (pre-match), a pale green fourth (its line also dashed); leagues in ink and green.
# Charts are always drawn with the light colours; chart_css() swaps each for its dark partner in the browser when the
# theme is dark (the device's, or Dark chosen in Streamlit's menu), at once.
THEMES = {
    "light": {"Model": "#0b7a43", "Market pre-match": "#8a8a8a", "Market closing": "#0e0e0e",
              "Fourth": "#9fe8be", "Premier League": "#0e0e0f", "Championship": "#0b7a44",
              "Rule": "#e3e3e3", "Muted": "#a3a3a3"},
    "dark": {"Model": "#52ff9d", "Market pre-match": "#8a8a8a", "Market closing": "#f4f4f4",
             "Fourth": "#2f8f5a", "Premier League": "#f4f4f4", "Championship": "#52ff9d",
             "Rule": "#262626", "Muted": "#4d4d4d"},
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
