"""Draw the link-preview images (1200x630) shown when a page of the site is shared.

Writes web/assets/share/<page>.png for every page and web/assets/share/team/<slug>.png for
every club in web/data/team/. The cards carry no numbers that change: the live numbers go in
the page title, which functions/ fills in on every request. Run again when the clubs change
(a new season) or the design does.

Needs Playwright (pip install playwright, then playwright install chromium, or pass
--channel msedge to use an installed Edge). Run from the repository root:
    python tools/share_cards.py
"""
import argparse
import html
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

WEB = Path("web")
OUT = WEB / "assets" / "share"
FONTS = (WEB / "assets" / "fonts").resolve().as_uri()
LEAGUES = {"E0": "Premier League", "E1": "Championship"}

PAGES = {
    "home": ("Premier League · Championship", "Every match.", "Every hour.",
             "A model's chances for every Premier League and Championship match, refreshed until kick-off and set against the bookmakers.",
             "bar"),
    "match": ("Match", "Home, draw", "or away.",
              "One match: the model's chances against the bookmakers', why it leans the way it does, and both sides' ratings.",
              "bar"),
    "team": ("44 clubs", "Every club.", "Since 1993/94.",
             "Each club's rating and results since 1993/94, its next match, its last ten and how its season chances have moved.",
             "clubs"),
    "record": ("Live record", "Every call.", "Scored.",
               "Every prediction published before kick-off, checked against the result and against the bookmakers.",
               ""),
    "how": ("How it works", "The model", "v the market.",
            "How the chances are made and tested, and how close they come to the bookmakers'.",
            ""),
    "table": ("Season chances", "Every finish.", "Simulated.",
              "The table today, and how often each club finishes where when the rest of the season is played many times.",
              ""),
}

CSS = """
@font-face { font-family: "Tektur"; src: url("FONTS/tektur-latin.woff2") format("woff2"); font-weight: 400 900; }
@font-face { font-family: "Tektur"; src: url("FONTS/tektur-latin-ext.woff2") format("woff2"); font-weight: 400 900; }
@font-face { font-family: "Inter"; src: url("FONTS/inter-latin.woff2") format("woff2"); font-weight: 400 700; }
@font-face { font-family: "Inter"; src: url("FONTS/inter-latin-ext.woff2") format("woff2"); font-weight: 400 700; }
* { box-sizing: border-box; margin: 0; padding: 0; }
body { background: #000; }
.card { width: 1200px; height: 630px; position: relative; overflow: hidden; background: #0e0e0e; color: #fafafa;
        font-family: "Inter", sans-serif; padding: 56px 64px; }
.grid { position: absolute; inset: 0; background-image: linear-gradient(rgba(255,255,255,.045) 1px, transparent 1px),
        linear-gradient(90deg, rgba(255,255,255,.045) 1px, transparent 1px); background-size: 60px 60px;
        -webkit-mask-image: linear-gradient(90deg, transparent 40%, #000 100%); mask-image: linear-gradient(90deg, transparent 40%, #000 100%); }
.top { position: relative; display: flex; justify-content: space-between; font: 600 20px/1 "Inter"; letter-spacing: .14em;
       text-transform: uppercase; color: #8a8a8a; }
.dot { display: inline-block; width: 12px; height: 12px; border-radius: 50%; background: #52ff9d; margin-right: 12px;
       box-shadow: 0 0 0 6px rgba(82,255,157,.16); vertical-align: 1px; }
h1 { position: relative; font: 800 112px/.92 "Tektur"; text-transform: uppercase; margin-top: 64px; white-space: nowrap; }
h1 em { font-style: normal; color: #52ff9d; }
.lede { position: relative; font: 400 29px/1.38 "Inter"; color: #c4c4c4; margin-top: 30px; max-width: 920px; }
.bar { position: absolute; left: 64px; right: 64px; bottom: 56px; display: flex; gap: 6px; height: 18px; }
.bar i { display: block; height: 100%; border-radius: 3px; }
.clubs { position: absolute; left: 64px; right: 64px; bottom: 56px; display: grid; grid-template-columns: repeat(44, 1fr); gap: 5px; }
.clubs i { display: block; height: 18px; border-radius: 3px; background: #4d4d4d; }
.seasons { position: absolute; left: 64px; right: 64px; bottom: 128px; display: grid; grid-auto-flow: column; grid-auto-columns: 1fr; gap: 6px; }
.seasons .s i { display: block; height: 18px; border-radius: 3px; background: #4d4d4d; }
.seasons .s.E0 i { background: #52ff9d; }
.seasons .s.out i { background: transparent; box-shadow: inset 0 0 0 2px #262626; }
.seasons .s span { display: block; width: 0; white-space: nowrap; font: 600 15px/1 "Inter"; letter-spacing: .06em; color: #5f5f5f; margin-top: 10px; }
.clubs i.pl { background: #52ff9d; }
.name { position: relative; font: 800 150px/.9 "Tektur"; text-transform: uppercase; margin-top: 70px; white-space: nowrap; }
.what { position: absolute; left: 64px; bottom: 56px; font: 500 26px/1.4 "Inter"; color: #c4c4c4; }
.what b { color: #fafafa; font-weight: 600; }
.rule { position: absolute; left: 64px; bottom: 140px; width: 120px; height: 8px; border-radius: 3px; background: #52ff9d; }
""".replace("FONTS", FONTS)

FIT = """
for (const el of document.querySelectorAll("[data-fit]")) {
  const max = el.parentElement.clientWidth - 128;
  let size = parseFloat(getComputedStyle(el).fontSize);
  while (el.scrollWidth > max && size > 40) { size -= 2; el.style.fontSize = size + "px"; }
}
"""


def page_card(key, label, line1, line2, lede, extra):
    deco = ""
    if extra == "bar":
        deco = '<div class="bar"><i style="flex:46;background:#52ff9d"></i><i style="flex:27;background:#4d4d4d"></i><i style="flex:27;background:#262626"></i></div>'
    elif extra == "clubs":
        deco = '<div class="clubs">' + '<i class="pl"></i>' * 20 + "<i></i>" * 24 + "</div>"
    e = html.escape
    return (f'<div class="card" id="{key}"><div class="grid"></div>'
            f'<div class="top"><span><span class="dot"></span>Football odds</span><span>{e(label)}</span></div>'
            f'<h1 data-fit>{e(line1)}<br><em>{e(line2)}</em></h1><p class="lede">{e(lede)}</p>{deco}</div>')


def seasons_played(pts):
    """{season start year: league} from a club's matches (a season starts in July; 2019/20 ended that month)."""
    out = {}
    for date, _, league, _ in pts:
        year, month = int(date[:4]), int(date[5:7])
        out[year if month >= 8 or (month == 7 and year != 2020) else year - 1] = league
    return out


def team_card(slug, name, league, seasons, years):
    e = html.escape
    blocks = "".join(
        f'<div class="s {seasons.get(y, "out")}"><i></i><span>{y if y % 5 == 0 else "&nbsp;"}</span></div>'
        for y in years)
    top = sum(1 for y in years if seasons.get(y) == "E0")
    return (f'<div class="card" id="team-{slug}"><div class="grid"></div>'
            f'<div class="top"><span><span class="dot"></span>{e(LEAGUES[league])}</span><span>Football odds</span></div>'
            f'<div class="name" data-fit>{e(name)}</div>'
            f'<div class="seasons">{blocks}</div>'
            f'<p class="what"><b>Premier League in {top} of {len(years)} seasons</b> since 1993/94 · rating, results, season chances</p></div>')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--channel", help="browser channel, e.g. msedge (default: Playwright's Chromium)")
    args = parser.parse_args()

    teams = []
    for f in sorted((WEB / "data" / "team").glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        teams.append((f.stem, d["team"], d["league"], seasons_played(d["long"]["old"] + d["pts"])))
    last = max(max(s) for *_, s in teams)
    years = list(range(1993, last + 1))

    cards = [page_card(k, *v) for k, v in PAGES.items()] + [team_card(*t, years) for t in teams]
    doc = f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{''.join(cards)}<script>{FIT}</script></body></html>"

    (OUT / "team").mkdir(parents=True, exist_ok=True)
    page_file = OUT / "_cards.html"
    page_file.write_text(doc, encoding="utf-8")
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(channel=args.channel) if args.channel else p.chromium.launch()
            page = browser.new_page(viewport={"width": 1200, "height": 630})
            page.goto(page_file.resolve().as_uri())
            page.evaluate("document.fonts.ready.then(() => document.fonts.size)")
            page.wait_for_timeout(300)
            page.evaluate(FIT)
            for key in PAGES:
                page.locator(f"#{key}").screenshot(path=str(OUT / f"{key}.png"))
            for slug, *_ in teams:
                page.locator(f"#team-{slug}").screenshot(path=str(OUT / "team" / f"{slug}.png"))
            browser.close()
    finally:
        page_file.unlink(missing_ok=True)
    print(f"{len(PAGES)} page cards and {len(teams)} club cards written to {OUT}")


if __name__ == "__main__":
    main()
