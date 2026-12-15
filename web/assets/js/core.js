// Shared by every page: the theme button, the top bar's hairline, things that rise into view, numbers that count up,
// UK times, crests, and loading the data files (written every hour by the GitHub workflow).

export const UK = "Europe/London";
export const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;

export const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
export const slug = (s) => String(s).toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");

// ---- data ----
export async function load(name) {
  const r = await fetch(`/data/${name}.json`, { cache: "no-cache" });
  if (!r.ok) throw new Error(`${name}: ${r.status}`);
  return r.json();
}

// ---- theme: device (no setting), then dark, then light ----
const MODES = ["system", "dark", "light"];
export function themeButton() {
  const b = document.querySelector(".theme");
  if (!b) return;
  const show = (m) => { b.dataset.mode = m; b.setAttribute("aria-label", `Theme: ${m === "system" ? "as the device" : m}. Change`); };
  show(localStorage.getItem("theme") || "system");
  b.addEventListener("click", () => {
    const next = MODES[(MODES.indexOf(b.dataset.mode) + 1) % MODES.length];
    if (next === "system") { localStorage.removeItem("theme"); delete document.documentElement.dataset.theme; }
    else { localStorage.setItem("theme", next); document.documentElement.dataset.theme = next; }
    show(next);
  });
}

// ---- the top bar gains its hairline once the page has scrolled ----
export function topBar() {
  const bar = document.querySelector(".top");
  if (!bar) return;
  const on = () => bar.classList.toggle("scrolled", scrollY > 4);
  addEventListener("scroll", on, { passive: true });
  on();
}

// ---- rise into view, in order; run(el) fires once when it arrives ----
let io;
export function reveal(els, run) {
  io ??= new IntersectionObserver((entries) => {
    let n = 0;
    for (const e of entries) {
      if (!e.isIntersecting) continue;
      const el = e.target;
      io.unobserve(el);
      const delay = reduce ? 0 : Math.min(n++, 8) * 55;
      setTimeout(() => { el.classList.add("in"); el._run?.(el); }, delay);
    }
  }, { rootMargin: "0px 0px -6% 0px" });
  for (const el of els) {
    if (run) el._run = run;
    if (reduce) { el.classList.add("in"); run?.(el); continue; }
    io.observe(el);
  }
}

// ---- a number counting up to its value (percentages, scores, ratings) ----
export function countUp(el, to, { ms = 800, fmt = (v) => Math.round(v) } = {}) {
  if (reduce) { el.textContent = fmt(to); return; }
  const t0 = performance.now();
  const step = (t) => {
    const k = Math.min(1, (t - t0) / ms), e = 1 - Math.pow(1 - k, 3);
    el.textContent = fmt(to * e);
    if (k < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}

// ---- time, always UK ----
const hm = new Intl.DateTimeFormat("en-GB", { timeZone: UK, hour: "2-digit", minute: "2-digit" });
const dayName = new Intl.DateTimeFormat("en-GB", { timeZone: UK, weekday: "long", day: "numeric", month: "long" });
const dayShort = new Intl.DateTimeFormat("en-GB", { timeZone: UK, weekday: "short", day: "numeric", month: "short" });
export const time = (d) => hm.format(d);
export const dayLong = (d) => dayName.format(d);
export const dayAbbr = (d) => dayShort.format(d);

// countdown to kick-off, or where the match is; "soon" under three hours (v2's status())
export function status(kick, now = Date.now()) {
  if (!kick) return ["", ""];
  const mins = Math.round((kick - now) / 60000);
  if (mins > 0) {
    const d = Math.floor(mins / 1440), h = Math.floor((mins % 1440) / 60), m = mins % 60;
    return [d ? `in ${d}d ${h}h` : h ? `in ${h}h ${m}m` : `in ${m}m`, mins < 180 ? "soon" : ""];
  }
  return now < kick + 115 * 60000 ? ["Playing now", "live"] : ["Awaiting result", ""];
}

// ---- crests: grey, in colour on hover; an empty ring when a club has none ----
export function crest(crests, team, px) {
  const url = crests?.[team];
  const size = px ? ` style="width:${px}px;height:${px}px"` : "";
  return url ? `<img class="crest" src="${esc(url)}/tiny" alt="" width="44" height="44" loading="lazy" decoding="async"${size}>`
             : `<span class="cr0"${size}></span>`;
}

// a title whose closing full stop is green and pops in last
export const dot = (s) => (s.endsWith(".") ? `${esc(s.slice(0, -1))}<i class="dot">.</i>` : esc(s));

// ---- the footer's dates: the latest result and the latest season simulation (data/meta.json) ----
const footDay = new Intl.DateTimeFormat("en-GB", { timeZone: UK, weekday: "short", day: "2-digit", month: "short", year: "numeric" });
async function freshness() {
  const slot = document.querySelector(".foot .fresh");
  if (!slot) return;
  try {
    const m = await load("meta");
    const parts = [];
    if (m.results_to) parts.push(`Results to ${footDay.format(new Date(m.results_to + "T12:00:00Z"))}`);
    if (m.simulated_at) parts.push(`Season simulation ${footDay.format(new Date(m.simulated_at))}`);
    slot.textContent = parts.map((p) => p.replace(/,/g, "") + " · ").join("");
  } catch { /* the footer simply goes without dates */ }
}

export function boot() { themeButton(); topBar(); freshness(); }
