// Table (v2 views/season.py): the league table today and each club's chances of every finish, from playing the rest
// of the season many times with the model. A club opens its team page.
import { boot, session, load, esc, slug, crest, dot, reveal, countUp, reduce } from "./core.js";

boot();
const $ = (s, el = document) => el.querySelector(s);
// lines under the places that decide something, and what the line means
const CUTS = { E0: { 4: "Top 4", 17: "Drop zone" }, E1: { 2: "Automatic promotion", 8: "Play-offs", 21: "Drop zone" } };
const COLUMNS = { E0: [["p_title", "Title"], ["p_top4", "Top 4"], ["p_relegation", "Down"]],
                  E1: [["p_title", "Title"], ["p_promotion", "Top 2"], ["p_playoffs", "Play-offs"], ["p_relegation", "Down"]] };
const share = (x) => (x <= 0 ? "–" : x < 0.005 ? "<1" : x > 0.995 ? ">99" : `${Math.round(x * 100)}`);
const shareText = (x) => (x <= 0 ? "none" : `${share(x)}%`);
let D, league = session.get("table_league") || "E0";

function render() {
  const rows = D.tables[league] || [], cols = COLUMNS[league], cuts = CUTS[league];
  const L = D.leagues[league];
  $(".head > .lbl").innerHTML = `<span>Season 20${D.season.slice(0, 2)}/${D.season.slice(2)} · ${esc(L.name)}</span>` +
    (D.sample ? `<span title="${esc(D.sample_note || "")}">Sample chances</span>` : "");
  if (!rows.length) {
    $(".tbl").innerHTML = `<p class="none">${esc(L.name)} not simulated in this run, usually because not every team has played yet.</p>`;
    return;
  }
  const head = `<div class="thd" style="--cols:${cols.length}"><span>#</span><span>Club</span><span class="n wide">Pl</span>
    <span class="n wide">GD</span><span class="n">Pts</span>${cols.map(([, n]) => `<span class="n">${n}</span>`).join("")}</div>`;
  const body = rows.map((r, i) => {
    const pos = i + 1;
    const chances = cols.map(([c, n]) => `${n} ${shareText(r[c])}`).join(", ");
    const row = `<a class="trow reveal" href="/team/?team=${slug(r.team)}" style="--cols:${cols.length}"
        aria-label="${esc(`${pos}. ${r.team}, ${r.points} point${r.points === 1 ? "" : "s"}. ${chances}. Open the team page`)}">
      <span class="pos num">${pos}</span>
      <span class="club">${crest(D.crests, r.team)}<span>${esc(r.team)}</span></span>
      <span class="n wide num">${r.played}</span><span class="n wide num">${r.gd > 0 ? "+" : ""}${r.gd}</span>
      <span class="n num pts">${r.points}</span>
      ${cols.map(([c]) => `<span class="pc${r[c] >= 0.5 ? " hot" : ""}" data-w="${r[c]}"><b class="num">${share(r[c])}${r[c] > 0 ? "<s>%</s>" : ""}</b><span class="tr"><i></i></span></span>`).join("")}
    </a>`;
    return row + (cuts[pos] ? `<div class="cutline reveal" aria-hidden="true"><span>${cuts[pos]}</span></div>` : "");
  }).join("");
  $(".tbl").innerHTML = head + body;
  reveal(document.querySelectorAll(".tbl .reveal"), (el) => {
    if (!el.classList.contains("trow")) return;
    el.querySelectorAll(".pc").forEach((p, j) => {
      const w = Math.max(0, Math.min(1, +p.dataset.w));
      if (!reduce) p.querySelector("i").style.transitionDelay = `${j * 80}ms`;
      requestAnimationFrame(() => (p.querySelector("i").style.width = `${w * 100}%`));
    });
    countUp($(".pts", el), +$(".pts", el).textContent, { ms: 700 });
  });
}

function switcher() {
  const box = $(".switch");
  box.innerHTML = `<span class="knob" aria-hidden="true"></span>` + Object.entries(D.leagues).map(([v, l]) =>
    `<button type="button" data-v="${v}" aria-pressed="${v === league}"><img src="${esc(l.logo)}/tiny" alt="" width="20" height="20">${esc(l.name)}</button>`).join("");
  const knob = $(".knob", box);
  const place = (instant) => {
    const b = $(`[data-v="${league}"]`, box);
    if (instant) knob.style.transition = "none";
    knob.style.width = `${b.offsetWidth}px`;
    knob.style.transform = `translateX(${b.offsetLeft}px)`;
    if (instant) requestAnimationFrame(() => (knob.style.transition = ""));
  };
  box.addEventListener("click", (e) => {
    const b = e.target.closest("button");
    if (!b || b.dataset.v === league) return;
    league = b.dataset.v;
    session.set("table_league", league);
    box.querySelectorAll("button").forEach((x) => x.setAttribute("aria-pressed", x === b));
    place();
    if (reduce || !document.startViewTransition) return render();
    document.startViewTransition(render);
  });
  place(true);
  addEventListener("resize", () => place(true));
  document.fonts?.ready.then(() => place(true));
}

async function main() {
  try { D = await load("table"); }
  catch { $(".tbl").innerHTML = `<p class="none">The table could not be loaded. Try again in a minute.</p>`; return; }
  if (!D.tables || !Object.keys(D.tables).length) {
    $(".lede").textContent = "The first simulation runs with the next update after new results.";
    return;
  }
  if (!D.tables[league]) league = "E0";
  $(".lede").textContent = `The table today, and how often each club finishes where, when the rest of the season is played ${D.n_sims.toLocaleString("en-GB")} times with the model.`;
  switcher();
  render();
  const run = new Date(D.run_at);
  const when = run.toLocaleString("en-GB", { day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit", timeZone: "UTC" });
  $(".tnote").textContent = `Simulated ${when} UTC. Each remaining match is played with the model's probabilities. Ratings and form stay as they are now; ties on points are broken by current goal difference, then at random; points deductions are not included; the Championship's play-offs, for the clubs finishing 3rd to 8th, are not simulated. Open a club for its rating history and how its chances have moved.`;
}
main();
