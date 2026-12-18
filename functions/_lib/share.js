// Link previews for the team and match pages. Their HTML is one page for every club and
// every match, filled in by JavaScript, which link previews never run. These helpers put the
// club's or the match's own title, description and image into the page before it is sent.

export const SITE = "Football odds";
const UK = "Europe/London";
const LEAGUES = { E0: "Premier League", E1: "Championship" };

// The site's own slug (web/assets/js/core.js).
export const slug = (s) => String(s).toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");

// As on the Table page: "<1" and ">99" rather than 0 and 100.
export const share = (x) => (x <= 0 ? "0" : x < 0.005 ? "<1" : x > 0.995 ? ">99" : `${Math.round(x * 100)}`);

export const leagueName = (code) => LEAGUES[code] || "";

export function when(m) {
  if (m.kickoff) {
    const k = new Date(m.kickoff);
    const day = new Intl.DateTimeFormat("en-GB", { timeZone: UK, weekday: "short", day: "numeric", month: "short" }).format(k);
    const time = new Intl.DateTimeFormat("en-GB", { timeZone: UK, hour: "2-digit", minute: "2-digit" }).format(k);
    return `${day}, ${time} UK time`;
  }
  const day = new Date(`${m.date}T12:00:00Z`).toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short", timeZone: "UTC" });
  return `${day}, time to be confirmed`;
}

// Bookmakers' chances with the margin taken out (web/assets/js/match.js), or null.
export function bookmakers(odds) {
  if (!odds || odds.length !== 3 || odds.some((o) => !o || o <= 1)) return null;
  const inv = odds.map((o) => 1 / o), s = inv.reduce((a, b) => a + b, 0);
  return inv.map((x) => x / s);
}

// One of the site's data files, or null when it is missing or unreadable.
export async function data(context, path) {
  try {
    const res = await context.env.ASSETS.fetch(new URL(`/data/${path}.json`, context.request.url));
    return res.ok ? await res.json() : null;
  } catch {
    return null;
  }
}

export async function exists(context, path) {
  try {
    const res = await context.env.ASSETS.fetch(new URL(path, context.request.url), { method: "HEAD" });
    return res.ok;
  } catch {
    return false;
  }
}

// The page as Pages would serve it, with its title and preview tags replaced.
export async function withPreview(context, { title, description, image, alt }) {
  const page = await context.next();
  const type = page.headers.get("content-type") || "";
  if (!page.ok || !type.includes("text/html")) return page;
  const url = new URL(context.request.url);
  const abs = (p) => new URL(p, url.origin).href;
  const set = (value) => ({ element(el) { el.setAttribute("content", value); } });
  return new HTMLRewriter()
    .on("title", { element(el) { el.setInnerContent(`${SITE} · ${title}`); } })
    .on('meta[name="description"]', set(description))
    .on('meta[property="og:title"]', set(title))
    .on('meta[property="og:description"]', set(description))
    .on('meta[property="og:url"]', set(url.href))
    .on('meta[property="og:image"]', set(abs(image)))
    .on('meta[property="og:image:alt"]', set(alt))
    .on('meta[name="twitter:title"]', set(title))
    .on('meta[name="twitter:description"]', set(description))
    .on('meta[name="twitter:image"]', set(abs(image)))
    .transform(page);
}
