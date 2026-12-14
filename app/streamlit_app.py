"""Football Odds Predictor app: the entry point that sets up the pages.

Run locally from the project folder:
    streamlit run app/streamlit_app.py
"""
from pathlib import Path

import streamlit as st

# The tab icon is the app's pitch mark (app/favicon.png, drawn to match the mark in the top bar)
st.set_page_config(page_title="Football odds · Premier League and Championship probabilities",
                   page_icon=str(Path(__file__).parent / "favicon.png"), layout="wide")

# The four pages in the bar, then a match and a team, opened from the others
pages = [
    st.Page("views/upcoming.py", title="Matches", default=True),
    st.Page("views/live_record.py", title="Record", url_path="record"),
    st.Page("views/season.py", title="Table", url_path="table"),
    st.Page("views/performance.py", title="How", url_path="how"),
]
inner = [
    st.Page("views/match.py", title="Match", url_path="match"),
    st.Page("views/teams.py", title="Team", url_path="team"),
]

import data   # noqa: E402  (after set_page_config)
import style  # noqa: E402
import ui     # noqa: E402
import v2     # noqa: E402

BRAND = "Football odds"
GLYPH = ('<rect class="s" x="4.5" y="7.5" width="17" height="11" rx="1.5" stroke-width="1.6"/>'   # a small pitch
         '<path class="s" d="M13 7.5v11" stroke-width="1.6"/>')
EXTRA_CSS = """
.stApp h3 { font-size: 1.2rem; font-weight: 750; font-stretch: 108%; letter-spacing: -.015em; }
/* the brand, then the pages as one pill group */
/* the mark: a small pitch in black on the green, the same as the tab icon */
.mark .bg { fill: var(--hi); } .mark .s { stroke: var(--on); }
.mark { flex: none; }  /* never squeezed away when the top bar is tight (tablets) */
.brand b { font-size: 1.5rem; }
.brand b::after { content: "."; color: var(--accent); }
.st-key-topbar [data-testid="stHorizontalBlock"] { flex-wrap: nowrap; }
.st-key-nav { width: fit-content !important; margin-left: auto; gap: 2px; flex-wrap: nowrap; padding: 3px;
  background: var(--soft); border: 1px solid var(--line); border-radius: 6px; }
.st-key-nav [data-testid="stPageLink"] a { padding: 8px 13px; border-radius: 6px; background: transparent; }
.st-key-nav [data-testid="stPageLink"] a p { font-size: 14px; color: var(--muted); white-space: nowrap; }
.st-key-nav [data-testid="stPageLink"] a:hover p { color: var(--ink); }
.block-container { padding-left: 20px; padding-right: 20px; }
.foot { font-size: 13px; line-height: 1.6; }
.foot a { color: inherit; }
/* Streamlit Cloud's header buttons (Fork, GitHub; Share, star, edit for the owner) sat on the nav: only the ⋮ menu stays */
[data-testid="stToolbarActions"], [data-testid="stToolbar"] div:has(> [data-testid="stMainMenu"]) > :not([data-testid="stMainMenu"]) { display: none !important; }
@media (max-width: 620px) {
  .st-key-nav { margin-right: 36px !important; }   /* the ⋮ menu sits above the sticky top bar's right end */
  .brand b { display: none; }
  .st-key-nav [data-testid="stPageLink"] a { padding: 7px 9px; }
  .st-key-nav [data-testid="stPageLink"] a p { font-size: 13px; }
  .block-container { padding-left: 16px; padding-right: 16px; }
}
@media (max-width: 360px) {
  .st-key-nav [data-testid="stPageLink"] a { padding: 7px 6px; }
  .st-key-nav [data-testid="stPageLink"] a p { font-size: 12.5px; }
}
"""

nav = st.navigation(pages + inner, position="hidden")
# Streamlit does not mark the current page's link, so pick it out by its address. A match counts as Matches
# (the home page's address is ""), a team as Table.
current = {"match": "", "team": "table"}.get(nav.url_path, nav.url_path)
here = f'[data-testid="stPageLink"] a[href="{current}"]'
CURRENT_CSS = (f".st-key-nav {here} {{ background: var(--hi); }}"
               f" .st-key-nav {here} p, .st-key-nav {here}:hover p {{ color: var(--on) !important; font-weight: 600; }}")
ui.apply(width="1040px", extra=EXTRA_CSS + CURRENT_CSS + style.chart_css() + v2.CSS)
right = ui.top_bar(BRAND, GLYPH, widths=(1, 3))
with right.container(key="nav", horizontal=True):
    for page in pages:
        st.page_link(page, label=page.title)

nav.run()

last_simulation, latest_result = data.freshness()
# Simulations only run when new results arrive, so their date is not the last workflow run
ui.foot(f"Results to {latest_result:%a %d %b %Y}"
        + (f" · Season simulation {last_simulation:%a %d %b %Y}" if last_simulation is not None else "")
        + " · Fixtures, results and odds: football-data.co.uk · Crests and league logos: TheSportsDB, shown only "
        'to identify the clubs and leagues · <a href="https://github.com/BillyGeros94/football-odds-predictor">'
        "Method and code ↗</a>")
