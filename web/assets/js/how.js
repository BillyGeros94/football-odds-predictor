// How (v2 views/performance.py): how far the model closes the gap from a naive baseline to the bookmakers, the five
// steps from data to the live record, season by season, calibration, home advantage and the limitations. The full
// model report (every model, Brier, calibration error, tuning) lives in the repository's README.
import { boot, load, esc, dot, reveal, countUp, reduce } from "./core.js";
import { lineChart, barChart, calibration } from "./charts.js";

boot();
const $ = (s, el = document) => el.querySelector(s);
const STEPS = [
  ["The data", "Results, shots on target and bookmakers' odds for every Premier League and Championship match since 2015/16: over 10,500 matches and 59 teams, refreshed whenever new results arrive. Older results, back to 1993/94, appear only in the clubs' histories; the model never sees them."],
  ["Ratings", "Every team gets one strength rating, updated after each match and shared across both leagues. Bigger wins move it more, and each summer it drifts part of the way back to average."],
  ["The model", "Two models read the rating gap and recent shots on target, and their chances are averaged. Bookmakers' odds are never an input, only the benchmark."],
  ["The test", "Each season was predicted using only the seasons before it. The final test ran once, on {n} matches never used to tune anything, against the bookmakers' closing odds."],
  ["Live", "Every hour it checks for new fixtures and predicts them. Each prediction is saved before kick-off, then scored against the bookmakers on the same matches."],
];
const LIMITS = [
  "The live comparison favours the market: a prediction can be made up to four days before kick-off, while closing odds include late team news. Pre-match odds are the fairer test.",
  "Predictions are only ever saved before kick-off. A match is missed only if its fixture is published too close to kick-off for the hourly check.",
  "No line-ups, injuries or xG: the model only knows results, shots on target and ratings.",
  'Data from <a href="https://www.football-data.co.uk">football-data.co.uk</a>, used under its terms.'];
const season = (s) => `${s.slice(0, 2)}/${s.slice(2)}`;
const f4 = (v) => v.toFixed(4);
const sampleTag = (on) => (on ? '<span class="tag">Sample</span>' : "");

const stat = (label, value, small, dp = 0) => `<div class="stat reveal" data-v="${value}" data-dp="${dp}"><span class="lbl">${esc(label)}</span>
  <b class="num"><span>0</span></b><small>${esc(small)}</small></div>`;

async function main() {
  let D;
  try { D = await load("how"); }
  catch { $(".body").innerHTML = `<p class="none">This page could not be loaded. Try again in a minute.</p>`; return; }
  const M = D.metrics, o = Object.fromEntries(M.overall.map((r) => [r.model, r]));
  const loss = (m) => o[m].log_loss;
  const gap = ((loss("baseline") - loss("average")) / (loss("baseline") - loss("market"))) * 100;
  const first = M.test_seasons[0], last = new Date(M.run_date + "T12:00:00Z");
  const lastText = `${last.getUTCDate()} ${last.toLocaleString("en-GB", { month: "short", year: "numeric", timeZone: "UTC" })}`;
  const n = M.matches.toLocaleString("en-GB");

  $(".title").innerHTML = `<span class="ln"><span>It closes <span class="num big">0</span><s class="pct">%</s></span></span> <span class="ln"><span>of the gap</span></span>`;
  countUp($(".title .big"), gap, { ms: 1400 });
  $(".verdict").innerHTML = "<em>to the market.</em>";
  if (D.sample) $(".smp").textContent = "Two charts are samples";

  $(".body").innerHTML = `
    <div class="gap" style="--g:${gap.toFixed(1)}%">
      <div class="gtrack" role="img" aria-label="${Math.round(gap)}% of the way from the baseline to the closing odds">
        <i class="gfill"></i><span class="ball" aria-hidden="true"><svg viewBox="0 0 20 20"><circle cx="10" cy="10" r="9"/><path d="M10 5.2l3.6 2.6-1.4 4.2H7.8L6.4 7.8z"/><path d="M10 1v4.2M13.6 7.8l4.2-1.6M12.2 12l2.6 3.6M7.8 12l-2.6 3.6M6.4 7.8L2.2 6.2"/></svg></span>
        <span class="gmk"><b class="num">${f4(loss("average"))}</b> Model</span></div>
      <div class="ends"><span><b class="num">${f4(loss("baseline"))}</b>Baseline<br>the usual home, draw and away rates</span>
        <span><b class="num">${f4(loss("market"))}</b>Closing odds<br>with team news and every bet</span></div>
    </div>
    <div class="stats">${stat("Test matches", M.matches, `20${season(first)} to ${lastText}`)}${stat("Seasons tested", M.test_seasons.length, "each predicted from the seasons before it")}${stat("Off by, on average", o.average.calibration_error * 100, `points between its chances and what happened · bookmakers ${(o.market.calibration_error * 100).toFixed(1)}`, 1)}</div>
    <ol class="steps">${STEPS.map(([h, p], i) => `<li class="step reveal"><span class="k num">0${i + 1}</span><div><h2 class="h3">${h}</h2><p>${esc(p.replace("{n}", n))}</p></div></li>`).join("")}</ol>
    <p class="note">It does not beat the bookmakers, which was expected: closing odds carry team news, line-ups and the money of everyone betting. What it does is stay honest: when it says 60%, the outcome happens about 60% of the time.</p>

    <section class="card reveal"><p class="lbl">By season · prediction score, lower is better</p><h2 class="h2">Season by season${dot(".")}</h2>
      <div class="key"><span><i class="sw s-model"></i>Model</span><span><i class="sw s-pre"></i>Market closing</span></div>
      <div class="chart" id="seasons"><div class="tip" hidden></div></div>
      <p class="note">The prediction score (log loss) rewards a high chance on the actual result and punishes confident misses. The last season covers matches up to ${lastText} only, so it is the least settled pair.</p></section>

    <section class="card reveal"><p class="lbl">Calibration ${sampleTag(D.sample)}</p><h2 class="h2">Does 60<s class="pct">%</s> mean 60<s class="pct">%</s>?</h2>
      <div class="key"><span><i class="s-model"></i>Model</span><span><i class="s-pre"></i>Market closing</span><span><i class="diagk"></i>Perfect</span></div>
      <div class="chart cals" id="cal"></div>
      <p class="note">Points on the diagonal mean that a 60% prediction happens about 60% of the time. Predicted chance across, how often it happened up, in %.${D.sample ? " Sample: drawn from this season's 280 earlier matches, so the groups are few and loose." : ""}</p></section>

    <section class="card reveal"><p class="lbl">Home advantage ${sampleTag(D.sample)}</p><h2 class="h2">How often the home side wins${dot(".")}</h2>
      <div class="key"><span><i class="s-model"></i>Premier League</span><span><i class="s-pre"></i>Championship</span></div>
      <div class="chart" id="home"><div class="tip" hidden></div></div>
      <p class="note">Share of matches won by the home side. The dip in 2020/21 is the season played without crowds.</p></section>

    <section class="card reveal"><p class="lbl">Limitations</p><h2 class="h2">What it does not know${dot(".")}</h2>
      <ul class="limits">${LIMITS.map((t) => `<li class="reveal"><span>${t}</span></li>`).join("")}</ul></section>`;

  // the gap: the ball rolls from the baseline to the model's place
  reveal([$(".gap")], (el) => el.classList.add("rolled"));
  reveal(document.querySelectorAll(".stat"), (el) => {
    const v = +el.dataset.v, dp = +el.dataset.dp;
    countUp($("b span", el), v, { ms: 1100, fmt: (x) => (dp ? x.toFixed(dp) : Math.round(x).toLocaleString("en-GB")) });
  });
  reveal(document.querySelectorAll(".body .reveal:not(.stat)"));
  const seasons = Object.keys(M.log_loss_by_season);
  barChart($("#seasons"), {
    labels: seasons.map(season), tipLabel: (l) => `Season ${l}`, domain: [0.94, 1.08], fmt: f4,
    series: [{ name: "Model", cls: "s-model", values: seasons.map((s) => M.log_loss_by_season[s].average) },
             { name: "Market closing", cls: "s-pre", values: seasons.map((s) => M.log_loss_by_season[s].market) }],
  });
  calibration($("#cal"), {
    panels: [["Home win", "home"], ["Draw", "draw"], ["Away win", "away"]].map(([title, k]) => ({ title, data: D.calibration[k] })),
    series: [{ key: "model", name: "Model", cls: "s-model" }, { key: "market", name: "Market closing", cls: "s-pre" }],
  });
  lineChart($("#home"), {
    labels: D.home.map((h) => season(h.season)), tipLabel: (l) => `Season ${l}`,
    fmt: (v) => `${(v * 100).toFixed(1)}<s>%</s>`, yfmt: (v) => `${Math.round(v * 100)}<tspan class="u">%</tspan>`, height: 280,
    series: [{ name: "Premier League", cls: "s-model", values: D.home.map((h) => h.E0) },
             { name: "Championship", cls: "s-pre", values: D.home.map((h) => h.E1) }],
  });
}
main();
