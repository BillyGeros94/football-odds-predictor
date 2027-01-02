// Hand-made SVG charts for the site: hairline grids, Tektur figures, lines that draw themselves in, bars that grow,
// and a crosshair with a tooltip on hover or touch. Series classes (s-model, s-pre, s-close, s-e0, s-e1) set colours.
import { esc, reveal, reduce } from "./core.js";

function niceTicks(lo, hi, n) {
  const step0 = (hi - lo) / n, mag = 10 ** Math.floor(Math.log10(step0));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= step0);
  const t = [];
  for (let v = Math.ceil(lo / step - 1e-9) * step; v <= hi + 1e-9; v += step) t.push(+v.toFixed(6));
  return t;
}

// one draw per width; redrawn (without the entrance) when the box changes width
function responsive(box, draw) {
  draw(true);
  let w = box.clientWidth;
  new ResizeObserver(() => { if (box.clientWidth && box.clientWidth !== w) { w = box.clientWidth; draw(false); } }).observe(box);
}

function tipAt(box, tip, x, W, html) {
  tip.innerHTML = html;
  tip.hidden = false;
  const tw = tip.offsetWidth, at = x > W / 2 ? x - tw - 14 : x + 14;
  tip.style.left = `${Math.min(Math.max(at, 0), W - tw)}px`;
}

// ---- lines over categories (seasons, match days): {labels, series:[{name, cls, values}], fmt, yfmt, dash:[cls]} ----
export function lineChart(box, { labels, series, fmt, yfmt, tipLabel = (l) => l, height = 300, phoneHeight = 240, zero = false }) {
  const tip = box.querySelector(".tip");
  const draw = (animate) => {
    const W = box.clientWidth, phone = W < 560, H = phone ? phoneHeight : height;
    const L = phone ? 44 : 56, R = 12, T = 14, B = 30;
    const all = series.flatMap((s) => s.values).filter((v) => v != null);
    let lo = Math.min(...all), hi = Math.max(...all);
    const pad = (hi - lo) * 0.14 || 0.01; lo = zero ? 0 : lo - pad; hi += pad;
    const ticks = niceTicks(lo, hi, phone ? 3 : 4);
    const n = labels.length;
    const x = (i) => L + (n < 2 ? (W - L - R) / 2 : (i * (W - L - R)) / (n - 1));
    const y = (v) => T + ((hi - v) * (H - T - B)) / (hi - lo);
    const room = 78 / ((W - L - R) / Math.max(1, n - 1));   // steps a label needs, so two never touch
    const every = Math.max(1, Math.ceil(n / (phone ? 3 : 8)), Math.ceil(room));
    const xt = labels.map((_, i) => i).filter((i) => i % every === 0 || i === n - 1)
      .filter((i, j, a) => j === a.length - 1 || a[a.length - 1] - i >= room);
    // a missing value breaks the line
    const path = (s) => s.values.map((v, i) => (v == null ? "" : `${i && s.values[i - 1] != null ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`)).join("");
    box.querySelector("svg")?.remove();
    box.insertAdjacentHTML("afterbegin", `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" aria-hidden="true">
      ${ticks.map((v) => `<line class="grid" x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}"/><text x="${L - 10}" y="${y(v) + 4}" text-anchor="end">${yfmt(v, phone)}</text>`).join("")}
      ${xt.map((i) => `<text x="${x(i)}" y="${H - 8}" text-anchor="${i === 0 ? "start" : i === n - 1 ? "end" : "middle"}">${esc(labels[i])}</text>`).join("")}
      <line class="cross" y1="${T}" y2="${H - B}" x1="0" x2="0"/>
      <g class="lines${animate ? "" : " drawn done"}">${series.map((s, j) => `<path class="ln ${s.cls}" style="--d:${j * 0.15}s" pathLength="1" d="${path(s)}"/>`).join("")}</g>
      <g class="pts">${series.map((s) => s.values.map((v, i) => v == null ? "" : `<circle class="pt ${s.cls}" cx="${x(i).toFixed(1)}" cy="${y(v).toFixed(1)}" r="${s.values[i - 1] == null && s.values[i + 1] == null ? 5 : 3}"/>`).join("")).join("")}</g>
      <g class="hot">${series.map((s) => `<circle class="${s.cls}" r="5"/>`).join("")}</g>
      <rect class="hit" x="${L}" y="0" width="${W - L - R}" height="${H}"/></svg>`);
    const svg = box.querySelector("svg");
    const show = (e) => {
      const r = svg.getBoundingClientRect();
      const i = Math.max(0, Math.min(n - 1, Math.round(((e.clientX - r.left - L) / (W - L - R)) * (n - 1))));
      svg.classList.add("on");
      const c = svg.querySelector(".cross"); c.setAttribute("x1", x(i)); c.setAttribute("x2", x(i));
      svg.querySelectorAll(".hot circle").forEach((h, j) => { h.setAttribute("cx", x(i)); const v = series[j].values[i]; h.style.display = v == null ? "none" : ""; if (v != null) h.setAttribute("cy", y(v)); });
      tipAt(box, tip, x(i), W, `<p class="lbl">${esc(tipLabel(labels[i]))}</p>` +
        series.map((s) => `<span><i class="${s.cls}"></i>${esc(s.name)}<b class="num">${s.values[i] == null ? "–" : fmt(s.values[i])}</b></span>`).join(""));
    };
    svg.addEventListener("pointermove", show);
    svg.addEventListener("pointerdown", show);
    svg.addEventListener("pointerleave", () => { svg.classList.remove("on"); tip.hidden = true; });
  };
  responsive(box, draw);
  reveal([box], () => requestAnimationFrame(() => {
    const g = box.querySelector(".lines");
    g.classList.add("drawn");
    setTimeout(() => g.classList.add("done"), reduce ? 0 : 2200);
  }));
}

// ---- grouped bars over categories: {labels, series:[{name, cls, values}], domain:[lo,hi], fmt} ----
export function barChart(box, { labels, series, domain, fmt, tipLabel = (l) => l }) {
  const tip = box.querySelector(".tip");
  const draw = (animate) => {
    const W = box.clientWidth, phone = W < 560, H = phone ? 240 : 300;
    const L = phone ? 44 : 56, R = 8, T = 14, B = 30;
    const [lo, hi] = domain, ticks = niceTicks(lo, hi, phone ? 3 : 4);
    const y = (v) => T + ((hi - Math.max(lo, Math.min(hi, v))) * (H - T - B)) / (hi - lo);
    const band = (W - L - R) / labels.length, inner = Math.min(band * 0.62, 84), bw = (inner - 2 * (series.length - 1)) / series.length;
    const gx = (i) => L + band * i + (band - inner) / 2;
    box.querySelector("svg")?.remove();
    box.insertAdjacentHTML("afterbegin", `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" aria-hidden="true">
      ${ticks.map((v) => `<line class="grid" x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}"/><text x="${L - 10}" y="${y(v) + 4}" text-anchor="end">${v.toFixed(2)}</text>`).join("")}
      ${labels.map((l, i) => `<text x="${gx(i) + inner / 2}" y="${H - 8}" text-anchor="middle">${esc(l)}</text>`).join("")}
      <g class="bars${animate ? "" : " grown"}">${labels.map((_, i) => series.map((s, j) => {
        const top = y(s.values[i]), h = H - B - top;
        return `<path class="bar ${s.cls}" style="--d:${(i * series.length + j) * 50}ms" d="M${gx(i) + j * (bw + 2)},${H - B}v${-(h - 3)}q0,-3 3,-3h${bw - 6}q3,0 3,3v${h - 3}z"/>`;
      }).join("")).join("")}</g>
      <line class="base" x1="${L}" x2="${W - R}" y1="${H - B}" y2="${H - B}"/>
      ${labels.map((_, i) => `<rect class="hit" data-i="${i}" x="${L + band * i}" y="0" width="${band}" height="${H - B}"/>`).join("")}</svg>`);
    const svg = box.querySelector("svg");
    const show = (e) => {
      const h = e.target.closest(".hit");
      if (!h) return;
      const i = +h.dataset.i;
      svg.querySelectorAll(".hit").forEach((r) => r.classList.toggle("on", r === h));
      tipAt(box, tip, gx(i) + inner / 2, W, `<p class="lbl">${esc(tipLabel(labels[i]))}</p>` +
        series.map((s) => `<span><i class="${s.cls}"></i>${esc(s.name)}<b class="num">${fmt(s.values[i])}</b></span>`).join(""));
    };
    svg.addEventListener("pointermove", show);
    svg.addEventListener("pointerdown", show);
    svg.addEventListener("pointerleave", () => { svg.querySelectorAll(".hit").forEach((r) => r.classList.remove("on")); tip.hidden = true; });
  };
  responsive(box, draw);
  reveal([box], () => requestAnimationFrame(() => box.querySelector(".bars").classList.add("grown")));
}

// ---- calibration: one square panel per outcome, the diagonal dashed, each source a line of points ----
export function calibration(box, { panels, series }) {
  const S = 220, P = 30;
  const xy = (v) => P + v * (S - P - 8) / 0.9;
  const yy = (v) => S - P - v * (S - P - 8) / 0.9;
  box.innerHTML = panels.map(({ title, data }) => {
    const grid = [0, .3, .6, .9].map((v) => `<line class="grid" x1="${P}" x2="${S - 8}" y1="${yy(v)}" y2="${yy(v)}"/>
      <text x="${P - 6}" y="${yy(v) + 4}" text-anchor="end">${Math.round(v * 100)}</text><text x="${xy(v)}" y="${S - 10}" text-anchor="middle">${Math.round(v * 100)}</text>`).join("");
    const lines = series.map((s) => {
      const pts = data[s.key] || [];
      return `<path class="ln ${s.cls}" pathLength="1" d="${pts.map(([p, a], i) => `${i ? "L" : "M"}${xy(p).toFixed(1)},${yy(a).toFixed(1)}`).join("")}"/>` +
        pts.map(([p, a, n]) => `<circle class="pt ${s.cls}" cx="${xy(p).toFixed(1)}" cy="${yy(a).toFixed(1)}" r="4"><title>${s.name}: predicted ${Math.round(p * 100)}%, happened ${Math.round(a * 100)}% (${n} matches)</title></circle>`).join("");
    }).join("");
    return `<figure class="cal"><figcaption class="lbl">${esc(title)}</figcaption>
      <svg viewBox="0 0 ${S} ${S}" role="img" aria-label="${esc(title)}: predicted against actual rates">${grid}
      <line class="diag" x1="${xy(0)}" y1="${yy(0)}" x2="${xy(0.9)}" y2="${yy(0.9)}"/><g class="lines">${lines}</g></svg></figure>`;
  }).join("");
  reveal([box], () => requestAnimationFrame(() => box.querySelectorAll(".lines").forEach((g) => g.classList.add("drawn"))));
}
