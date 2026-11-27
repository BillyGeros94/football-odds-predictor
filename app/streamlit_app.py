"""Football Odds Predictor app: the entry point that sets up the pages.

Run locally from the project folder:
    streamlit run app/streamlit_app.py
"""
import streamlit as st

st.set_page_config(page_title="Football Odds Predictor · Premier League and Championship probabilities",
                   page_icon=":material/sports_soccer:", layout="wide")

pages = [
    st.Page("views/upcoming.py", title="Upcoming matches", icon=":material/event:", default=True),
    st.Page("views/live_record.py", title="Live record", icon=":material/insights:"),
    st.Page("views/season.py", title="Season predictions", icon=":material/emoji_events:"),
    st.Page("views/teams.py", title="Teams", icon=":material/groups:"),
    st.Page("views/performance.py", title="Model performance", icon=":material/analytics:"),
]

import data   # noqa: E402  (after set_page_config)
import style  # noqa: E402
import ui     # noqa: E402

BRAND = "Football Odds Predictor"
GLYPH = ('<rect class="s" x="5" y="7.5" width="16" height="11" rx="1.5" stroke-width="1.6"/>'
         '<path class="s" d="M13 7.5v11" stroke-width="1.6"/><circle class="s" cx="13" cy="13" r="2.4" stroke-width="1.6"/>')
EXTRA_CSS = """
.hero.page { margin: 3.5vh 0 1.8rem; } .hero.page .title { font-size: 2.45rem; }
.stApp h3 { font-size: 1.12rem; font-weight: 600; letter-spacing: -.02em; }
[data-testid="stMetric"] { border-top: 1px solid var(--line); padding-top: .75rem; }
[data-testid="stMetricLabel"] p { font-family: var(--mono); font-size: .7rem; letter-spacing: .06em;
  text-transform: uppercase; color: var(--muted); }
[data-testid="stMetricValue"] { font-size: 2rem; font-weight: 600; letter-spacing: -.035em; }
.st-key-nav { justify-content: flex-end; gap: .15rem; flex-wrap: nowrap; }
.st-key-nav [data-testid="stPageLink"] a { padding: .3rem .7rem; border-radius: 999px; background: transparent; }
.st-key-nav [data-testid="stPageLink"] a p { font-size: .84rem; color: var(--muted); white-space: nowrap; }
.st-key-nav [data-testid="stPageLink"] a:hover p { color: var(--ink); }
.st-key-nav [data-testid="stPageLink"] a[aria-current="page"], .st-key-nav [data-testid="stPageLink"] a.active
  { background: var(--soft); }
.st-key-nav [data-testid="stPageLink"] a[aria-current="page"] p { color: var(--ink); }
[data-testid="stSegmentedControl"] button { border-radius: 999px !important; }
.foot a { color: inherit; }
/* the menu: a three-line button that opens the pages, in place of the links when they no longer fit */
[data-testid="stLayoutWrapper"]:has(> .st-key-menu) { display: none; width: 100% !important; }
.st-key-menu { align-items: flex-end; }
.st-key-menu [data-testid="stPopoverButton"] { border: 0; background: transparent; padding: .2rem .4rem; }
.st-key-menu [data-testid="stPopoverButton"] [data-testid="stIconMaterial"] { font-size: 1.5rem; color: var(--ink); }
.st-key-menu [data-testid="stPopoverButton"] div[aria-hidden="true"] { display: none; }   /* no dropdown arrow */
[data-testid="stPopoverBody"] [data-testid="stPageLink"] a { padding: .55rem .7rem; border-radius: 10px; }
[data-testid="stPopoverBody"] [data-testid="stPageLink"] a p { font-size: .95rem; white-space: nowrap; }
[data-testid="stPopoverBody"] [data-testid="stPageLink"] a[aria-current="page"] {
  background: color-mix(in srgb, currentColor 10%, transparent); }   /* outside the app: no theme to read */
@media (max-width: 1000px) { [data-testid="stLayoutWrapper"]:has(> .st-key-nav) { display: none; }
  [data-testid="stLayoutWrapper"]:has(> .st-key-menu) { display: block; } }
@media (max-width: 640px) { .hero.page .title { font-size: 1.9rem; } }
"""

nav = st.navigation(pages, position="hidden")
ui.apply(width="1180px", extra=EXTRA_CSS + style.LOGO_CSS + style.chart_css())
right = ui.top_bar(BRAND, GLYPH, widths=(2.2, 5))
with right.container(key="nav", horizontal=True):         # wide screens: the pages in a row
    for page in pages:
        st.page_link(page, label=page.title)
with right.container(key="menu"):                          # narrower screens and phones: the three-line menu
    # a key per page: the page chosen opens with the menu closed (one popover would stay open across pages)
    with st.popover("", icon=":material/menu:", help="Pages", key=f"menu_{nav.url_path or 'home'}"):
        for page in pages:
            st.page_link(page, label=page.title, icon=page.icon)

nav.run()

last_simulation, latest_result = data.freshness()
# Simulations only run when new results arrive, so their date is not the last workflow run
ui.foot(f"Results to {latest_result:%a %d %b %Y}"
        + (f" · Season simulation {last_simulation:%a %d %b %Y}" if last_simulation is not None else "")
        + " · Data: football-data.co.uk · Crests: TheSportsDB · "
        '<a href="https://github.com/BillyGeros94/football-odds-predictor">Method and code ↗</a>')
