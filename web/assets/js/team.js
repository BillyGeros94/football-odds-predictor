// One team (v2 views/teams.py), opened from the Table or a match: its rating now and at its peak, its Elo since
// 2015/16 with the division it played in, its next match, its last ten and how its season chances have moved.
// With no team in the address, every club to pick from.
import { boot, load, esc, slug, crest, dot, reveal, countUp, status, time, reduce } from "./core.js";
import { lineChart } from "./charts.js";

boot();
const $ = (s, el = document) => el.querySelector(s);
const DAY = 864e5, t = (d) => Date.parse(d + "T12:00:00Z");
const NAMES = { E0: "Premier League", E1: "Championship" };
const SERIES = { Title: "s-model", "Top 4": "s-pre", "Top 2": "s-pre", "Play-offs": "s-four", Down: "s-close" };
const sampleTag = (on) => (on ? '<span class="tag">Sample</span>' : "");
const fmtDay = (d, o) => new Date(t(d)).toLocaleDateString("en-GB", { ...o, timeZone: "UTC" });

// ---- every club, by league: the page with no team chosen ----
async function picker() {
  const T = await load("teams");
  document.title = "Football odds · Teams";
  $(".thead").outerHTML = `<section class="head"><p class="lbl"><span>Teams</span></p>
    <h1 class="title"><span class="ln"><span>Pick a team${dot(".")}</span></span></h1>
    <p class="lede">Its rating since 2015/16, its next match and its last ten.</p></section>`;
  $(".body").innerHTML = Object.entries(T.leagues).map(([lg, L]) => `<section class="pick reveal"><p class="lbl"><img src="${esc(L.logo)}/tiny" alt="" width="18" height="18">${esc(L.name)}</p>
    <div class="clubs">${T.teams.filter((x) => x.league === lg).map((x) => `<a class="club-t reveal" href="/team/?team=${x.slug}">${crest(T.crests, x.team)}<span>${esc(x.team)}</span><i aria-hidden="true">&gt;</i></a>`).join("")}</div></section>`).join("");
  reveal(document.querySelectorAll(".body .reveal"));
}

// ---- the rating after every match, drawn to the box's width; a strip under the line shows the division ----
function eloChart(box, P, team) {
  const tip = $(".tip", box);
  const draw = (animate) => {
    const W = box.clientWidth, phone = W < 560, H = phone ? 260 : 320, L = phone ? 42 : 50, R = 12, T = 30, B = 48;
    const x0 = t(P[0][0]), x1 = t(P.at(-1)[0]);
    const vals = P.map((p) => p[1]);
    const lo = Math.floor((Math.min(...vals) - 15) / 50) * 50, hi = Math.ceil((Math.max(...vals) + 15) / 50) * 50;
    const X = (d) => L + ((t(d) - x0) / Math.max(1, x1 - x0)) * (W - L - R), Y = (v) => T + ((hi - v) / (hi - lo)) * (H - T - B);
    let d = "";
    P.forEach((p, i) => { d += (i && t(p[0]) - t(P[i - 1][0]) <= 180 * DAY ? "L" : "M") + X(p[0]).toFixed(1) + " " + Y(p[1]).toFixed(1); });
    const step = (hi - lo) / 50 > 6 ? 100 : 50, ys = [];
    for (let v = lo; v <= hi; v += step) ys.push(v);
    const y0 = +P[0][0].slice(0, 4), y1 = +P.at(-1)[0].slice(0, 4), every = W > 720 ? 1 : W > 420 ? 2 : 3, xs = [];
    for (let y = y0 + 1; y <= y1; y += every) xs.push(y);
    const strip = P.map((p, i) => {
      const nx = P[i + 1] && t(P[i + 1][0]) - t(p[0]) <= 180 * DAY ? X(P[i + 1][0]) : X(p[0]) + 2;
      return `<rect class="dv ${p[2]}" x="${X(p[0]).toFixed(1)}" y="${H - B + 12}" width="${Math.max(1, nx - X(p[0])).toFixed(1)}" height="6"/>`;
    }).join("");
    const pk = P.reduce((a, b) => (b[1] > a[1] ? b : a)), px = X(pk[0]), py = Y(pk[1]);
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
      P.forEach((p, i) => { if (Math.abs(X(p[0]) - mx) < Math.abs(X(P[best][0]) - mx)) best = i; });
      const p = P[best], x = X(p[0]), y = Y(p[1]);
      svg.classList.add("on");
      const c = $(".cross", svg); c.setAttribute("x1", x); c.setAttribute("x2", x);
      const h = $(".hot circle", svg); h.setAttribute("cx", x); h.setAttribute("cy", y);
      tip.innerHTML = `<p class="lbl">${esc(fmtDay(p[0], { day: "numeric", month: "short", year: "numeric" }))} · ${NAMES[p[2]]}</p>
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
  reveal([box], () => requestAnimationFrame(() => {
    $(".lines", box).classList.add("drawn");
    setTimeout(() => $(".peak", box)?.classList.add("on"), reduce ? 0 : 1700);
  }));
}

function nextMatch(M, team) {
  const mine = M.matches.filter((m) => m.home === team || m.away === team)
    .sort((a, b) => a.date.localeCompare(b.date) || (a.kickoff || "").localeCompare(b.kickoff || ""));
  const m = mine[0];
  if (!m) return "";
  const kick = m.kickoff ? new Date(m.kickoff) : null, k = m.p.indexOf(Math.max(...m.p));
  const [text, cls] = status(kick);
  const fav = (s) => ((k === 0 && s === 0) || (k === 2 && s === 1) ? " fav" : "");
  const day = fmtDay(m.date, { weekday: "short", day: "numeric", month: "short" });
  return `<div class="day reveal"><p class="lbl">Next match</p><p class="lbl">${esc(day)}</p></div>
    <a class="row reveal" href="/match/?m=${m.date}-${slug(m.home)}-${slug(m.away)}" data-k="${k}" data-p="${m.p.join(",")}">
      <span class="t"><b>${kick ? time(kick) : "TBC"}</b><small class="${cls}">${esc(text)}</small></span>
      <span class="teams"><span class="tm${fav(0)}">${crest(M.crests, m.home)}<span>${esc(m.home)}</span></span>
        <span class="tm${fav(1)}">${crest(M.crests, m.away)}<span>${esc(m.away)}</span></span></span>
      <span class="bar" aria-hidden="true">${m.p.map((_, j) => `<i class="${j === k ? "on" : ""}"></i>`).join("")}</span>
      <span class="pv"><b class="num"><span>0</span><s>%</s></b><small>${["Home", "Draw", "Away"][k]}</small></span>
      <span class="go" aria-hidden="true">&gt;</span></a>`;
}

async function main() {
  const want = new URLSearchParams(location.search).get("team") || "";
  if (!want) return picker();
  let D, M;
  try { [D, M] = await Promise.all([load(`team/${want}`), load("matches").catch(() => null)]); }
  catch { return picker(); }
  const team = D.team;
  document.title = `Football odds · ${team}`;
  const T = await load("teams").catch(() => ({ crests: {} }));
  $(".thead").innerHTML = `${crest(T.crests, team)}<div><p class="lbl">${esc(NAMES[D.league])} ${sampleTag(D.sample)}</p><h1>${esc(team)}</h1></div>`;
  const gaps = D.pts.some((p, i) => i && t(p[0]) - t(D.pts[i - 1][0]) > 180 * DAY);
  const series = Object.entries(D.chances?.series || {});
  $(".body").innerHTML = `
    <div class="stats">
      <div class="stat reveal" data-v="${D.elo}"><span class="lbl">Rating now</span><b class="num"><span>0</span></b><small>Elo, after the last match</small></div>
      <div class="stat reveal best-v" data-v="${D.peak.elo}"><span class="lbl">Peak</span><b class="num"><span>0</span></b><small>${esc(fmtDay(D.peak.date, { month: "long", year: "numeric" }))}</small></div>
      <div class="stat reveal" data-v="${D.top_flight}"><span class="lbl">Premier League</span><b class="num"><span>0</span></b><small>seasons since 2015/16</small></div>
    </div>
    <section class="card reveal"><p class="lbl">Rating</p><h2 class="h2">Since 2015/16${dot(".")}</h2>
      <div class="chart elo"><div class="tip" hidden></div></div>
      <div class="legend"><span><i class="sq E0"></i>Premier League</span><span><i class="sq E1"></i>Championship</span><span>Strip under the line: the division at each match</span></div>
      <p class="note">Ratings use the app's own Elo formula, run over every Premier League and Championship match since 2015/16; each summer every rating moves 40% of the way back to its league's average.${gaps ? " Gaps are seasons outside the top two divisions, which this data does not cover." : ""}</p></section>
    ${M ? nextMatch(M, team) : ""}
    <section class="card reveal"><p class="lbl">Last 10 matches</p><h2 class="h2">Form. <em>Rating change after each${dot(".")}</em></h2>
      <div class="form">${D.last10.map((r) => `<div class="fr reveal"><span class="num fd">${esc(fmtDay(r.date, { day: "2-digit", month: "short" }))}</span>
        <span class="fo"><span class="hd ${r.res}">${r.res}</span>${r.venue === "H" ? "v" : "at"} ${esc(r.opp)} <b class="num">${r.gf}–${r.ga}</b></span>
        <span class="num fdl${r.delta > 0 ? " up" : r.delta < 0 ? " dn" : ""}">${r.delta > 0 ? "+" : ""}${r.delta.toFixed(1)}</span></div>`).join("")}</div></section>
    ${series.length && D.chances.runs.length > 1 ? `<section class="card reveal"><p class="lbl">Season chances</p><h2 class="h2">How they moved. <em>One point per simulation run${dot(".")}</em></h2>
      <div class="key">${series.map(([n]) => `<span><i class="${SERIES[n]}"></i>${n}</span>`).join("")}</div>
      <div class="chart" id="chances"><div class="tip" hidden></div></div></section>` : ""}`;

  reveal(document.querySelectorAll(".stat"), (el) => countUp($("b span", el), +el.dataset.v, { ms: 1100 }));
  reveal(document.querySelectorAll(".body .reveal:not(.stat)"), (el) => {
    if (!el.classList.contains("row")) return;
    const p = el.dataset.p.split(",").map(Number), k = +el.dataset.k;
    el.querySelectorAll(".bar i").forEach((i, j) => { i.style.width = `${(p[j] * 100).toFixed(2)}%`; });
    countUp($(".pv b span", el), p[k] * 100, { ms: 900 });
  });
  reveal(document.querySelectorAll(".form .hd"), () => {});
  eloChart($(".chart.elo"), D.pts, team);
  if ($("#chances")) {
    lineChart($("#chances"), {
      labels: D.chances.runs.map((r) => new Date(r).toLocaleDateString("en-GB", { day: "numeric", month: "short", timeZone: "UTC" })),
      tipLabel: (l) => `Run of ${l}`, height: 260, phoneHeight: 220, zero: true,
      fmt: (v) => `${Math.round(v * 100)}<s>%</s>`, yfmt: (v) => `${Math.round(v * 100)}<tspan class="u">%</tspan>`,
      series: series.map(([name, values]) => ({ name, cls: SERIES[name], values })),
    });
  }
}
main();
