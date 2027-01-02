// Matches (v2 views/upcoming.py): this round day by day, each with the model's chances and its pick lit green;
// then the matches already under way, and the biggest upset on this date. A row opens the match.
import { boot, session, ukToday, division, load, esc, slug, crest, dot, reveal, countUp, status, time, dayLong, dayAbbr, reduce } from "./core.js";

boot();
const PICK = ["Home", "Draw", "Away"];
const $ = (s) => document.querySelector(s);
let D, league = session.get("league") || "all";

function dateRange(days) {
  const f = new Date(days[0] + "T12:00:00Z"), l = new Date(days[days.length - 1] + "T12:00:00Z");
  const mon = (d, y) => d.toLocaleString("en-GB", { month: "long", ...(y ? { year: "numeric" } : {}), timeZone: "UTC" });
  if (f.getUTCMonth() === l.getUTCMonth() && f.getUTCFullYear() === l.getUTCFullYear())
    return f.getTime() === l.getTime() ? `${f.getUTCDate()} ${mon(f, 1)}` : `${f.getUTCDate()}–${l.getUTCDate()} ${mon(f, 1)}`;
  return `${f.getUTCDate()} ${mon(f)} – ${l.getUTCDate()} ${mon(l, 1)}`;
}

function row(m, now) {
  const kick = m.kickoff ? new Date(m.kickoff) : null;
  const k = m.p.indexOf(Math.max(...m.p));
  const [text, cls] = status(kick, now);
  const past = kick && kick <= now;
  const id = `${m.date}-${slug(m.home)}-${slug(m.away)}`;
  const fav = (side) => (k === 0 && side === 0) || (k === 2 && side === 1) ? " fav" : "";
  // read aloud: the time, the clubs, then the three chances; the bar and the counting figure say the same to the eye
  const chances = `home ${Math.round(m.p[0] * 100)}%, draw ${Math.round(m.p[1] * 100)}%, away ${Math.round(m.p[2] * 100)}%`;
  return `<a class="row reveal${past ? " past" : ""}" href="/match/?m=${id}" data-k="${k}"
      data-p="${m.p.join(",")}" data-kick="${m.kickoff ?? ""}">
    <span class="t"><b>${kick ? time(kick) : "TBC"}</b><small class="${cls}">${esc(text)}</small></span>
    <span class="teams">
      <span class="tm${fav(0)}">${crest(D.crests, m.home)}<span>${esc(m.home)}</span></span>
      <span class="sr">v</span>
      <span class="tm${fav(1)}">${crest(D.crests, m.away)}<span>${esc(m.away)}</span></span>
    </span>
    <span class="sr">${chances}</span>
    <span class="bar" aria-hidden="true">${m.p.map((_, j) => `<i class="${j === k ? "on" : ""}"></i>`).join("")}</span>
    <span class="pv" aria-hidden="true"><b class="num"><span>0</span><s>%</s></b><small>${PICK[k]}</small></span>
    <span class="go" aria-hidden="true">&gt;</span>
  </a>`;
}

// a row arriving: the three chances grow to their widths, then the pick's percentage counts up
function arrive(el) {
  const p = el.dataset.p.split(",").map(Number), k = +el.dataset.k;
  el.querySelectorAll(".bar i").forEach((i, j) => {
    if (!reduce) i.style.transitionDelay = `${j * 70}ms`;
    i.style.width = `${(p[j] * 100).toFixed(2)}%`;
  });
  countUp(el.querySelector(".pv b span"), p[k] * 100, { ms: 900 });
}

function roundStrip(ms, now) {
  const kicks = ms.filter((m) => m.kickoff).map((m) => new Date(m.kickoff)).sort((a, b) => a - b);
  if (!kicks.length) return "";
  const next = kicks.find((k) => k > now);
  const live = (k) => k <= now && now < +k + 115 * 60000;
  const segs = kicks.map((k) => `<i class="${live(k) ? "live" : k <= now ? "done" : k === next ? "next" : ""}"></i>`).join("");
  const done = kicks.filter((k) => k <= now).length;
  const nextText = next ? `${dayAbbr(next)} · ${time(next)} <small>${esc(status(next, now)[0])}</small>` : "Every match has kicked off";
  return `<div class="round"><div class="k"><p class="lbl">Next kick-off</p><span class="v">${nextText}</span></div>
    <div class="n"><b class="num">${done}/${kicks.length}</b>kicked off</div>
    <div class="segs" role="img" aria-label="${done} of ${kicks.length} matches kicked off">${segs}</div></div>`;
}

function onThisDay(o) {
  if (!o) return "";
  const homeWon = o.result === "H";
  const score = homeWon ? `${o.home_goals}–${o.away_goals}` : `${o.away_goals}–${o.home_goals}`;
  const line = homeWon ? `${esc(o.home)} beat ${esc(o.away)} <span class="score">${score}</span>`
                       : `${esc(o.away)} won <span class="score">${score}</span> at ${esc(o.home)}`;
  const d = new Date(o.date + "T12:00:00Z");
  return `<div class="otd reveal"><span class="pair">${crest(D.crests, o.home)}${crest(D.crests, o.away)}</span><div>
    <p class="lbl">On this day · ${d.toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" })}
    ${o.sample ? '<span class="tag">Sample</span>' : ""}</p>
    <p>${line} in the ${division(o.league, o.date)}: the biggest upset by rating on this date since 1995.</p></div></div>`;
}

// ---------- between rounds: the last round against the picks, the season's leaders, the hourly check ----------
const argmax = (p) => p.indexOf(Math.max(...p));
const shortDay = (d, o) => new Date(d + "T12:00:00Z").toLocaleDateString("en-GB", { ...o, timeZone: "UTC" });

// the last round: the latest match day and the days just before it, while no day is skipped
function lastRound(live) {
  const days = [...new Set(live.map((g) => g.d))].sort();
  let i = days.length - 1;
  while (i > 0 && (new Date(days[i]) - new Date(days[i - 1])) / 864e5 <= 1) i--;
  const keep = new Set(days.slice(i));
  return live.filter((g) => keep.has(g.d)).map((g) => ({ ...g, k: argmax(g.m), fav: argmax(g.pre) }));
}

function recap(gs) {
  const right = gs.filter((g) => g.k === g.r);
  const first = gs[0].d, last = gs.at(-1).d;
  const span = first === last ? shortDay(last, { weekday: "long", day: "numeric", month: "long" })
    : `${shortDay(first, { day: "numeric", ...(first.slice(5, 7) === last.slice(5, 7) ? {} : { month: "long" }) })}–${shortDay(last, { day: "numeric", month: "long" })}`;
  // the calls worth showing: right against the bookmakers' favourite first, then the most confident right ones
  const brave = right.filter((g) => g.fav !== g.r).sort((a, b) => a.pre[a.r] - b.pre[b.r]);
  const sure = right.filter((g) => g.fav === g.r).sort((a, b) => b.m[b.r] - a.m[a.r]);
  const picks = [...brave, ...sure].slice(0, 3);
  const side = (g) => (g.k === 0 ? g.h : g.k === 2 ? g.a : "the draw");
  const line = (g) => `<li class="reveal"><span class="pair">${crest(D.crests, g.h)}${crest(D.crests, g.a)}</span>
    <span class="cl"><b>${esc(g.h)} <span class="num">${g.hg}–${g.ag}</span> ${esc(g.a)}</b>
    <small>Picked ${esc(side(g))} at ${Math.round(g.m[g.k] * 100)}%${g.fav !== g.r ? ` · bookmakers gave it ${Math.round(g.pre[g.r] * 100)}%` : ""}</small></span>
    ${g.fav !== g.r ? '<span class="tag up">Against the market</span>' : ""}</li>`;
  return `<section class="lastr card reveal"><p class="lbl">Last round · ${esc(span)}</p>
    <h2 class="h2"><span class="num" data-to="${right.length}">0</span> of <span class="num">${gs.length}</span> called${dot(".")}</h2>
    <div class="ldots" role="img" aria-label="${right.length} of ${gs.length} picks right">${gs.map((g, i) => `<i class="${g.k === g.r ? "r" : ""}" style="--i:${i}"></i>`).join("")}</div>
    ${picks.length ? `<ul class="calls">${picks.map(line).join("")}</ul>` : ""}
    <a class="btn ghost" href="/record/">Every pick so far <span aria-hidden="true">&gt;</span></a></section>`;
}

function leaders(T) {
  const blocks = [["E0", "p_title", "Title"], ["E1", "p_promotion", "Top two"]].filter(([lg]) => T.tables[lg]);
  return `<section class="stand card reveal"><p class="lbl">Where things stand · ${T.n_sims.toLocaleString("en-GB")} simulated seasons</p>
    <h2 class="h2">The race so far${dot(".")}</h2><div class="races">${blocks.map(([lg, key, what]) => {
      const top = [...T.tables[lg]].sort((a, b) => b[key] - a[key]).slice(0, 3);
      return `<div class="race"><p class="lbl">${esc(T.leagues[lg].name)} · ${what}</p>${top.map((r, j) =>
        `<a class="rr reveal${j ? "" : " lead"}" href="/team/?team=${slug(r.team)}" data-v="${r[key]}">${crest(D.crests, r.team)}<span>${esc(r.team)}</span>
          <span class="rt" aria-hidden="true"><i></i></span><b class="num"><span>0</span><s>%</s></b></a>`).join("")}</div>`;
    }).join("")}</div>
    <a class="btn ghost" href="/table/">Full tables <span aria-hidden="true">&gt;</span></a></section>`;
}

async function between() {
  const [R, T, M] = await Promise.all(["record", "table", "meta"].map((n) => load(n).catch(() => null)));
  const ago = M?.results_to ? shortDay(M.results_to, { weekday: "short", day: "numeric", month: "short" }).replace(",", "") : "";
  let out = `<p class="watch"><i aria-hidden="true"></i>Checking for new fixtures every hour${ago ? ` · results to ${esc(ago)}` : ""}</p>`;
  if (R?.live?.length) out += recap(lastRound(R.live));
  if (T?.tables) out += leaders(T);
  $(".round-slot").innerHTML = out;
  reveal(document.querySelectorAll(".round-slot .reveal"), (el) => {
    const n = el.querySelector(".h2 [data-to]");
    if (n) { countUp(n, +n.dataset.to, { ms: 1100 }); el.classList.add("lit"); }
    if (el.classList.contains("rr")) {
      const v = +el.dataset.v;
      requestAnimationFrame(() => (el.querySelector(".rt i").style.width = `${v * 100}%`));
      countUp(el.querySelector("b span"), v * 100, { ms: 1000 });
    }
  });
}

function render() {
  const now = new Date();
  const shown = D.matches.filter((m) => league === "all" || m.league === league);
  const started = (m) => m.kickoff && new Date(m.kickoff) <= now;
  const ahead = shown.filter((m) => !started(m)), past = shown.filter(started);
  const byDay = new Map();
  for (const m of ahead.sort((a, b) => (a.kickoff || "z").localeCompare(b.kickoff || "z") || a.home.localeCompare(b.home)))
    byDay.set(m.date, [...(byDay.get(m.date) || []), m]);
  let out = "";
  for (const [day, games] of [...byDay].sort()) {
    out += `<div class="day reveal"><p class="lbl">${dayLong(new Date(day + "T12:00:00Z"))}</p>
      <p class="lbl">${games.length} match${games.length === 1 ? "" : "es"}</p></div>` + games.map((m) => row(m, now)).join("");
  }
  if (!ahead.length) out += `<p class="none">${shown.length ? "Every match in this round has kicked off." : `No ${esc(D.leagues[league].name)} matches in this round.`} The next fixtures appear once football-data publishes them.</p>`;
  if (past.length) {
    out += `<div class="day reveal"><p class="lbl">Kicked off · results arrive with the next update</p><p class="lbl">${past.length}</p></div>`
        + past.sort((a, b) => a.kickoff.localeCompare(b.kickoff)).map((m) => row(m, now)).join("");
  }
  $(".list").innerHTML = out;
  reveal(document.querySelectorAll(".list .reveal"), (el) => el.classList.contains("row") && arrive(el));
}

function switcher() {
  const opts = [["all", "All matches", null], ...Object.entries(D.leagues).map(([c, l]) => [c, l.name, l.logo])];
  const box = $(".switch");
  box.innerHTML = `<span class="knob" aria-hidden="true"></span>` + opts.map(([v, label, logo]) =>
    `<button type="button" data-v="${v}" aria-pressed="${v === league}">${logo ? `<img src="${esc(logo)}/tiny" alt="" width="20" height="20">` : ""}${esc(label)}</button>`).join("");
  const knob = box.querySelector(".knob");
  const place = (instant) => {
    const b = box.querySelector(`[data-v="${league}"]`);
    if (instant) knob.style.transition = "none";
    knob.style.width = `${b.offsetWidth}px`;
    knob.style.transform = `translateX(${b.offsetLeft}px)`;
    if (instant) requestAnimationFrame(() => (knob.style.transition = ""));
  };
  box.addEventListener("click", (e) => {
    const b = e.target.closest("button");
    if (!b || b.dataset.v === league) return;
    league = b.dataset.v;
    session.set("league", league);
    box.querySelectorAll("button").forEach((x) => x.setAttribute("aria-pressed", x === b));
    place();
    const list = $(".list");
    if (reduce || !document.startViewTransition) return render();
    document.startViewTransition(render);
  });
  place(true);
  addEventListener("resize", () => place(true));
  document.fonts?.ready.then(() => place(true));
}

// the countdowns and the round strip stay right: every 30 seconds, only the words that change
function tick() {
  const now = new Date();
  document.querySelectorAll(".row[data-kick]").forEach((el) => {
    if (!el.dataset.kick) return;
    const [text, cls] = status(new Date(el.dataset.kick), now);
    const s = el.querySelector(".t small");
    if (s.textContent !== text) { s.textContent = text; s.className = cls; }
  });
  const strip = $(".round");
  if (!strip) return;
  // update in place, so the segments do not grow in again
  const fresh = document.createElement("div");
  fresh.innerHTML = roundStrip(D.matches, now);
  const f = fresh.firstElementChild;
  strip.querySelector(".v").innerHTML = f.querySelector(".v").innerHTML;
  strip.querySelector(".n").innerHTML = f.querySelector(".n").innerHTML;
  const old = strip.querySelectorAll(".segs i");
  f.querySelectorAll(".segs i").forEach((i, j) => old[j] && (old[j].className = i.className));
  strip.querySelector(".segs").setAttribute("aria-label", f.querySelector(".segs").getAttribute("aria-label"));
}

async function main() {
  try { D = await load("matches"); }
  catch { $(".list").innerHTML = `<p class="none">The predictions could not be loaded. Try again in a minute.</p>`; return; }
  // the export holds one upset for every calendar day ("MM-DD"), so the line stays right between updates
  const today = ukToday().slice(5);
  const otd = D.on_this_day?.date ? D.on_this_day : D.on_this_day?.[today];
  const showOtd = () => {
    document.querySelector(".otd-slot").innerHTML = onThisDay(otd);
    reveal(document.querySelectorAll(".otd"));
  };
  if (!D.matches.length) {
    $(".head > .lbl").innerHTML = "<span>Next fixtures · kick-off times are UK time</span>";
    $(".title").innerHTML = `<span class="ln"><span>Between</span></span> <span class="ln"><span>rounds${dot(".")}</span></span>`;
    $(".lede").textContent = "The next fixtures land here within the hour they are published, each with its chances. Until then: how the last round went, and where the season stands.";
    $(".switch").remove();   // an empty league switch would show as a stray dot
    $(".list").remove();     // and the empty list as a tall gap
    await between();
    showOtd();
    return;
  }
  if (!D.leagues[league]) league = "all";   // a remembered league that is no longer there
  const days = [...new Set(D.matches.map((m) => m.date))].sort();
  // "weekend" only when every match is Friday to Monday; a midweek match in the list makes it "week"
  const weekend = days.every((d) => [5, 6, 0, 1].includes(new Date(d + "T12:00:00Z").getUTCDay()));
  $(".head > .lbl").innerHTML = `<span>${dateRange(days)} · kick-off times are UK time</span>${D.sample ? '<span>Sample data</span>' : ""}`;
  $(".title").innerHTML = `<span class="ln"><span>This</span></span> <span class="ln"><span>${weekend ? "weekend" : "week"}${dot(".")}</span></span>`;
  $(".round-slot").innerHTML = roundStrip(D.matches, new Date());
  switcher();
  render();
  showOtd();
  setInterval(tick, 30000);
}
main();
