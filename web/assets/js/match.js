// One match (v2 views/match.py), opened from Matches: the model's chances on a pitch, its pick against the
// bookmakers, a thousand matches played from those chances, why the model leans the way it does, the history and
// both teams' ratings. ‹ › walk the matches in the order Matches lists them.
import { boot, session, load, esc, slug, crest, dot, reveal, countUp, status, time, reduce } from "./core.js";

boot();
const $ = (s, el = document) => el.querySelector(s);
const PITCH = `<svg class="lines" viewBox="0 0 1000 520" preserveAspectRatio="none" aria-hidden="true"><rect x="6" y="6" width="988" height="508" rx="6"/>
  <line x1="500" y1="6" x2="500" y2="514"/><circle cx="500" cy="260" r="74"/><circle class="spot" cx="500" cy="260" r="4"/>
  <rect x="6" y="130" width="150" height="260"/><rect x="6" y="196" width="50" height="128"/><circle class="spot" cx="110" cy="260" r="4"/>
  <rect x="844" y="130" width="150" height="260"/><rect x="944" y="196" width="50" height="128"/><circle class="spot" cx="890" cy="260" r="4"/></svg>`;
const SHORT = [["Home advantage", "Home advantage"], ["Rating gap", "Rating gap"], ["Home side's shots on target conceded", "Home: shots faced"],
  ["Home side's shots on target", "Home: shots"], ["Away side's shots on target conceded", "Away: shots faced"], ["Away side's shots on target", "Away: shots"]];
const idOf = (m) => `${m.date}-${slug(m.home)}-${slug(m.away)}`;
const sampleTag = (on) => (on ? '<span class="tag">Sample</span>' : "");
const pctB = (v) => `${v}<s>%</s>`;

function neighbours(all, m) {
  const league = session.get("league") || "all";
  const shown = league === "all" || m.league !== league ? all : all.filter((x) => x.league === league);
  const now = Date.now(), started = (x) => (x.kickoff && new Date(x.kickoff) <= now ? 1 : 0);
  const ids = [...shown].sort((a, b) => started(a) - started(b) || (a.kickoff || "z").localeCompare(b.kickoff || "z") || a.home.localeCompare(b.home)).map(idOf);
  return [ids, ids.indexOf(idOf(m))];
}

function bookmakers(odds) {
  if (!odds || odds.some((o) => !o || o <= 1)) return null;
  const inv = odds.map((o) => 1 / o), s = inv.reduce((a, b) => a + b, 0);
  return inv.map((x) => x / s);
}

function spark(values, w = 220, h = 56) {
  const lo = Math.min(...values), hi = Math.max(...values), n = values.length;
  const x = (i) => (i * w) / (n - 1), y = (v) => 4 + ((hi - v) * (h - 8)) / (hi - lo || 1);
  const d = values.map((v, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`).join("");
  return `<svg class="spark" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none" aria-hidden="true"><path pathLength="1" d="${d}"/>
    </svg>`;
}

// ---- the pitch: zones grow from thirds to the chances; the ball runs to the pick's goal (or hops, for a draw) ----
function pitch(root, w, k) {
  requestAnimationFrame(() => requestAnimationFrame(() => {
    root.querySelectorAll(".zones > div, .plab > div").forEach((el, i) => (el.style.width = `${w[i % 3]}%`));
    root.querySelectorAll(".plab b span").forEach((b, j) => countUp(b, w[j], { ms: 1100 }));
  }));
  // a name that cannot fit its part of the bar, even on two lines, or only too small to read, is hidden rather than cut
  // (the sides are named above)
  const fit = new ResizeObserver((es) => es.forEach(({ target: d }) => {
    const n = d.querySelector(".pn");
    d.classList.remove("tight");
    d.classList.toggle("tight", n.scrollWidth > n.clientWidth + 1 || n.scrollHeight > n.clientHeight + 1 || parseFloat(getComputedStyle(n).fontSize) < 7);
  }));
  root.querySelectorAll(".plab > div").forEach((d) => fit.observe(d));
  if (reduce) return;
  const ball = $(".ball", root);
  setTimeout(() => {
    ball.classList.add("in");
    if (k === 1) { ball.classList.add("hop"); return; }
    setTimeout(() => {
      ball.style.left = k === 0 ? "3.4%" : "96.6%";
      ball.classList.add("run");
      setTimeout(() => { $(k === 0 ? ".net.l" : ".net.r", root).classList.add("hit"); root.classList.add("scored"); }, 900);
    }, 380);
  }, 1000);
}

// ---- a thousand matches drawn from the model's chances, ten to a square ----
function simulator(root, p, k, pick, names) {
  const bins = $(".bins", root), btn = $(".btn", root), out = $(".verdict-s", root);
  let timer = 0;
  const draw = (c) => {
    bins.innerHTML = names.map((n, j) => `<div class="bin${j === k ? " h" : ""}"><div class="sq">${"<i></i>".repeat(Math.round(c[j] / 10))}</div>
      <div class="n"><span>${esc(n)}</span><b class="num">${c[j]}</b></div></div>`).join("");
  };
  draw([0, 0, 0]);
  btn.addEventListener("click", () => {
    clearInterval(timer);
    const c = [0, 0, 0];
    btn.firstChild.textContent = "Playing… ";
    timer = setInterval(() => {
      for (let i = 0; i < (reduce ? 1000 : 25) && c[0] + c[1] + c[2] < 1000; i++) {
        const r = Math.random(); c[r < p[0] ? 0 : r < p[0] + p[1] ? 1 : 2]++;
      }
      draw(c);
      const n = c[0] + c[1] + c[2];
      out.textContent = `${n} matches played…`;
      if (n >= 1000) {
        clearInterval(timer);
        btn.firstChild.textContent = "Play again ";
        const won = c[k], v = Math.round(p[k] * 100);
        out.textContent = won < 500 && v < 50
          ? `${pick}: ${won} of 1,000. Even as the pick, it failed to happen ${1000 - won} times. At ${v}%, it does not happen more often than it does.`
          : `${pick}: ${won} of 1,000. The model says ${v}%; play again and the count moves around it.`;
      }
    }, 40);
  });
}

// ---- why: each input's push, a bar from the middle line towards the side it favours ----
function why(rows, m) {
  const max = Math.max(...rows.map((r) => Math.abs(r.push)), 0.01);
  const main = rows.reduce((a, b) => (Math.abs(b.push) > Math.abs(a.push) ? b : a));
  const side = main.push > 0 ? m.home : m.away;
  const name = main.input[0].toLowerCase() + main.input.slice(1);
  return `<div class="whyax"><span>← ${esc(m.away)}</span><span>${esc(m.home)} →</span></div>
    <div class="why">${rows.map((r) => {
      const short = (SHORT.find(([full]) => r.input.startsWith(full)) || [r.input, r.input])[1];
      const w = (Math.abs(r.push) / max) * 50;
      return `<div class="wr reveal" title="${esc(r.input)}${r.value ? `: ${esc(r.value)}` : ""} · push ${r.push > 0 ? "+" : ""}${r.push.toFixed(2)}">
        <span class="wl">${esc(short)}${r.value ? `<small>${esc(r.value)}</small>` : ""}</span>
        <span class="wt"><i class="${r.push > 0 ? "h" : "a"}" data-w="${w.toFixed(1)}"></i></span>
        <b class="num">${r.push > 0 ? "+" : ""}${r.push.toFixed(2)}</b></div>`;
    }).join("")}</div>
    <p class="note">The biggest factor is ${esc(name)}, which favours ${esc(side)}. Bars show what pushes the prediction each way, towards a home win or an away win; green favours the home side.</p>`;
}

function headToHead(meets, m) {
  if (!meets.length) return `<p class="lede">They have not met in the top two divisions since 1993/94.</p>`;
  const last = meets.slice(-10);
  const res = last.map((r) => {
    const [mine, theirs] = r.home === m.home ? [r.hg, r.ag] : [r.ag, r.hg];
    return mine > theirs ? "W" : mine < theirs ? "L" : "D";
  });
  const line = (r) => `${esc(r.home)} <b class="num">${r.hg}–${r.ag}</b> ${esc(r.away)}`;
  const mon = (d) => new Date(d + "T12:00:00Z").toLocaleString("en-GB", { month: "short", year: "numeric", timeZone: "UTC" });
  const here = meets.filter((r) => r.home === m.home).at(-1);
  const n = meets.length, count = (x) => res.filter((r) => r === x).length;
  return `<p class="lede">${n} meeting${n === 1 ? "" : "s"} in the top two divisions since 1993/94. ${n > 1 ? `The last ${last.length}, from` : "From"} ${esc(m.home)}'s side${n > 1 ? ", oldest first" : ""}: ${count("W")} won, ${count("D")} drawn, ${count("L")} lost.</p>
    <div class="hh">${res.map((x, i) => `<span class="hd ${x}" style="--i:${i}" title="${esc(`${last[i].home} ${last[i].hg}–${last[i].ag} ${last[i].away}`)}">${x}</span>`).join("")}</div>
    <div class="hl">${last.slice(-5).reverse().map((r) => `<div class="hr reveal"><span class="num">${mon(r.date)}</span><span>${line(r)}</span></div>`).join("")}</div>
    ${here ? `<p class="note">Last time at ${esc(m.home)}: ${esc(m.home)} ${here.hg}–${here.ag} ${esc(m.away)}, ${here.season >= "90" ? 19 : 20}${here.season.slice(0, 2)}/${here.season.slice(2)}.</p>` : ""}`;
}

async function main() {
  const want = new URLSearchParams(location.search).get("m") || "";
  let M;
  try { M = await load("matches"); }
  catch { $(".body").innerHTML = `<p class="none">This match could not be loaded. Try again in a minute.</p>`; return; }
  const m = M.matches.find((x) => idOf(x) === want);
  if (!m) {
    document.title = "Football odds · Match not found";
    $(".duel").innerHTML = `<div class="head"><p class="lbl"><span>Match</span></p><h1 class="title"><span class="ln"><span>Match not found${dot(".")}</span></span></h1>
      <p class="lede">It may have been played already. Every match still to come is on <a href="/">Matches</a>.</p></div>`;
    return;
  }
  const [ids, i] = neighbours(M.matches, m);
  const go = (j) => `/match/?m=${ids[(j + ids.length) % ids.length]}`;
  $(".pager").innerHTML = `<a href="${go(i - 1)}" aria-label="Previous match">‹</a><span class="num">${i + 1}/${ids.length}</span><a href="${go(i + 1)}" aria-label="Next match">›</a>`;
  addEventListener("keydown", (e) => {
    // Alt+← and the like are the browser's own ("back")
    if (e.altKey || e.ctrlKey || e.metaKey || e.shiftKey || e.target.closest("input, textarea, button")) return;
    if (e.key === "ArrowLeft") location.href = go(i - 1);
    if (e.key === "ArrowRight") location.href = go(i + 1);
  });

  let X = null;
  try { X = await load(`match/${want}`); } catch { /* the page still shows the chances, and says the rest is missing */ }

  const p = m.p, w = p.map((x) => Math.round(x * 100)), k = p.indexOf(Math.max(...p));
  const L = M.leagues[m.league];
  const names = [`${m.home} win`, "Draw", `${m.away} win`], pick = names[k];
  const kick = m.kickoff ? new Date(m.kickoff) : null;
  const day = new Date(m.date + "T12:00:00Z").toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short", timeZone: "UTC" });
  document.title = `Football odds · ${m.home} v ${m.away}`;

  $(".duel").innerHTML = `
    <a class="side" href="/team/?team=${slug(m.home)}" aria-label="${esc(m.home)}, home. Open the team page">${crest(M.crests, m.home)}<b>${esc(m.home)}</b> <small>Home</small></a>
    <div class="mid"><img src="${esc(L.logo)}/tiny" alt="${esc(L.name)}" width="26" height="26"><span class="k num">${kick ? time(kick) : "TBC"}</span>
      <span>${esc(day)}</span><span class="st ${status(kick)[1]}">${esc(status(kick)[0])}</span></div>
    <a class="side" href="/team/?team=${slug(m.away)}" aria-label="${esc(m.away)}, away. Open the team page">${crest(M.crests, m.away)}<b>${esc(m.away)}</b> <small>Away</small></a>
    <h1 class="sr">${esc(m.home)} v ${esc(m.away)}, ${esc(L.name)}</h1>`;

  const market = bookmakers(m.odds);
  const edge = market ? w[k] - Math.round(market[k] * 100) : null;
  const fair = p.map((x) => 1 / x);
  const X_s = X?.sample;
  $(".body").innerHTML = `
    <div class="pitch" role="img" aria-label="${esc(`The pitch split by the model's chances: ${m.home} ${w[0]}%, draw ${w[1]}%, ${m.away} ${w[2]}%`)}">
      <div class="zones">${[0, 1, 2].map((j) => `<div class="${j === k ? "lead" : ""}"></div>`).join("")}</div>${PITCH}
      <i class="net l"></i><i class="net r"></i><i class="ball"></i>
      <div class="plab">${[m.home, "Draw", m.away].map((n, j) => `<div class="${j === k ? "lead" : ""}"><b class="num"><span>0</span><s>%</s></b><span class="pn">${esc(n)}</span></div>`).join("")}</div>
    </div>
    <div class="stats">
      <div class="stat reveal pickstat"><span class="lbl">The pick</span><b class="pickname">${esc(pick)}</b><small>model ${w[k]}%</small></div>
      <div class="stat reveal"><span class="lbl">Bookmakers ${sampleTag(M.odds_sample)}</span><b class="num">${market ? pctB(Math.round(market[k] * 100)) : "—"}</b><small>same outcome, margin taken out</small></div>
      <div class="stat reveal${edge > 0 ? " best" : ""}"><span class="lbl">Difference</span><b class="num">${edge === null ? "—" : `${edge > 0 ? "+" : ""}${edge} pt${Math.abs(edge) === 1 ? "" : "s"}`}</b><small>${edge === null ? "no odds yet" : edge > 0 ? "the model rates it higher" : edge < 0 ? "the market rates it higher" : "the same"}</small></div>
    </div>

    <section class="card reveal"><p class="lbl">Odds ${sampleTag(M.odds_sample)}</p><h2 class="h2">The model's price <em>and the market's${dot(".")}</em></h2>
      <div class="otbl odds"><div class="orow h"><span></span><span>Model, fair</span><span>Bookmakers</span></div>
      ${names.map((n, j) => `<div class="orow${j === k ? " on" : ""}"><span>${esc(n)}</span><span class="num">${fair[j].toFixed(2)}</span><span class="num">${m.odds ? m.odds[j].toFixed(2) : "—"}</span></div>`).join("")}</div>
      <p class="note">Fair odds are 1 ÷ the model's probability, with no margin. The bookmakers' column is the average pre-match price from football-data; their percentage above has the margin taken out.</p></section>

    <section class="card reveal sim"><div class="deck-top"><div><p class="lbl">See what ${w[k]}<span class="lp">%</span> means</p><h2 class="h2">Play it a thousand times${dot(".")}</h2></div>
      <button class="btn" type="button">Play 1,000 matches <span aria-hidden="true">&gt;</span></button></div>
      <div class="bins"></div><p class="verdict-s" aria-live="polite">A favourite is not a certainty. Press play and see how often the pick comes off.</p></section>

    ${X ? `<section class="card reveal"><p class="lbl">Why this prediction ${sampleTag(X_s)}</p><h2 class="h2">What the model weighs${dot(".")}</h2>
      ${X.why?.length ? why(X.why, m) : `<p class="lede">No current form found for one of these teams.</p>`}</section>

    <section class="card reveal"><p class="lbl">Head to head ${sampleTag(X_s)}</p><h2 class="h2">The history${dot(".")}</h2>${headToHead(X.h2h, m)}</section>

    <section class="card reveal"><p class="lbl">Ratings ${sampleTag(X_s)}</p><h2 class="h2">Where they stand${dot(".")}</h2>
      <div class="duo">${[["home", m.home], ["away", m.away]].map(([s, t]) => `<a class="tile" href="/team/?team=${slug(t)}" aria-label="${esc(`${t}: rating ${X.ratings[s].elo}. Open the team page`)}">
        <span class="tn">${crest(M.crests, t)}${esc(t)}</span>${X.ratings[s].elo == null ? `<b class="num">—</b>` : `<b class="num" data-v="${X.ratings[s].elo}">0</b>`}${X.ratings[s].history.length > 1 ? spark(X.ratings[s].history) : ""}
        <span class="tg">Since 2016 · team page <span aria-hidden="true">&gt;</span></span></a>`).join("")}</div></section>`
    : `<section class="card reveal" role="status"><p class="lbl">Reasons, history and ratings</p><h2 class="h2">Not loaded${dot(".")}</h2>
      <p class="lede">The rest of this match's page could not be loaded. Its chances above are complete. Try again in a minute.</p></section>`}
    <p class="note">Match ${i + 1} of ${ids.length} · use ‹ › or the arrow keys to move between matches.</p>`;

  pitch($(".pitch"), p.map((x) => x * 100), k);
  simulator($(".sim"), p, k, pick, [m.home, "Draw", m.away]);
  reveal(document.querySelectorAll(".body .reveal"), (el) => {
    if (el.classList.contains("wr")) { const b = $(".wt i", el); requestAnimationFrame(() => (b.style.width = `${b.dataset.w}%`)); }
  });
  reveal(document.querySelectorAll(".hh"), (el) => el.classList.add("lit"));
  reveal(document.querySelectorAll(".tile"), (el) => {
    const b = $("b", el);
    if (b.dataset.v) countUp(b, +b.dataset.v, { ms: 1100 });
    el.classList.add("drawn");
  });
}
main();
