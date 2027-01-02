// One team (v2 views/teams.py), opened from the Table or a match: its rating now and at its peak, its Elo since
// 2015/16 (the model's own) or since 1993/94 (the long run) with the division it played in, its next match, its results
// since 1993/94, its last ten and how its season chances have moved. With no team in the address, every club to pick from.
import { boot, ukToday, division, load, esc, slug, crest, dot, reveal, countUp, status, time, reduce } from "./core.js";
import { lineChart } from "./charts.js";

boot();
const $ = (s, el = document) => el.querySelector(s);
const DAY = 864e5, t = (d) => Date.parse(d + "T12:00:00Z");
const NAMES = { E0: "Premier League", E1: "Championship" };
const SETTLED = "1995-08-01";   // in the first two seasons the long-run ratings are still finding their places
const SERIES = { Title: "s-model", "Top 4": "s-pre", "Top 2": "s-pre", "Play-offs": "s-four", Down: "s-close" };
const sampleTag = (on) => (on ? '<span class="tag">Sample</span>' : "");
const runDay = (r, o = { month: "short" }) => new Date(r).toLocaleDateString("en-GB", { day: "numeric", ...o, timeZone: "UTC" });
const fmtDay = (d, o) => new Date(t(d)).toLocaleDateString("en-GB", { ...o, timeZone: "UTC" });

function failed(what) {
  $(".body").innerHTML = `<p class="none" role="status">${esc(what)} Try again in a minute, or go back to the <a href="/table/">Table</a>.</p>`;
}

// ---- every club, by league: the page with no team chosen ----
async function picker(title = "Pick a team", lede = "Its rating and results since 1993/94, its next match and its last ten.") {
  document.title = "Football odds · Teams";
  let T;
  try { T = await load("teams"); } catch { return failed("The clubs could not be loaded."); }
  $(".thead").outerHTML = `<section class="head"><p class="lbl"><span>Teams</span></p>
    <h1 class="title"><span class="ln"><span>${dot(`${title}.`)}</span></span></h1>
    <p class="lede">${esc(lede)}</p></section>`;
  $(".body").innerHTML = Object.entries(T.leagues).map(([lg, L]) => `<section class="pick reveal"><p class="lbl"><img src="${esc(L.logo)}/tiny" alt="" width="18" height="18">${esc(L.name)}</p>
    <div class="clubs">${T.teams.filter((x) => x.league === lg).map((x) => `<a class="club-t reveal" href="/team/?team=${x.slug}">${crest(T.crests, x.team)}<span>${esc(x.team)}</span><i aria-hidden="true">&gt;</i></a>`).join("")}</div></section>`).join("");
  reveal(document.querySelectorAll(".body .reveal"));
}

// ---- the rating after every match, drawn to the box's width; a strip under the line shows the division ----
// P: [date, rating, league, result] per match; show(P) swaps the line for another one
function eloChart(box, P, team) {
  const tip = $(".tip", box);
  const draw = (animate) => {
    const W = box.clientWidth, phone = W < 560, H = phone ? 260 : 320, L = phone ? 42 : 50, R = 12, T = 30, B = 48;
    const x0 = t(P[0][0]), x1 = t(P.at(-1)[0]);
    const vals = P.map((p) => p[1]);
    const lo = Math.floor((Math.min(...vals) - 15) / 50) * 50, hi = Math.ceil((Math.max(...vals) + 15) / 50) * 50;
    const X = (d) => L + ((t(d) - x0) / Math.max(1, x1 - x0)) * (W - L - R), Y = (v) => T + ((hi - v) / (hi - lo)) * (H - T - B);
    const at = P.map((p) => t(p[0])), px0 = P.map((p) => X(p[0]));   // worked out once: the long line has 1,400 matches
    const near = (i) => i > 0 && at[i] - at[i - 1] <= 180 * DAY;
    let d = "";
    P.forEach((p, i) => { d += (near(i) ? "L" : "M") + px0[i].toFixed(1) + " " + Y(p[1]).toFixed(1); });
    const step = (hi - lo) / 50 > 6 ? 100 : 50, ys = [];
    for (let v = lo; v <= hi; v += step) ys.push(v);
    const y0 = +P[0][0].slice(0, 4), y1 = +P.at(-1)[0].slice(0, 4), xs = [];
    const fit = Math.max(1, Math.floor((W - L - R) / 56)), every = [1, 2, 3, 5, 10].find((e) => (y1 - y0) / e <= fit) || 10;
    for (let y = y0 + 1; y <= y1; y++) if (every === 1 || (every < 5 ? (y - y0 - 1) % every === 0 : y % every === 0)) xs.push(y);
    // one block for each run of matches in the same division
    const runs = [];
    P.forEach((p, i) => {
      const last = runs.at(-1);
      if (last && near(i) && last.lg === p[2]) last.x1 = px0[i];
      else { if (last && near(i)) last.x1 = px0[i]; runs.push({ lg: p[2], x0: px0[i], x1: px0[i] + 2 }); }
    });
    const strip = runs.map((u) => `<rect class="dv ${u.lg}" x="${u.x0.toFixed(1)}" y="${H - B + 12}" width="${Math.max(1, u.x1 - u.x0).toFixed(1)}" height="6"/>`).join("");
    const settled = P.filter((p) => p[0] >= SETTLED);
    const pk = (settled.length ? settled : P).reduce((a, b) => (b[1] > a[1] ? b : a)), px = X(pk[0]), py = Y(pk[1]);
    const anchor = px > W - 150 ? "end" : px < L + 100 ? "start" : "middle";
    box.querySelector("svg")?.remove();
    box.insertAdjacentHTML("afterbegin", `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img"
      aria-label="${esc(`${team}'s Elo rating after every match since ${y0}, peak ${Math.round(pk[1])} in ${pk[0].slice(0, 4)}`)}">
      ${ys.map((v) => `<line class="grid" x1="${L}" x2="${W - R}" y1="${Y(v)}" y2="${Y(v)}"/><text x="${L - 8}" y="${Y(v) + 4}" text-anchor="end">${v}</text>`).join("")}
      ${xs.map((y) => `<text x="${X(y + "-01-01")}" y="${H - 8}" text-anchor="middle">${y}</text>`).join("")}
      <g class="strip">${strip}</g>
      <g class="lines${animate ? "" : " drawn"}"><path class="ln s-ink" pathLength="1" d="${d}"/></g>
      <g class="peak${animate ? "" : " on"}"><circle cx="${px}" cy="${py}" r="5.5"/><text x="${px}" y="${py - 14}" text-anchor="${anchor}">Peak ${Math.round(pk[1])}, ${pk[0].slice(0, 4)}</text></g>
      <line class="cross" y1="${T}" y2="${H - B}" x1="0" x2="0"/><g class="hot"><circle class="s-ink" r="5"/></g>
      <rect class="hit" x="${L}" y="0" width="${W - L - R}" height="${H}"/></svg>`);
    const svg = $("svg", box);
    const show = (e) => {
      const mx = e.clientX - svg.getBoundingClientRect().left;
      let best = 0;
      px0.forEach((x, i) => { if (Math.abs(x - mx) < Math.abs(px0[best] - mx)) best = i; });
      const p = P[best], x = px0[best], y = Y(p[1]);
      svg.classList.add("on");
      const c = $(".cross", svg); c.setAttribute("x1", x); c.setAttribute("x2", x);
      const h = $(".hot circle", svg); h.setAttribute("cx", x); h.setAttribute("cy", y);
      tip.innerHTML = `<p class="lbl">${esc(fmtDay(p[0], { day: "numeric", month: "short", year: "numeric" }))} · ${division(p[2], p[0])}</p>
        <span>${esc(p[3])}<b class="num">${Math.round(p[1])}</b></span>`;
      tip.hidden = false;
      const tw = tip.offsetWidth, at = x > W / 2 ? x - tw - 14 : x + 14;
      tip.style.left = `${Math.min(Math.max(at, 0), W - tw)}px`;
    };
    svg.addEventListener("pointermove", show);
    svg.addEventListener("pointerdown", show);
    svg.addEventListener("pointerleave", () => { svg.classList.remove("on"); tip.hidden = true; });
  };
  draw(true);
  let w = box.clientWidth;
  new ResizeObserver(() => { if (box.clientWidth && box.clientWidth !== w) { w = box.clientWidth; draw(false); } }).observe(box);
  const run = () => requestAnimationFrame(() => {
    $(".lines", box).classList.add("drawn");
    setTimeout(() => $(".peak", box)?.classList.add("on"), reduce ? 0 : 1700);
  });
  reveal([box], run);
  return (next) => { P = next; tip.hidden = true; draw(true); requestAnimationFrame(run); };
}

// ---- the rating card: since 1993/94 (the long run) or since 2015/16 (the rating the model uses) ----
const VIEWS = {
  long: ["Since 1993/94", "The long run", `Since 1993/94: the same Elo formula over every Premier League and second-tier match since 1993/94, set to the same level as the model's own rating, which starts in 2015/16. It is here for the history; the model never uses it.`],
  model: ["Since 2015/16", "The model's rating", "The rating the model uses: Elo over every Premier League and Championship match since 2015/16. Each summer every rating moves 40% of the way back to its league's average."],
};
const GAPS = " Gaps are seasons outside the top two divisions, which this data does not cover: the rating waits there, then moves 40% of the way to the division's average in the club's first match back.";
function ratingLines(D) {
  const lines = { model: D.pts };
  if (D.long?.old?.length && D.long.now.length === D.pts.length)
    lines.long = [...D.long.old, ...D.pts.map((p, i) => [p[0], D.long.now[i], p[2], p[3]])];
  return lines;
}
function ratingCard(lines) {
  const both = !!lines.long;
  return `<section class="card reveal rating"><p class="lbl">Rating</p><h2 class="h2"></h2>
      ${both ? `<div class="switch small" role="group" aria-label="How far back">${Object.entries(VIEWS).map(([v, [name]]) => `<button type="button" data-v="${v}">${name}</button>`).join("")}</div>` : ""}
      <div class="chart elo"><div class="tip" hidden></div></div>
      <div class="legend"><span><i class="sq E0"></i>Premier League</span><span><i class="sq E1"></i><span class="tier"></span></span><span>Strip under the line: the division at each match</span></div>
      <p class="note"></p></section>`;
}
function ratingView(lines, team) {
  const card = $(".card.rating"), gap = (P) => P.some((p, i) => i && t(p[0]) - t(P[i - 1][0]) > 180 * DAY);
  let view = lines.long ? "long" : "model";
  const words = () => {
    $(".h2", card).innerHTML = dot(`${VIEWS[view][1]}.`);
    $(".note", card).textContent = VIEWS[view][2] + (gap(lines[view]) ? GAPS : "");
    $(".tier", card).textContent = view === "long" ? "Championship, First Division until 2004" : "Championship";
    card.querySelectorAll(".switch button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.v === view));
  };
  words();
  const show = eloChart($(".chart.elo"), lines[view], team);
  $(".switch", card)?.addEventListener("click", (e) => {
    const b = e.target.closest("button");
    if (!b || b.dataset.v === view) return;
    view = b.dataset.v;
    words();
    show(lines[view]);
  });
}

// ---- results since 1993/94 ----
function recordCard(R, team) {
  if (!R?.played) return "";
  const n = (v) => v.toLocaleString("en-GB"), share = (v) => Math.round((v / R.played) * 100);
  const parts = [["Won", R.won, "w"], ["Drawn", R.drawn, "d"], ["Lost", R.lost, "l"]];
  const game = (label, g) => g ? `<div class="rr2"><span class="lbl">${label}</span><span><b class="num">${g.gf}–${g.ga}</b> ${g.venue === "H" ? "v" : "at"} ${esc(g.opp)}</span>
    <small>${esc(fmtDay(g.date, { day: "numeric", month: "short", year: "numeric" }))} · ${division(g.league, g.date)}</small></div>` : "";
  const years = (k, what) => (k ? `${k} season${k === 1 ? "" : "s"} in the ${what}` : "");
  return `<section class="card reveal alltime"><p class="lbl">Results since 1993/94</p><h2 class="h2">${n(R.played)} match${R.played === 1 ? "" : "es"}${dot(".")}</h2>
    <p class="lede">${esc([years(R.top_flight, "Premier League"), years(R.second_tier, "second tier")].filter(Boolean).join(", "))}.</p>
    <div class="wdl" role="img" aria-label="${parts.map(([l, v]) => `${l} ${n(v)}, ${share(v)}%`).join("; ")}">${parts.map(([, v, c]) => `<i class="${c}" style="flex:${v}"></i>`).join("")}</div>
    <div class="wdlk">${parts.map(([l, v, c]) => `<span><i class="${c}"></i>${l} <b class="num">${n(v)}</b> <small>${share(v)}%</small></span>`).join("")}</div>
    <div class="rr2s">${game("Biggest win", R.best)}${game("Heaviest defeat", R.worst)}</div></section>`;
}

function nextMatch(M, team) {
  const mine = M.matches.filter((m) => m.home === team || m.away === team)
    .sort((a, b) => a.date.localeCompare(b.date) || (a.kickoff || "").localeCompare(b.kickoff || ""));
  // the first match not over yet: one already played stays in the list until its result is in
  const now = Date.now(), over = (x) => (x.kickoff ? Date.parse(x.kickoff) + 115 * 60000 <= now : x.date < ukToday());
  const m = mine.find((x) => !over(x));
  if (!m) return "";
  const playing = m.kickoff && Date.parse(m.kickoff) <= now;
  const kick = m.kickoff ? new Date(m.kickoff) : null, k = m.p.indexOf(Math.max(...m.p));
  const [text, cls] = status(kick);
  const fav = (s) => ((k === 0 && s === 0) || (k === 2 && s === 1) ? " fav" : "");
  const day = fmtDay(m.date, { weekday: "short", day: "numeric", month: "short" });
  return `<div class="day reveal"><p class="lbl">${playing ? "Playing now" : "Next match"}</p><p class="lbl">${esc(day)}</p></div>
    <a class="row reveal" href="/match/?m=${m.date}-${slug(m.home)}-${slug(m.away)}" data-k="${k}" data-p="${m.p.join(",")}">
      <span class="t"><b>${kick ? time(kick) : "TBC"}</b><small class="${cls}">${esc(text)}</small></span>
      <span class="teams"><span class="tm${fav(0)}">${crest(M.crests, m.home)}<span>${esc(m.home)}</span></span> <span class="sr">v</span>
        <span class="tm${fav(1)}">${crest(M.crests, m.away)}<span>${esc(m.away)}</span></span></span>
      <span class="sr">${m.p.map((v, j) => `${["home", "draw", "away"][j]} ${Math.round(v * 100)}%`).join(", ")}</span>
      <span class="bar" aria-hidden="true">${m.p.map((_, j) => `<i class="${j === k ? "on" : ""}"></i>`).join("")}</span>
      <span class="pv" aria-hidden="true"><b class="num"><span>0</span><s>%</s></b><small>${["Home", "Draw", "Away"][k]}</small></span>
      <span class="go" aria-hidden="true">&gt;</span></a>`;
}

async function main() {
  const want = new URLSearchParams(location.search).get("team") || "";
  if (!want) return picker();
  let D, M;
  try { [D, M] = await Promise.all([load(`team/${want}`), load("matches").catch(() => null)]); }
  catch (e) {
    if (e.missing) return picker("Club not found", "It may not be in the top two divisions this season. Every club that is:");
    document.title = "Football odds · Team";
    return failed("This club could not be loaded.");
  }
  const team = D.team;
  document.title = `Football odds · ${team}`;
  const T = await load("teams").catch(() => ({ crests: {} }));
  $(".thead").innerHTML = `${crest(T.crests, team)}<div><p class="lbl">${esc(NAMES[D.league])} ${sampleTag(D.sample)}</p><h1>${esc(team)}</h1></div>`;
  // a chance that no run has counted yet has no line
  const series = Object.entries(D.chances?.series || {}).filter(([, v]) => v.some((x) => x != null));
  const late = series.find(([name, v]) => name === "Play-offs" && v[0] == null);
  const lines = ratingLines(D);
  $(".body").innerHTML = `
    <div class="stats">
      <div class="stat reveal" data-v="${D.elo}"><span class="lbl">Rating now</span><b class="num"><span>0</span></b><small>Elo, after the last match</small></div>
      <div class="stat reveal best-v" data-v="${D.peak.elo}"><span class="lbl">Peak</span><b class="num"><span>0</span></b><small>${esc(fmtDay(D.peak.date, { month: "long", year: "numeric" }))}, since 2015/16</small></div>
      <div class="stat reveal" data-v="${D.record?.top_flight ?? D.top_flight}"><span class="lbl">Premier League</span><b class="num"><span>0</span></b><small>season${(D.record?.top_flight ?? D.top_flight) === 1 ? "" : "s"} since ${D.record ? "1993/94" : "2015/16"}</small></div>
    </div>
    ${ratingCard(lines)}
    ${M ? nextMatch(M, team) : ""}
    ${recordCard(D.record, team)}
    <section class="card reveal"><p class="lbl">Last 10 matches</p><h2 class="h2">Form. <em>Rating change after each${dot(".")}</em></h2>
      <div class="form">${D.last10.map((r) => `<div class="fr reveal"><span class="num fd">${esc(fmtDay(r.date, { day: "2-digit", month: "short" }))}</span>
        <span class="fo"><span class="hd ${r.res}">${r.res}</span>${r.venue === "H" ? "v" : "at"} ${esc(r.opp)} <b class="num">${r.gf}–${r.ga}</b></span>
        <span class="num fdl${r.delta > 0 ? " up" : r.delta < 0 ? " dn" : ""}">${r.delta > 0 ? "+" : ""}${r.delta.toFixed(1)}</span></div>`).join("")}</div></section>
    ${series.length && D.chances.runs.length > 1 ? `<section class="card reveal"><p class="lbl">Season chances</p><h2 class="h2">How they moved. <em>One point per simulation run${dot(".")}</em></h2>
      <div class="key">${series.map(([n]) => `<span><i class="${SERIES[n]}"></i>${n}</span>`).join("")}</div>
      <div class="chart" id="chances"><div class="tip" hidden></div></div>
      ${D.league === "E1" ? `<p class="note">Play-offs means finishing 3rd to 8th, the places that qualify from 2026/27.${late ? ` Its line starts on ${esc(runDay(D.chances.runs[late[1].findIndex((x) => x != null)], { month: "long" }))}, with the first run that counts all six.` : ""}</p>` : ""}</section>` : ""}`;

  reveal(document.querySelectorAll(".stat"), (el) => countUp($("b span", el), +el.dataset.v, { ms: 1100 }));
  reveal(document.querySelectorAll(".body .reveal:not(.stat)"), (el) => {
    if (!el.classList.contains("row")) return;
    const p = el.dataset.p.split(",").map(Number), k = +el.dataset.k;
    el.querySelectorAll(".bar i").forEach((i, j) => { i.style.width = `${(p[j] * 100).toFixed(2)}%`; });
    countUp($(".pv b span", el), p[k] * 100, { ms: 900 });
  });
  reveal(document.querySelectorAll(".form .hd"), () => {});
  ratingView(lines, team);
  if ($("#chances")) {
    lineChart($("#chances"), {
      labels: D.chances.runs.map((r) => runDay(r)),
      tipLabel: (l) => `Run of ${l}`, height: 260, phoneHeight: 220, zero: true,
      fmt: (v) => `${Math.round(v * 100)}<s>%</s>`, yfmt: (v) => `${Math.round(v * 100)}<tspan class="u">%</tspan>`,
      series: series.map(([name, values]) => ({ name, cls: SERIES[name], values })),
    });
  }
}
main();
