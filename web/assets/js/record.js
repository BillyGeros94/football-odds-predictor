// Record (v2 views/live_record.py): every prediction published before kick-off, scored against the results and the
// bookmakers on the same matches. Match days as dots, cards that turn over, the running prediction score (log loss), the biggest
// disagreements; then the season's earlier matches, predicted walk-forward, kept apart from the live record.
import { boot, load, esc, crest, dot, reveal, countUp, reduce } from "./core.js";

boot();
const $ = (s, el = document) => el.querySelector(s);
const SIDE = ["home", "draw", "away"];
const argmax = (p) => p.indexOf(Math.max(...p));
const pct = (x) => `${Math.round(x * 100)}`;
const loss = (gs, key) => gs.reduce((s, g) => s - Math.log(g[key][g.r]), 0) / gs.length;
const utc = (d) => new Date(d + "T12:00:00Z");
const fmt = (d, o) => utc(d).toLocaleDateString("en-GB", { ...o, timeZone: "UTC" });
const dayRange = (gs) => {   // the years only when they differ: 21 November 2026 to 1 January 2027
  const a = gs[0].d, b = gs.at(-1).d, o = { day: "numeric", month: "long", ...(a.slice(0, 4) === b.slice(0, 4) ? {} : { year: "numeric" }) };
  return `${fmt(a, o)} to ${fmt(b, o)}`;
};
let D;

// every match gets its pick, whether it was right, and the upset mark (bookmakers gave the result under 25%)
function prep(gs) {
  for (const g of gs) {
    g.k = argmax(g.m);
    g.ok = g.k === g.r;
    g.fav = argmax(g.pre) === g.r;
    g.up = g.pre[g.r] < 0.25 ? Math.round(g.pre[g.r] * 100) : null;
  }
  return gs;
}

// ---------- stats: figures count up as they arrive ----------
const stat = (label, value, small, kind = "pct", cls = "") =>
  `<div class="stat reveal${cls ? " " + cls : ""}" data-v="${value}" data-kind="${kind}"><span class="lbl">${esc(label)}</span>
    <b class="num"><span>${kind === "pct" ? 0 : kind === "ll" ? "0.0000" : 0}</span>${kind === "pct" ? "<s>%</s>" : ""}</b>
    <small>${esc(small)}</small>${kind === "pct" ? `<i class="meter"><i></i></i>` : ""}</div>`;

function countStat(el) {
  const v = +el.dataset.v, kind = el.dataset.kind, n = $("b span", el);
  if (kind === "ll") countUp(n, v, { ms: 1100, fmt: (x) => x.toFixed(4) });
  else countUp(n, kind === "pct" ? v * 100 : v, { ms: 1000 });
  const m = $(".meter i", el);
  if (m) requestAnimationFrame(() => (m.style.width = `${v * 100}%`));
}

function lossStats(gs, labels) {
  const ll = [loss(gs, "m"), loss(gs, "pre"), loss(gs, "cl")], best = ll.indexOf(Math.min(...ll));
  return `<div class="stats">${ll.map((v, j) => stat(labels[j][0], v, labels[j][1], "ll", j === best ? "best" : "")).join("")}</div>`;
}

// ---------- the dot map and the cards ----------
const pickName = (g) => (g.k === 0 ? `${g.h} win` : g.k === 2 ? `${g.a} win` : "Draw");
const team = (t, sc) => `<span class="fl">${crest(D.crests, t)}<span class="nm">${esc(t)}</span>${sc === undefined ? "" : `<b class="num sc">${sc}</b>`}</span>`;

// what a screen reader says for a card: the pick, and once it is turned over the result
const said = (g, on) => `${g.h} v ${g.a}. Pick ${pickName(g)}, ${pct(g.m[g.k])}%.` +
  (on ? ` Final score ${g.hg}–${g.ag}. ${g.ok ? "Called it" : "Missed it"}.` : " Turn over to see the result.");

function flip(g, on) {
  return `<button type="button" class="flip reveal${on ? " on" : ""}" aria-label="${esc(said(g, on))}"><span class="fi">
    <span class="fc">${team(g.h)}${team(g.a)}<span class="fm"><span>Pick · ${esc(pickName(g))} <b class="num">${pct(g.m[g.k])}<s>%</s></b></span><span class="q">?</span></span></span>
    <span class="fc bk${g.ok ? " ok" : ""}">${team(g.h, g.hg)}${team(g.a, g.ag)}<span class="fm"><span class="v">${g.ok ? "Called it" : "Missed it"} · picked ${SIDE[g.k]}</span>
    ${g.up === null ? "" : `<span class="tag up">Upset · bookmakers gave it ${g.up}%</span>`}</span></span></span></button>`;
}

function record(root, gs) {
  const games = new Map();
  for (const g of gs) games.set(g.d, [...(games.get(g.d) || []), g]);
  const dates = [...games.keys()].sort();
  const shown = new Set();
  let sel = dates.at(-1);
  root.innerHTML = `<div class="map" role="group" aria-label="Match days"></div>
    <div class="legend"><span><i class="r"></i>Pick right</span><span><i></i>Pick wrong</span><span>One dot per match · pick a day</span></div>
    <div class="deck"></div>`;
  const map = $(".map", root), deck = $(".deck", root);
  let mon = "";
  map.innerHTML = dates.map((d, j) => {
    const g = games.get(d), m = d.slice(5, 7), lab = m !== mon ? fmt(d, { month: "short" }) : "";
    mon = m;
    const r = g.filter((x) => x.ok).length;
    return `<button type="button" class="md" data-md="${d}" style="--j:${j}" aria-label="${esc(fmt(d, { weekday: "long", day: "numeric", month: "long" }))}: ${r} of ${g.length} right">
      <em>${esc(lab)}</em><span class="dots" style="--rows:${Math.min(g.length, 6)}">${g.map((x, i) => `<i class="${x.ok ? "r" : ""}" style="--i:${i}"></i>`).join("")}</span><small class="num">${+d.slice(8)}</small></button>`;
  }).join("");
  const mark = () => map.querySelectorAll(".md").forEach((b) => {
    b.classList.toggle("sel", b.dataset.md === sel);
    b.setAttribute("aria-pressed", b.dataset.md === sel);
  });
  const draw = () => {
    const g = games.get(sel), on = shown.has(sel), r = g.filter((x) => x.ok).length, n = g.length;
    deck.innerHTML = `<div class="deck-top"><div><p class="lbl">${esc(fmt(sel, { weekday: "long", day: "numeric", month: "long" }))}</p>
      <h3 class="h3">${on ? `<span class="num">${r}</span> of <span class="num">${n}</span> called${dot(".")}` : `${n} match${n === 1 ? "" : "es"}. <em>Called or missed?</em>`}</h3></div>
      ${on ? "" : `<button class="btn" type="button">Reveal the results <span aria-hidden="true">&gt;</span></button>`}</div>
      <div class="cards">${g.map((x) => flip(x, on)).join("")}</div>`;
    reveal(deck.querySelectorAll(".flip"));
  };
  const pickDay = (d) => {
    sel = d; mark();
    if (reduce || !document.startViewTransition) return draw();
    deck.style.viewTransitionName = "deck";
    document.startViewTransition(draw).finished.finally(() => (deck.style.viewTransitionName = ""));
  };
  map.addEventListener("click", (e) => { const b = e.target.closest(".md"); if (b && b.dataset.md !== sel) pickDay(b.dataset.md); });
  // arrow keys walk the days
  map.addEventListener("keydown", (e) => {
    const i = dates.indexOf(sel), j = e.key === "ArrowRight" ? i + 1 : e.key === "ArrowLeft" ? i - 1 : -1;
    if (j < 0 || j >= dates.length || e.altKey || e.ctrlKey || e.metaKey) return;
    e.preventDefault(); pickDay(dates[j]); map.querySelector(`[data-md="${dates[j]}"]`).focus();
  });
  const turn = (c, on, day = sel) => {
    c.classList.toggle("on", on);
    c.setAttribute("aria-label", said(games.get(day)[[...deck.querySelectorAll(".flip")].indexOf(c)], on));
  };
  deck.addEventListener("click", (e) => {
    if (e.target.closest(".btn")) {
      const cards = [...deck.querySelectorAll(".flip:not(.on)")], at = sel;
      cards.forEach((c, i) => setTimeout(() => c.isConnected && turn(c, true, at), reduce ? 0 : i * 120));
      shown.add(at);
      // once they have all turned, the heading gives the day's count and the button goes
      setTimeout(() => {
        if (sel !== at) return;
        const g = games.get(at), r = g.filter((x) => x.ok).length;
        $(".h3", deck).innerHTML = `<span class="num">${r}</span> of <span class="num">${g.length}</span> called${dot(".")}`;
        $(".btn", deck)?.remove();
      }, reduce ? 0 : cards.length * 120 + 850);
      return;
    }
    const f = e.target.closest(".flip");
    if (f) turn(f, !f.classList.contains("on"));
  });
  mark(); draw();
  reveal([map], () => map.classList.add("lit"));
  const s = $(".sel", map);
  if (s) map.scrollLeft += s.getBoundingClientRect().right - map.getBoundingClientRect().right + 2;
}

// ---------- the running log loss: three lines, one point per match day ----------
const SERIES = [["Model", "m", "s-model"], ["Pre-match", "pre", "s-pre"], ["Closing", "cl", "s-close"]];

function runningData(gs) {
  const out = [], sum = [0, 0, 0];
  gs.forEach((g, i) => {
    SERIES.forEach(([, key], j) => (sum[j] -= Math.log(g[key][g.r])));
    const p = { d: g.d, v: sum.map((s) => s / (i + 1)) };
    if (out.at(-1)?.d === g.d) out[out.length - 1] = p; else out.push(p);
  });
  return out;
}

function niceTicks(lo, hi, n = 4) {
  const step0 = (hi - lo) / n, mag = 10 ** Math.floor(Math.log10(step0));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= step0);
  const t = [];
  for (let v = Math.ceil(lo / step) * step; v <= hi + 1e-9; v += step) t.push(+v.toFixed(6));
  return { t, step };
}

function chart(box, pts) {
  const draw = (animate) => {
    const W = box.clientWidth, H = W < 560 ? 240 : 300, phone = W < 560;
    const L = phone ? 44 : 56, R = 12, T = 14, B = 30;
    const all = pts.flatMap((p) => p.v);
    let lo = Math.min(...all), hi = Math.max(...all);
    const pad = (hi - lo) * 0.12 || 0.01; lo -= pad; hi += pad;
    const { t } = niceTicks(lo, hi, phone ? 3 : 4);
    const x = (i) => L + (pts.length < 2 ? (W - L - R) / 2 : (i * (W - L - R)) / (pts.length - 1));
    const y = (v) => T + ((hi - v) * (H - T - B)) / (hi - lo);
    const room = 78 / ((W - L - R) / Math.max(1, pts.length - 1));   // match days a date needs, so two never touch
    const every = Math.max(1, Math.ceil(pts.length / (phone ? 3 : 7)), Math.ceil(room));
    const xt = pts.map((p, i) => i).filter((i) => i % every === 0 || i === pts.length - 1)
      .filter((i, j, a) => j === a.length - 1 || a[a.length - 1] - i >= room);
    const lines = SERIES.map(([name, , cls], j) =>
      `<path class="ln ${cls}" pathLength="1" d="${pts.map((p, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(p.v[j]).toFixed(1)}`).join("")}"/>`).join("");
    const marks = SERIES.map(([, , cls], j) => pts.map((p, i) => `<circle class="pt ${cls}" cx="${x(i).toFixed(1)}" cy="${y(p.v[j]).toFixed(1)}" r="3"/>`).join("")).join("");
    box.querySelector("svg")?.remove();
    box.insertAdjacentHTML("afterbegin", `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" aria-hidden="true">
      ${t.map((v) => `<line class="grid" x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}"/><text class="yt" x="${L - 10}" y="${y(v) + 4}" text-anchor="end">${v.toFixed(phone ? 2 : 3)}</text>`).join("")}
      ${xt.map((i) => `<text class="xt" x="${x(i)}" y="${H - 8}" text-anchor="${i === 0 ? "start" : i === pts.length - 1 ? "end" : "middle"}">${fmt(pts[i].d, { day: "numeric", month: "short" })}</text>`).join("")}
      <line class="cross" y1="${T}" y2="${H - B}" x1="0" x2="0"/>
      <g class="lines${animate ? "" : " drawn done"}">${lines}</g><g class="pts">${marks}</g>
      <g class="hot">${SERIES.map(([, , cls]) => `<circle class="${cls}" r="5"/>`).join("")}</g>
      <rect class="hit" x="${L}" y="0" width="${W - L - R}" height="${H}"/></svg>`);
    const svg = box.querySelector("svg"), tip = box.querySelector(".tip");
    const show = (e) => {
      const r = svg.getBoundingClientRect(), px = e.clientX - r.left;
      const i = Math.max(0, Math.min(pts.length - 1, Math.round(((px - L) / (W - L - R)) * (pts.length - 1))));
      const p = pts[i];
      svg.classList.add("on");
      $(".cross", svg).setAttribute("x1", x(i)); $(".cross", svg).setAttribute("x2", x(i));
      svg.querySelectorAll(".hot circle").forEach((c, j) => { c.setAttribute("cx", x(i)); c.setAttribute("cy", y(p.v[j])); });
      tip.innerHTML = `<p class="lbl">${esc(fmt(p.d, { weekday: "short", day: "numeric", month: "short" }))}</p>` +
        SERIES.map(([name, , cls], j) => `<span><i class="${cls}"></i>${name}<b class="num">${p.v[j].toFixed(4)}</b></span>`).join("");
      tip.hidden = false;
      const tw = tip.offsetWidth;
      // beside the crosshair, on the side with more room, so it never sits on the point being read
      const at = x(i) > W / 2 ? x(i) - tw - 14 : x(i) + 14;
      tip.style.left = `${Math.min(Math.max(at, 0), W - tw)}px`;
    };
    const hide = () => { svg.classList.remove("on"); tip.hidden = true; };
    svg.addEventListener("pointermove", show);
    svg.addEventListener("pointerdown", show);
    svg.addEventListener("pointerleave", hide);
  };
  draw(true);
  let w = box.clientWidth;
  new ResizeObserver(() => { if (box.clientWidth && box.clientWidth !== w) { w = box.clientWidth; draw(false); } }).observe(box);
  reveal([box], () => requestAnimationFrame(() => {
    box.querySelector(".lines").classList.add("drawn");
    setTimeout(() => box.querySelector(".lines").classList.add("done"), reduce ? 0 : 2200);
  }));
}

function chartCard(gs) {
  const pts = runningData(gs);
  const table = `<table class="sr"><caption>Prediction score after each match day</caption><tr><th>Day</th>${SERIES.map((s) => `<th>${s[0]}</th>`).join("")}</tr>` +
    pts.map((p) => `<tr><td>${p.d}</td>${p.v.map((v) => `<td>${v.toFixed(4)}</td>`).join("")}</tr>`).join("") + "</table>";
  return `<section class="card reveal" id="running"><p class="lbl">Prediction score over time</p><h2 class="h2">How it settles${dot(".")}</h2>
    <div class="key">${SERIES.map(([name, , cls]) => `<span><i class="${cls}"></i>${name}</span>`).join("")}</div>
    <div class="chart"><div class="tip" hidden></div></div>${table}
    <p class="note">The average prediction score so far, after each match day; lower is better. Pre-match and closing are the
    bookmakers' odds before the match and at kick-off. It settles over a few hundred matches, so early values move more.</p></section>`;
}

// ---------- disagreements ----------
function disagreements(gs) {
  const rows = gs.map((g) => ({ g, gap: Math.max(...g.m.map((p, j) => Math.abs(p - g.pre[j]))) * 100, closer: g.m[g.r] > g.pre[g.r] }));
  const share = rows.filter((r) => r.closer).length / rows.length;
  const top = [...rows].sort((a, b) => b.gap - a.gap).slice(0, 10);
  const trio = (p) => p.map((v) => Math.round(v * 100)).join(" / ");
  return `<section class="card reveal"><p class="lbl">Disagreements</p><h2 class="h2">Where the model and the market split${dot(".")}</h2>
    <div class="split" data-v="${share}"><span class="lbl">Model closer</span><span class="track"><i></i></span><b class="num"><span>0</span><s>%</s></b></div>
    <div class="dis">${top.map(({ g, gap, closer }) => `<div class="dr reveal">
      <span class="dd num">${esc(fmt(g.d, { day: "2-digit", month: "short" }))}</span>
      <span class="dm"><span class="ml"><span class="u">${crest(D.crests, g.h)}<span>${esc(g.h)}</span></span><b class="num">${g.hg}–${g.ag}</b><span class="u"><span>${esc(g.a)}</span>${crest(D.crests, g.a)}</span></span>
        <small>Model ${trio(g.m)} · bookmakers ${trio(g.pre)} · <b class="num">${Math.round(gap)}</b> pt${Math.round(gap) === 1 ? "" : "s"} apart</small></span>
      <span class="ch${closer ? " m" : ""}">${closer ? "Model" : "Market"}</span></div>`).join("")}</div>
    <p class="note">Chances are home / draw / away; the right column names the side that gave the actual result more. Across all
    ${gs.length} scored matches the model gave it more than the bookmakers did in ${Math.round(share * 100)}% of them.</p></section>`;
}

// ---------- predictions that are not in the numbers above, and why ----------
function leftOut(D) {
  const out = [], s = (n, one, many) => `${n} ${n === 1 ? one : many}`;
  if (D.postponed) out.push(`${s(D.postponed, "predicted match was", "predicted matches were")} postponed and will be scored after the new date.`);
  if (D.no_odds) out.push(`${s(D.no_odds, "predicted match is", "predicted matches are")} left out because football-data has no bookmakers' odds to compare with.`);
  return out.length ? `<p class="note">${out.join(" ")}</p>` : "";
}

// ---------- the page ----------
async function main() {
  try { D = await load("record"); }
  catch { $(".body").innerHTML = `<p class="none">The record could not be loaded. Try again in a minute.</p>`; return; }
  const live = prep(D.live);
  if (!live.length) {
    $(".head > .lbl").innerHTML = "<span>Live record</span>";
    $(".title").innerHTML = `<span class="ln"><span>No results yet${dot(".")}</span></span>`;
    $(".verdict").textContent = "Tracking started in November 2026. Results appear once the first predicted matches are played.";
    return;
  }
  const n = live.length, right = live.filter((g) => g.ok).length, fav = live.filter((g) => g.fav).length;
  const brave = live.filter((g) => g.ok && !g.fav).length;
  const mll = loss(live, "m"), pll = loss(live, "pre");
  const tail = mll < pll ? "Ahead of the bookmakers so far." : mll - pll < 0.01 ? "The market still leads, narrowly." : "The market still leads.";
  $(".head > .lbl").innerHTML = `<span>Live record · ${n} matches, ${dayRange(live)}</span>${D.sample ? `<span title="${esc(D.sample_note || "")}">Sample results</span>` : ""}`;
  $(".title").innerHTML = `<span class="ln"><span><span class="num big" data-to="${right}">0</span> of ${n}</span></span> <span class="ln"><span>picks right${dot(".")}</span></span>`;
  $(".verdict").innerHTML = `<em>${esc(tail)}</em>`;
  countUp($(".title .big"), right, { ms: 1300 });

  const body = $(".body");
  body.innerHTML = `
    <div class="stats">${stat("Model right", right / n, `${right} of ${n} matches`)}${stat("Favourite right", fav / n, "bookmakers' favourite, same matches")}${D.unscored ? stat("To score", D.unscored, "played, result not in yet", "int")
      : stat("Bold calls", brave, "right when the bookmakers' favourite was not", "int")}</div>
    ${lossStats(live, [["Prediction score", "the model · lower is better"], ["Pre-match", "bookmakers' odds, the fairer test"], ["Closing", "bookmakers' odds at kick-off, with team news"]])}
    <p class="note">The prediction score (log loss) rewards giving the actual result a high chance and punishes confident misses. Lower is better.</p>
    <section class="card reveal"><p class="lbl">Match by match</p><h2 class="h2">Every pick, day by day${dot(".")}</h2><div class="rec" data-set="live"></div></section>
    ${chartCard(live)}
    ${disagreements(live)}
    ${leftOut(D)}
    ${D.superseded ? `<p class="note">${D.superseded} earlier prediction${D.superseded === 1 ? " was" : "s were"} replaced by one made for a rescheduled date; only the latest prediction for each match is scored.</p>` : ""}`;

  const back = prep(D.backtest || []);
  if (back.length) {
    const br = back.filter((g) => g.ok).length;
    body.insertAdjacentHTML("beforeend", `<section class="apart">
      <div class="head sub"><p class="lbl"><span>Backtest · ${back.length} matches, ${dayRange(back)}</span><span>Not live</span></p>
      <h2 class="h2 big">Before the live record: <span class="num">${br}</span> of <span class="num">${back.length}</span>. <em>Not live.</em></h2>
      <p class="lede">This season's earlier matches, each predicted walk-forward with only the matches before it, exactly as the live model would have. Nothing here was published before kick-off, so it is kept apart from the record above.</p></div>
      ${lossStats(back, [["Prediction score", "the model"], ["Pre-match", "bookmakers' odds"], ["Closing", "bookmakers' odds at kick-off"]])}
      <section class="card reveal"><p class="lbl">Match by match</p><h2 class="h2">The backtest, day by day${dot(".")}</h2><div class="rec" data-set="back"></div></section></section>`);
  }
  record($('.rec[data-set="live"]'), live);
  if (back.length) record($('.rec[data-set="back"]'), back);
  chart($("#running .chart"), runningData(live));
  reveal(body.querySelectorAll(".stat"), countStat);
  reveal(body.querySelectorAll(".card, .dr, .apart .head"));
  reveal(body.querySelectorAll(".split"), (el) => {
    const v = +el.dataset.v;
    requestAnimationFrame(() => ($(".track i", el).style.width = `${v * 100}%`));
    countUp($("b span", el), v * 100, { ms: 1000 });
  });
}
main();
