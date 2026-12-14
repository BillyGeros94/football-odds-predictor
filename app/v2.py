"""The app's look, page by page: the styles and pieces of HTML every page is built from (page heads, cards, stats,
match rows, crests), links that open a match or a team inside the app, and the pill switches. Class names start
with "v-" so they never meet Streamlit's own."""
import base64
import html
import json
import re

import pandas as pd
import streamlit as st

from style import LEAGUES, crest_img, league_logo

UK = "Europe/London"
PAGES = {"matches": "views/upcoming.py", "record": "views/live_record.py", "table": "views/season.py",
         "how": "views/performance.py", "match": "views/match.py", "team": "views/teams.py"}

CSS = """
/* ---- page heads ---- */
.stApp p.v-label { font-size: 13px; font-weight: 400; color: var(--muted); margin: 0; }
.stApp .v-head { margin-top: 14px; }
.stApp .v-head h1, .stApp h2.v-h2 { font-family: 'Archivo', sans-serif; font-weight: 800; font-stretch: 112%;
  letter-spacing: -.025em; color: var(--ink); padding: 0; }
.stApp .v-head h1 { margin: 6px 0 0; font-size: clamp(40px, 7vw, 60px); line-height: 1.03; }
.stApp h2.v-h2 { margin: 2px 0 0; font-size: clamp(28px, 4.6vw, 38px); line-height: 1.05; }
.stApp .v-head h1 em, .stApp h2.v-h2 em { color: var(--muted); font-style: normal; font-weight: 500; font-stretch: 100%; }
.stApp .v-head h1 em { color: var(--on); background: var(--hi); font-weight: 700; padding: 0 .14em; border-radius: 4px;
  -webkit-box-decoration-break: clone; box-decoration-break: clone; }
.v-dot { color: var(--accent); font-style: normal; }
.stApp p.v-lede { color: var(--muted); margin: 10px 0 0; max-width: 62ch; font-size: 16px; line-height: 1.55; }
.stApp p.v-note { font-size: 13px; color: var(--muted); margin: 14px 0 0; max-width: 70ch; line-height: 1.5; }
.v-mono { font-family: var(--mono); }
/* ---- cards and stats ---- */
.stApp .v-card, [class*="st-key-card_"] { background: var(--soft); border: 1px solid var(--line); border-radius: 8px;
  padding: 22px; margin-top: 22px; }
[class*="st-key-card_"] { gap: .4rem; }
.stApp h2.v-h2 { margin-bottom: 0 !important; }
[class*="st-key-card_"] [data-testid="stElementContainer"]:has(h2.v-h2) { margin-bottom: 12px; }
[class*="st-key-card_"] [data-testid="stImage"] img { border-radius: 6px; }
.v-ctop { display: flex; justify-content: space-between; align-items: flex-end; gap: 16px; flex-wrap: wrap; }
.v-grid3 { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; margin-top: 18px; }
.v-stat { border-top: 1px solid var(--line2); padding-top: 12px; }
.v-stat .v-k { font-size: 13px; color: var(--muted); }
.v-stat b { display: block; font-family: var(--mono); font-weight: 400; font-size: clamp(20px, 4vw, 30px); margin-top: 4px;
  line-height: 1.15; color: var(--ink); }
.v-stat b.w { font-family: 'Archivo', sans-serif; font-weight: 500; }
.v-stat b.up { color: var(--accent); }
.v-stat small { display: block; font-size: 13px; color: var(--muted); margin-top: 2px; }
.v-legend { display: flex; flex-wrap: wrap; gap: 16px; margin-top: 10px; font-size: 13px; color: var(--muted); }
.v-legend span { display: flex; align-items: center; gap: 6px; }
.v-legend i { width: 10px; height: 10px; border-radius: 50%; display: inline-block; }
.v-tag { font-size: 13px; border: 1px solid var(--line2); border-radius: 6px; padding: 0 8px; color: var(--ink2); }
@media (max-width: 620px) { .v-grid3 { gap: 10px; } .stApp .v-card, [class*="st-key-card_"] { padding: 18px; border-radius: 8px; } }
/* ---- crests ---- */
.v-cr { display: inline-block; flex: none; border: 1px solid var(--line2); border-radius: 50%; }
img.crest { object-fit: contain; flex: none; }
/* crests in grey everywhere (except a team page's own crest); a club takes its colours when you point at it */
.v-row img.crest, .v-trow img.crest, .v-mt img.crest, .v-fl img.crest, .v-side img.crest, .v-otd img.crest { filter: grayscale(1);
  transition: filter .6s cubic-bezier(.22, 1, .36, 1); }
[class*="st-key-lk_"]:hover img.crest, .v-flip:hover img.crest, .v-mt:hover img.crest, .v-otd:hover img.crest, img.crest:hover { filter: none; }
/* ---- days and match rows ---- */
.stApp p.v-day { margin: 28px 0 0; padding: 0 6px 8px; font-size: 14px; font-weight: 400; color: var(--muted);
  border-bottom: 1px solid var(--line2); display: flex; justify-content: space-between; gap: 12px; }
.v-row { display: grid; grid-template-columns: 86px minmax(0, 1fr) minmax(80px, 190px) 62px; align-items: center;
  gap: 16px; padding: 14px 6px; border-bottom: 1px solid var(--line); border-radius: 6px;
  transition: background .25s cubic-bezier(.22, 1, .36, 1); }
.v-row.past { opacity: .62; }
.v-row .t { font-family: var(--mono); font-size: 15px; line-height: 1.3; display: flex; flex-direction: column; gap: 3px;
  color: var(--ink); }
.v-row .t small { font-family: 'Archivo', sans-serif; font-size: 13px; color: var(--muted); }
.v-row .t small.soon { color: var(--accent); }
.v-teams { display: flex; flex-direction: column; gap: 5px; font-size: 16px; font-weight: 500; color: var(--ink); }
.v-tm { display: flex; align-items: center; gap: 9px; min-width: 0; }
.v-tm span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.v-seg { display: flex; gap: 2px; height: 6px; }
.v-seg i { display: block; height: 6px; background: var(--faint); border-radius: 1px; }
.v-seg i:first-child { border-radius: 3px 1px 1px 3px; } .v-seg i:last-child { border-radius: 1px 3px 3px 1px; }
.v-seg i.on { background: var(--hi); }
.v-pv { text-align: right; }
.v-pct { font-family: var(--mono); font-size: 20px; display: block; line-height: 1.1; color: var(--ink); }
.v-pick { font-size: 13px; color: var(--muted); display: block; }
@media (max-width: 620px) {
  .v-row { grid-template-columns: 62px minmax(0, 1fr) 54px; gap: 12px; }
  .v-row .v-seg { grid-column: 2 / 4; grid-row: 2; }
  .v-row .t { font-size: 14px; }
}
/* the smallest phones: a narrower time column and a size smaller, so long club names stay whole */
@media (max-width: 400px) {
  .v-row { grid-template-columns: 54px minmax(0, 1fr) 50px; gap: 10px; padding: 14px 2px; }
  .v-teams { font-size: 15px; }
  .v-tm { gap: 7px; }
  .stApp [class*="st-key-sw_"] .stButton button img { width: 14px !important; height: 14px !important; }
  .stApp [class*="st-key-sw_"] .stButton button { padding: 0 4px; }
  .stApp [class*="st-key-sw_"] .stButton button p { font-size: 12.5px; }
}
/* ---- a block of HTML with an in-app link laid over it (keys "lk_...") ---- */
[class*="st-key-lk_"] { position: relative; gap: 0; }
/* Streamlit pulls some Markdown blocks up by 1rem; a linked block must keep its own height */
[class*="st-key-lk_"] [data-testid="stMarkdownContainer"], .st-key-tbl [data-testid="stMarkdownContainer"] {
  margin-bottom: 0 !important; }
[class*="st-key-lk_"] > [data-testid="stElementContainer"]:has([data-testid="stPageLink"]) { position: absolute;
  inset: 0; z-index: 2; margin: 0; }
[class*="st-key-lk_"] > [data-testid="stElementContainer"]:has([data-testid="stPageLink"]) { width: auto !important;
  max-width: none !important; }
[class*="st-key-lk_"] [data-testid="stPageLink"], [class*="st-key-lk_"] [data-testid="stPageLink"] > div,
[class*="st-key-lk_"] [data-testid="stPageLink"] a { width: 100% !important; max-width: none !important;
  height: 100% !important; }
[class*="st-key-lk_"] [data-testid="stPageLink"] a { padding: 0; border-radius: 6px; background: transparent; }
[class*="st-key-lk_"] [data-testid="stPageLink"] a * { opacity: 0; }
[class*="st-key-lk_"] [data-testid="stPageLink"] a:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
[class*="st-key-lk_"]:hover .v-row, [class*="st-key-lk_"]:hover .v-trow { background: var(--soft); }
[class*="st-key-card_"] [class*="st-key-lk_"]:hover .v-row { background: var(--raised); }
/* ---- pill buttons: the back link, the pager, plain links styled as pills (keys "pill_...") ---- */
[class*="st-key-pill_"] [data-testid="stPageLink"] a, [class*="st-key-pill_"] .stButton button {
  display: inline-flex; align-items: center; gap: 8px; border: 1px solid var(--line2) !important; border-radius: 6px !important;
  padding: 0 16px; min-height: 40px; background: transparent !important; }
[class*="st-key-pill_"] [data-testid="stPageLink"] a p, [class*="st-key-pill_"] .stButton button p {
  font-size: 14px; color: var(--muted) !important; }
[class*="st-key-pill_"] [data-testid="stPageLink"] a:hover p, [class*="st-key-pill_"] .stButton button:hover p {
  color: var(--ink) !important; }
.st-key-pager { width: fit-content !important; gap: 6px; }
.st-key-pager [data-testid="stElementContainer"] { width: auto !important; }
.st-key-pager .stButton button { width: 44px; height: 44px; min-height: 44px; padding: 0; justify-content: center;
  border: 1px solid var(--line2) !important; border-radius: 6px !important; background: var(--soft) !important;
  transition: border-color .3s, background .3s; }
.st-key-pager .stButton button:hover { border-color: var(--ink) !important; background: var(--raised) !important; }
.st-key-pager .stButton button p { font-size: 18px; color: var(--ink); }
/* Streamlit's chart toolbar (data, download, full screen): hidden, the charts stay clean */
[data-testid="stElementToolbar"] { display: none !important; }
/* ---- switches: one pill group of buttons (keys "sw_..."), the chosen one lit ---- */
[class*="st-key-sw_"] { width: fit-content !important; max-width: 100%; flex-wrap: wrap; gap: 4px; margin-top: 24px;
  background: var(--soft); border: 1px solid var(--line); border-radius: 6px; padding: 4px; }
[class*="st-key-sw_"] [data-testid="stElementContainer"] { width: auto !important; flex: 0 0 auto; }
[class*="st-key-sw_"] .stButton button { min-height: 40px; padding: 0 14px; border-radius: 6px !important;
  background: transparent !important; border: 0 !important; box-shadow: none; transition: color .2s, background .2s; }
[class*="st-key-sw_"] .stButton button p { font-size: 14px; color: var(--muted) !important; white-space: nowrap;
  display: flex; align-items: center; gap: 8px; }
[class*="st-key-sw_"] .stButton button:hover p { color: var(--ink) !important; }
[class*="st-key-sw_"] .stButton button img { width: 20px; height: 20px; max-height: none; object-fit: contain; }
[class*="st-key-sw_"] .stButton button[kind="primary"] { background: var(--ink) !important; box-shadow: none; }
[class*="st-key-sw_"] .stButton button[kind="primary"] p { color: var(--bg) !important; }
@media (max-width: 620px) {   /* one line on a phone, as in v2 */
  [class*="st-key-sw_"] { flex-wrap: nowrap; width: 100% !important; }
  [class*="st-key-sw_"] [data-testid="stElementContainer"] { flex: 1 1 auto; min-width: 0; }
  [class*="st-key-sw_"] .stButton button { width: 100%; padding: 0 8px; }
  [class*="st-key-sw_"] .stButton button p { font-size: 13px; gap: 6px; }
}
/* ---- the main button (green) ---- */
.v-btn { border: 0; border-radius: 6px; padding: 0 20px; background: var(--hi); color: var(--on); font: inherit;
  font-weight: 600; min-height: 44px; cursor: pointer; }
.v-btn:focus-visible { outline: 2px solid var(--accent); outline-offset: 3px; }
/* ---- tables built as rows (the season table): keys "lk_t..." ---- */
.v-thd, .v-trow { display: grid; align-items: center; gap: 8px; padding: 9px 8px; font-size: 15px; color: var(--ink);
  border-bottom: 1px solid var(--line); border-radius: 0; }
.v-thd { font-size: 13px; color: var(--muted); border-bottom: 1px solid var(--line2); padding: 8px; margin-top: 16px; }
.v-trow .n, .v-thd .n { text-align: right; font-family: var(--mono); }
.v-thd .n { font-family: inherit; }
.v-trow .pos { color: var(--muted); font-family: var(--mono); }
.v-trow .v-club { display: flex; align-items: center; gap: 9px; font-weight: 500; min-width: 0; }
.v-trow .v-club span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.v-trow.cut { border-bottom: 1px solid var(--line2); }
.v-pc { text-align: right; }
.v-pc span { display: inline-block; min-width: 52px; padding: 2px 6px; border-radius: 6px; text-align: right;
  background: linear-gradient(90deg, color-mix(in srgb, var(--hi) 45%, transparent) var(--w), transparent var(--w));
  font-family: var(--mono); font-size: 14px; }
.v-hscroll { overflow-x: auto; }
/* ---- lists of past matches (head to head, a team's last matches) ---- */
.v-mt { display: grid; grid-template-columns: 86px minmax(0, 1fr) auto; gap: 12px; padding: 9px 0;
  border-top: 1px solid var(--line); font-size: 15px; color: var(--ink); align-items: baseline; }
.v-mt > span:first-child { color: var(--muted); font-size: 13px; font-family: var(--mono); }
.v-mt .v-ch { font-family: var(--mono); font-size: 13px; color: var(--muted); }
@media (max-width: 620px) { .v-mt { grid-template-columns: 70px minmax(0, 1fr) auto; gap: 10px; } }
.v-hh { display: flex; gap: 5px; flex-wrap: wrap; margin-top: 16px; }
.v-hd { width: 26px; height: 26px; border-radius: 50%; display: grid; place-items: center; font-size: 13px;
  font-family: var(--mono); }
.v-hd.W { background: var(--hi); color: var(--on); }
.v-hd.D { background: var(--raised); box-shadow: inset 0 0 0 1px var(--line2); color: var(--ink); }
.v-hd.L { box-shadow: inset 0 0 0 1px var(--faint); color: var(--muted); }
/* ---- one match: the top bar, the duel, the pitch, odds, the simulation, ratings ---- */
.st-key-mtop { justify-content: space-between; align-items: center; flex-wrap: nowrap; gap: 12px; }
.st-key-mtop [data-testid="stElementContainer"] { width: auto !important; }
.st-key-mtop > div { flex: 0 0 auto !important; width: auto !important; }
.st-key-duel { display: grid !important; grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr); align-items: center;
  gap: 12px; margin: 26px 0 22px; }
.v-side { display: flex; flex-direction: column; align-items: center; gap: 12px; text-align: center; padding: 6px 0; }
.v-side b, .v-thead h1 { font-family: 'Archivo', sans-serif; font-stretch: 112%; font-weight: 800; letter-spacing: -.025em;
  font-size: clamp(26px, 5vw, 44px); line-height: 1.02; color: var(--ink); }
/* phones: the two clubs share the row and the kick-off moves to a line below; a name sizes to its half,
   so the longest single word (Middlesbrough) still fits */
@media (max-width: 480px) {
  .st-key-duel { grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 14px 10px; }
  .st-key-duel > [data-testid="stElementContainer"]:has(.v-mid) { grid-column: 1 / -1; grid-row: 2; }
  .stApp .st-key-duel .v-mid { flex-direction: row; flex-wrap: wrap; justify-content: center; align-items: center; gap: 4px 12px; }
  .v-side { container-type: inline-size; width: 100%; }
  .v-side b { font-size: min(26px, 12.4cqi); }
}
[class*="st-key-lk_"]:hover .v-side b { text-decoration: underline; text-decoration-thickness: 1px; text-underline-offset: 5px; }
.v-mid { display: flex; flex-direction: column; align-items: center; gap: 6px; text-align: center; font-size: 13px;
  color: var(--muted); }
.v-mid .k { font-family: var(--mono); font-size: 20px; color: var(--ink); }
.v-sr { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
.v-pitch { position: relative; border-radius: 8px; overflow: hidden; background: var(--soft); border: 1px solid var(--line);
  aspect-ratio: 1000 / 520; }
.v-zones, .v-plab { position: absolute; inset: 0; display: flex; }
.v-zones div, .v-plab div { height: 100%; transition: width 1.1s cubic-bezier(.22, 1, .36, 1); }
.v-zones .lead { background: color-mix(in srgb, var(--hi) 26%, transparent); }
.v-zones div + div { border-left: 1px dashed var(--line2); }
.v-zones .lead + div, .v-zones div + .lead { border-left: 2px solid var(--accent); }
.v-pitch svg { position: absolute; inset: 0; width: 100%; height: 100%; }
.v-pitch svg * { fill: none; stroke: var(--ink); stroke-opacity: .28; stroke-width: 2; vector-effect: non-scaling-stroke; }
.v-plab div { display: flex; flex-direction: column; justify-content: center; align-items: center; text-align: center;
  overflow: hidden; }
.v-plab b { font-family: var(--mono); font-weight: 400; font-size: clamp(22px, 5vw, 46px); line-height: 1; color: var(--ink); }
.v-plab span { font-size: 13px; color: var(--muted); margin-top: 6px; white-space: nowrap; }
.v-plab .lead span { color: var(--accent); }
/* phones: a narrow zone's label sits on the penalty box, so the lines stop short of the text */
@media (max-width: 480px) { .v-plab div:not(.lead) b, .v-plab div:not(.lead) span { background: var(--soft);
  padding: 2px 4px; border-radius: 3px; } .v-plab div:not(.lead) span { margin-top: 2px; } }
.v-odds { margin-top: 14px; }
.v-or { display: grid; grid-template-columns: minmax(0, 1fr) 90px 90px; gap: 12px; padding: 10px 0;
  border-top: 1px solid var(--line); align-items: center; color: var(--ink); font-size: 16px; }
.v-or span:not(:first-child) { text-align: right; font-family: var(--mono); }
.v-or.h { color: var(--muted); font-size: 13px; border-top: 0; }
.v-or.h span { font-family: inherit !important; }
.v-or.on span:first-child { color: var(--accent); }
.v-bins { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 18px; margin-top: 18px; min-height: 190px;
  align-items: end; border-bottom: 1px solid var(--line2); }
.v-bin .sq { display: flex; flex-wrap: wrap-reverse; gap: 3px; }
.v-bin .sq i { width: 10px; height: 10px; border-radius: 2px; background: var(--faint); }
.v-bin.h .sq i { background: var(--hi); }
.v-bin .n { display: flex; flex-direction: column; gap: 2px; padding: 10px 0; font-size: 13px; color: var(--muted); }
.v-bin .n span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.v-bin .n b { font-family: var(--mono); font-weight: 400; font-size: 22px; color: var(--ink); }
.v-verdict { margin: 14px 0 0; color: var(--ink2); min-height: 3.1em; }
.st-key-duo { display: grid !important; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; margin-top: 14px; }
.v-tile { border-top: 1px solid var(--line2); padding-top: 12px; font-size: 13px; color: var(--muted); }
.v-tile b { display: block; font-family: var(--mono); font-weight: 400; font-size: 24px; color: var(--ink); }
[class*="st-key-lk_"]:hover .v-tile .go { color: var(--ink); }
/* ---- the record: a dot per match by day, then cards that turn over ---- */
.v-map { display: flex; gap: 4px; margin-top: 26px; overflow-x: auto; padding-bottom: 6px; }
.v-md { flex: 1 0 34px; display: flex; flex-direction: column; align-items: center; gap: 4px; background: none; border: 0;
  padding: 8px 0; border-radius: 8px; justify-content: flex-end; cursor: pointer; font: inherit; color: inherit; }
.v-md:hover { background: var(--soft); }
.v-md.sel { background: var(--raised); box-shadow: inset 0 0 0 1px var(--line2); }
.v-md i { width: 12px; height: 12px; border-radius: 50%; background: var(--faint); flex: none; }
.v-md i.r { background: var(--hi); }
.v-md small { font-family: var(--mono); font-size: 13px; color: var(--muted); margin-top: 4px; }
.v-md em { font-style: normal; font-size: 13px; color: var(--muted); height: 1.4em; white-space: nowrap; }
.v-md:focus-visible, .v-flip:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.v-cards { display: grid; grid-template-columns: repeat(auto-fill, minmax(250px, 1fr)); gap: 10px; margin-top: 16px; }
.v-flip { border: 0; background: none; padding: 0; text-align: left; perspective: 900px; font: inherit; color: var(--ink);
  cursor: pointer; }
.v-fi { display: grid; transition: transform .7s cubic-bezier(.22, 1, .36, 1); transform-style: preserve-3d; }
.v-flip.on .v-fi { transform: rotateY(180deg); }
.v-fc { grid-area: 1 / 1; backface-visibility: hidden; -webkit-backface-visibility: hidden; background: var(--bg);
  border: 1px solid var(--line); border-radius: 6px; padding: 14px; display: flex; flex-direction: column; gap: 6px; }
.v-fc.bk { transform: rotateY(180deg); }
.v-fc.bk.ok { border-color: var(--accent); }
.v-fl { display: flex; align-items: center; gap: 9px; font-weight: 500; font-size: 16px; }
.v-fl .sc { margin-left: auto; font-family: var(--mono); font-weight: 400; font-size: 18px; }
.v-fm { display: flex; justify-content: space-between; gap: 8px; font-size: 13px; color: var(--muted); margin-top: 4px;
  flex-wrap: wrap; }
.v-fm .ok { color: var(--accent); }
/* ---- a team: its head, the rating chart ---- */
.v-thead { display: flex; align-items: center; gap: 18px; margin-top: 22px; flex-wrap: wrap; }
.v-thead h1 { margin: 0; padding: 0; font-size: clamp(40px, 7vw, 60px); line-height: 1.03; }
.v-chart { position: relative; margin-top: 20px; }
.v-chart svg { display: block; width: 100%; height: 300px; touch-action: pan-y; }
.v-chart text { font-family: var(--mono); font-size: 13px; fill: var(--muted); }
.v-tip { position: absolute; top: 0; pointer-events: none; background: var(--raised); border: 1px solid var(--line2);
  border-radius: 6px; padding: 6px 10px; font-size: 13px; white-space: nowrap; opacity: 0; transition: opacity .15s;
  color: var(--ink); }
/* ---- how it works: the gap bar and the steps ---- */
.v-gap { margin-top: 46px; position: relative; }
.v-gap .tr { height: 10px; border-radius: 5px; background: var(--raised); box-shadow: inset 0 0 0 1px var(--line2);
  overflow: hidden; }
.v-gap .tr i { display: block; height: 100%; width: 0; background: var(--hi); border-radius: 3px;
  transition: width 1.2s cubic-bezier(.22, 1, .36, 1) .2s; }
.v-gap .mk { position: absolute; top: -26px; transform: translateX(-50%); font-size: 13px; white-space: nowrap;
  font-family: var(--mono); color: var(--ink); }
.v-gap .ends { display: flex; justify-content: space-between; gap: 12px; margin-top: 8px; font-size: 13px; color: var(--muted); }
.v-gap .ends span:last-child { text-align: right; }
.v-steps { margin-top: 24px; }
.v-step { display: grid; grid-template-columns: 56px minmax(0, 1fr); gap: 18px; padding: 30px 0; border-top: 1px solid var(--line); }
.v-step .k { font-family: 'Archivo', sans-serif; font-stretch: 112%; font-weight: 800; letter-spacing: -.025em; font-size: 40px;
  line-height: 1; color: var(--accent); }
.stApp .v-step h3 { margin: 0 0 6px; padding: 0; font-size: 21px; font-weight: 500; font-stretch: 100%; letter-spacing: 0;
  color: var(--ink); }
.stApp .v-step p { margin: 0; color: var(--ink2); max-width: 62ch; }
/* ---- the ball on the pitch ---- */
.v-ball { position: absolute; left: 50%; top: 50%; width: 14px; height: 14px; margin: -7px 0 0 -7px; border-radius: 50%;
  background: var(--ink); box-shadow: 0 0 0 3px color-mix(in srgb, var(--bg) 70%, transparent); opacity: 0;
  transition: left 1.25s cubic-bezier(.22, 1, .36, 1), opacity .4s; z-index: 1; }
.v-ball.in { opacity: 1; }
.v-ball.hop { animation: v-hop .9s cubic-bezier(.22, 1, .36, 1) 2; }
@keyframes v-hop { 40% { transform: translateY(-14px); } 70% { transform: translateY(0); } 85% { transform: translateY(-4px); } }
.v-net { position: absolute; top: 37.7%; height: 24.6%; width: 4.8%; background: var(--hi); opacity: 0;
  pointer-events: none; }
.v-net.l { left: .6%; } .v-net.r { right: .6%; }
.v-net.hit { animation: v-net 1.1s cubic-bezier(.22, 1, .36, 1); }
@keyframes v-net { 25% { opacity: .55; } 100% { opacity: 0; } }
/* ---- charts drawn by Streamlit inside cards ---- */
[class*="st-key-card_"] [data-testid="stVegaLiteChart"] { margin-top: 8px; }
.v-anim { animation: v-rise .7s cubic-bezier(.22, 1, .36, 1); }
@keyframes v-rise { from { opacity: 0; transform: translateY(14px); } to { opacity: 1; transform: none; } }
@media (prefers-reduced-motion: reduce) { .v-anim, .v-anim * { animation: none !important; transition: none !important; } }
"""

esc = html.escape


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")


def match_id(m):
    return f"{pd.Timestamp(m['match_date']):%Y-%m-%d}-{slug(m['home'])}-{slug(m['away'])}"


def crest(team, px=22, size="tiny"):
    """A team's crest, or an empty ring of the same size if it has none."""
    return crest_img(team, px, size) or f'<span class="v-cr" style="width:{px}px;height:{px}px"></span>'


def league_img(code, px=20, size="tiny"):
    url = league_logo(code, size)
    return f'<img class="crest" src="{esc(url)}" alt="" width="{px}" height="{px}">' if url else ""


def dot(text):
    """Escaped text whose closing full stop is set in green (the brand's mark)."""
    s = esc(text)
    return s[:-1] + '<i class="v-dot">.</i>' if s.endswith(".") and not s.endswith("..") else s


def head(label, title, tail=None, lede=None):
    """A page's opening: a small label, the title (its tail on a green block) and one line of explanation."""
    t = f"{dot(title)} <em>{esc(tail)}</em>" if tail else dot(title)
    lede_html = f'<p class="v-lede">{esc(lede)}</p>' if lede else ""
    st.markdown(f'<div class="v-head v-anim"><p class="v-label">{esc(label)}</p><h1>{t}</h1>{lede_html}</div>',
                unsafe_allow_html=True)


def card_head(label, title, tail=None):
    t = f"{esc(title)} <em>{dot(tail)}</em>" if tail else dot(title)
    return f'<p class="v-label">{esc(label)}</p><h2 class="v-h2">{t}</h2>'


def stat(label, value, small="", cls=""):
    return (f'<div class="v-stat"><span class="v-k">{esc(label)}</span><b class="{cls}">{esc(value)}</b>'
            f'{f"<small>{esc(small)}</small>" if small else ""}</div>')


def grid3(*stats):
    return f'<div class="v-grid3">{"".join(stats)}</div>'


def status(kickoff, now):
    """Countdown to kick-off, or where the match is; "soon" lights it green (under three hours, or playing)."""
    if pd.isna(kickoff):
        return "", ""
    mins = round((kickoff - now).total_seconds() / 60)
    if mins > 0:
        d, h, m = mins // 1440, mins % 1440 // 60, mins % 60
        return (f"in {d}d {h}h" if d else f"in {h}h {m}m" if h else f"in {m}m"), ("soon" if mins < 180 else "")
    return ("Playing now", "soon") if now < kickoff + pd.Timedelta(minutes=115) else ("Awaiting result", "")


def pick_of(m):
    probs = [m["prob_home"], m["prob_draw"], m["prob_away"]]
    return max(range(3), key=probs.__getitem__), probs


def kick_time(m):
    return m["kickoff"].tz_convert(UK).strftime("%H:%M") if pd.notna(m["kickoff"]) else "TBC"


def row_html(m, now, small=None, pick_label=None):
    """One match as a row: kick-off and countdown, both teams, the chances with the pick lit, the pick."""
    k, probs = pick_of(m)
    text, cls = status(m["kickoff"], now)
    if small is not None:
        text, cls = small, ""
    seg = "".join(f'<i class="{"on" if j == k else ""}" style="width:{p * 100:.2f}%"></i>' for j, p in enumerate(probs))
    teams = "".join(f'<span class="v-tm">{crest(t)}<span>{esc(t)}</span></span>' for t in (m["home"], m["away"]))
    past = pd.notna(m["kickoff"]) and m["kickoff"] <= now
    return (f'<div class="v-row{" past" if past else ""}">'
            f'<span class="t">{kick_time(m)}<small class="{cls}">{esc(text)}</small></span>'
            f'<span class="v-teams">{teams}</span><span class="v-seg" aria-hidden="true">{seg}</span>'
            f'<span class="v-pv"><span class="v-pct">{probs[k] * 100:.0f}%</span>'
            f'<span class="v-pick">{esc(pick_label or ("Home", "Draw", "Away")[k])}</span></span></div>')


def linked(key, html_block, page, params, label):
    """A block of HTML that opens another page of the app when clicked (an in-app link laid over it)."""
    with st.container(key=f"lk_{key}"):
        st.markdown(html_block, unsafe_allow_html=True)
        st.page_link(PAGES[page], label=label, query_params=params)


def match_link(key, m, now, **kw):
    k, probs = pick_of(m)
    linked(key, row_html(m, now, **kw), "match", {"m": match_id(m)},
           f"{m['home']} v {m['away']}: home {probs[0]:.0%}, draw {probs[1]:.0%}, away {probs[2]:.0%}. Open the match")


def switch(key, options, state_key, default):
    """A pill group of buttons; returns the chosen option. options: [(value, label, logo league code or None)]."""
    chosen = st.session_state.setdefault(state_key, default)

    def pick(value):
        st.session_state[state_key] = value

    with st.container(key=f"sw_{key}", horizontal=True):
        for value, label, logo in options:
            url = league_logo(logo) if logo else None
            st.button(f"![]({url}) {label}" if url else label, key=f"swb_{key}_{value}",
                      type="primary" if chosen == value else "secondary", on_click=pick, args=(value,))
    return chosen


def league_options(with_all=True):
    opts = [("all", "All matches", None)] if with_all else []
    return opts + [(code, name, code) for code, name in LEAGUES.items()]


def widget(key, body, script=""):
    """HTML that runs its own script (the animations, the simulation, the record's cards, the rating chart).

    Streamlit cleans st.html with DOMPurify, which drops SVG and any script whose text holds a tag-like "<", so the
    HTML and the script travel base64-encoded and a short loader puts them in place. The script gets `root`, this
    block's element, so two widgets never reach into each other, and `reduce`, true when motion is turned down."""
    wid = f"vw-{slug(key)}"
    packed = base64.b64encode(json.dumps({"html": body, "js": script}).encode()).decode()
    st.html(f'<div id="{wid}"></div><script>(function () {{ const root = document.getElementById("{wid}"); '
            f'if (!root) return; const w = JSON.parse(new TextDecoder().decode(Uint8Array.from(atob("{packed}"), '
            f'(c) => c.charCodeAt(0)))); root.innerHTML = w.html; '
            f'const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches; '
            f'if (w.js) new Function("root", "reduce", w.js)(root, reduce); }})();</script>',
            unsafe_allow_javascript=True)



def chart(c):
    """Draw an Altair chart inside a card: no background of its own (the card's shows through), no frame, long
    axis labels kept whole."""
    st.altair_chart(c.configure(background="transparent").configure_view(strokeWidth=0)
                    .configure_axis(labelLimit=320), width="stretch")


def pct(x):
    return f"{x * 100:.0f}%"


def spark(values, width=100, height=40):
    """A small line of a series, as SVG, scaled to its own range."""
    v = [float(x) for x in values]
    if len(v) < 2:
        return ""
    lo, hi = min(v), max(v)
    pts = " ".join(f"{i / (len(v) - 1) * width:.2f},{height - 2 - (x - lo) / max(1e-9, hi - lo) * (height - 4):.2f}"
                   for i, x in enumerate(v))
    return (f'<svg viewBox="0 0 {width} {height}" preserveAspectRatio="none" aria-hidden="true" '
            f'style="display:block;width:100%;height:46px;margin-top:8px"><polyline points="{pts}" fill="none" '
            f'stroke="var(--ink)" stroke-width="1.5" vector-effect="non-scaling-stroke"/></svg>')
