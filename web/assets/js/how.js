// How (v2 views/performance.py): how far the model closes the gap from a naive baseline to the bookmakers, the five
// steps from data to the live record, then the one-time final test in detail, calibration, tuning, home advantage and
// the limitations.
import { boot, load, esc, dot, reveal, countUp, reduce } from "./core.js";
import { lineChart, barChart, calibration } from "./charts.js";

boot();
const $ = (s, el = document) => el.querySelector(s);
const NAMES = { market: "Bookmakers' closing odds", logistic: "Logistic regression", average: "Average of both (main model)",
                boosting: "Gradient boosting", baseline: "Baseline (historical rates)" };
const STEPS = [
  ["The data", "Results, shots on target and market odds for every Premier League and Championship match since 2015/16: over 10,500 matches and 59 teams, loaded into PostgreSQL and refreshed whenever football-data changes."],
  ["Ratings", "One Elo strength number per team, updated after every match, on one scale for both leagues. Bigger wins move ratings more, and each summer every rating moves 40% of the way back to its league's average."],
  ["The model", "Logistic regression and gradient boosting on the rating gap and recent shots on target, averaged. Odds are never an input, only the benchmark."],
  ["The test", "Each season predicted using only the seasons before it. The final test ran once, on {n} matches never used for any decision, against the bookmakers' closing odds."],
  ["Live", "Every hour a workflow checks for new fixtures and predicts them. Each prediction is committed to the repository before kick-off, then scored against the market on the same matches."],
];
const TUNING = [["Start", "Logistic regression on plain Elo", 1.0348],
  ["Elo", "Bigger wins move ratings more; ratings pulled back each summer", 1.0309],
  ["Features", "Added shots on target (recent goals made it worse)", 1.0293],
  ["Boosting", "Tuned to few, shallow trees learning slowly (from 1.0528)", 1.0292],
  ["Final", "Average of logistic regression and boosting", 1.0271]];
const LIMITS = [
  "The live comparison favours the market: a prediction can be made up to four days before kick-off, while closing odds include late team news. Pre-match odds are the fairer test.",
  "Predictions are saved only before kick-off; a match is missed only if no run happens between its fixture appearing and kick-off.",
  "No line-ups, injuries or xG: the model only knows results, shots on target and ratings.",
  'Data from <a href="https://www.football-data.co.uk">football-data.co.uk</a>, used under its terms and not redistributed in the repository.'];
const season = (s) => `${s.slice(0, 2)}/${s.slice(2)}`;
const f4 = (v) => v.toFixed(4);
const sampleTag = (on) => (on ? '<span class="tag">Sample</span>' : "");

const stat = (label, value, small) => `<div class="stat reveal" data-v="${value}"><span class="lbl">${esc(label)}</span>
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

  $(".title").innerHTML = `<span class="ln"><span>It closes <span class="num big">0</span><s class="pct">%</s></span></span><span class="ln"><span>of the gap</span></span>`;
  countUp($(".title .big"), gap, { ms: 1400 });
  $(".verdict").innerHTML = "<em>to the market.</em>";
  if (D.sample) $(".smp").textContent = "Two charts are samples";

  $(".body").innerHTML = `
    <div class="gap" style="--g:${gap.toFixed(1)}%">
      <div class="gtrack" role="img" aria-label="${Math.round(gap)}% of the way from the baseline to the closing odds">
        <i class="gfill"></i><span class="ball" aria-hidden="true"><svg viewBox="0 0 20 20"><circle cx="10" cy="10" r="9"/><path d="M10 5.2l3.6 2.6-1.4 4.2H7.8L6.4 7.8z"/><path d="M10 1v4.2M13.6 7.8l4.2-1.6M12.2 12l2.6 3.6M7.8 12l-2.6 3.6M6.4 7.8L2.2 6.2"/></svg></span>
        <span class="gmk"><b class="num">${f4(loss("average"))}</b> Model</span></div>
      <div class="ends"><span><b class="num">${f4(loss("baseline"))}</b>Baseline<br>historical home, draw and away rates</span>
        <span><b class="num">${f4(loss("market"))}</b>Closing odds<br>with team news and every bet</span></div>
    </div>
    <div class="stats">${stat("Calibration error, model", o.average.calibration_error, `bookmakers ${f4(o.market.calibration_error)}`)}${stat("Brier score, model", o.average.brier, `bookmakers ${f4(o.market.brier)}`)}${stat("Test matches", M.matches, `20${season(first)} to ${lastText}`)}</div>
    <ol class="steps">${STEPS.map(([h, p], i) => `<li class="step reveal"><span class="k num">0${i + 1}</span><div><h3 class="h3">${h}</h3><p>${esc(p.replace("{n}", n))}</p></div></li>`).join("")}</ol>
    <p class="note">It does not beat the market, which was expected: closing odds carry team news, line-ups and the money of everyone betting. When it says 60%, the outcome happens about 60% of the time.</p>

    <section class="card reveal"><p class="lbl">Final test</p><h2 class="h2">Every model, the same matches${dot(".")}</h2>
      <div class="otbl"><div class="orow h"><span></span><span>Log loss</span><span>Brier</span><span>Calibration</span></div>
      ${M.overall.map((r) => `<div class="orow${r.model === "average" ? " on" : ""}${r.model === "market" ? " mkt" : ""}"><span>${NAMES[r.model]}</span><span class="num">${f4(r.log_loss)}</span><span class="num">${f4(r.brier)}</span><span class="num">${r.model === "baseline" ? "—" : f4(r.calibration_error)}</span></div>`).join("")}</div>
      <p class="note">Lower is better for all three. Logistic regression alone did slightly better than the average on this test (${f4(loss("logistic"))} against ${f4(loss("average"))}), but the average was chosen beforehand on the tuning seasons, and switching after seeing the test would defeat its purpose.</p></section>

    <section class="card reveal"><p class="lbl">By season</p><h2 class="h2">Log loss, season by season${dot(".")}</h2>
      <div class="key"><span><i class="sw s-model"></i>Model</span><span><i class="sw s-pre"></i>Market closing</span></div>
      <div class="chart" id="seasons"><div class="tip" hidden></div></div>
      <p class="note">The last season covers matches up to ${lastText} only, so it is the least settled pair.</p></section>

    <section class="card reveal"><p class="lbl">Calibration ${sampleTag(D.sample)}</p><h2 class="h2">Does 60<s class="pct">%</s> mean 60<s class="pct">%</s>?</h2>
      <div class="key"><span><i class="s-model"></i>Model</span><span><i class="s-pre"></i>Market closing</span><span><i class="diagk"></i>Perfect</span></div>
      <div class="chart cals" id="cal"></div>
      <p class="note">Points on the diagonal mean that a 60% prediction happens about 60% of the time. Predicted chance across, how often it happened up, in %.${D.sample ? " Sample: drawn from this season's 280 backtest matches, so the bins are few and loose." : ""}</p></section>

    <section class="card reveal"><p class="lbl">Tuning</p><h2 class="h2">What improved it${dot(".")}</h2>
      <div class="tune">${TUNING.map(([s, c, v], i) => `<div class="trn reveal" data-v="${v}"><span class="ts">${s}</span><span class="tc">${c}</span>
        <span class="tb"><i></i></span><b class="num${i === TUNING.length - 1 ? " fin" : ""}">${f4(v)}</b></div>`).join("")}</div>
      <p class="note">Log loss on the tuning seasons, 2019/20–2021/22, where every choice was made before the final test.</p></section>

    <section class="card reveal"><p class="lbl">Home advantage ${sampleTag(D.sample)}</p><h2 class="h2">Season by season${dot(".")}</h2>
      <div class="key"><span><i class="s-model"></i>Premier League</span><span><i class="s-pre"></i>Championship</span></div>
      <div class="chart" id="home"><div class="tip" hidden></div></div>
      <p class="note">Share of matches won by the home side. The dip in 2020/21 is the season played without crowds.</p></section>

    <section class="card reveal"><p class="lbl">Limitations</p><h2 class="h2">What it does not know${dot(".")}</h2>
      <ul class="limits">${LIMITS.map((t) => `<li class="reveal"><span>${t}</span></li>`).join("")}</ul></section>`;

  // the gap: the ball rolls from the baseline to the model's place
  reveal([$(".gap")], (el) => el.classList.add("rolled"));
  reveal(document.querySelectorAll(".stat"), (el) => {
    const v = +el.dataset.v, int = Number.isInteger(v);
    countUp($("b span", el), v, { ms: 1100, fmt: (x) => (int ? Math.round(x).toLocaleString("en-GB") : x.toFixed(4)) });
  });
  reveal(document.querySelectorAll(".body .reveal:not(.stat)"));
  // tuning: each step's bar shows how far below the starting point it got
  const lo = 1.025, hi = TUNING[0][2];
  reveal(document.querySelectorAll(".trn"), (el) => {
    const v = +el.dataset.v;
    requestAnimationFrame(() => ($(".tb i", el).style.width = `${(((hi + 0.004) - v) / ((hi + 0.004) - lo)) * 100}%`));
  });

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
