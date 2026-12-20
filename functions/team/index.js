// /team/?team=<slug>: the club's name and live numbers in the link preview.
import { data, exists, leagueName, share, when, withPreview } from "../_lib/share.js";

// The chance named in the title: the first one worth mentioning, in this order.
const HEADLINE = { E0: ["Title", "Top 4", "Down"], E1: ["Title", "Top 2", "Play-offs", "Down"] };

export async function onRequestGet(context) {
  const want = new URL(context.request.url).searchParams.get("team") || "";
  if (!/^[a-z0-9-]{1,60}$/.test(want)) return context.next();
  const [team, matches] = await Promise.all([data(context, `team/${want}`), data(context, "matches")]);
  if (!team?.team) return context.next();

  const name = team.team;
  const series = team.chances?.series || {};
  const latest = (key) => (series[key]?.length ? series[key].at(-1) : null);
  const parts = [name];
  for (const key of HEADLINE[team.league] || []) {
    const p = latest(key);
    if (p != null && p >= 0.05) { parts.push(`${key} ${share(p)}%`); break; }
  }
  if (Number.isFinite(team.elo)) parts.push(`Rating ${Math.round(team.elo)}`);

  // a match already under way stays in the list until its result is in, so only those still to start count
  const now = Date.now(), today = new Date(now).toISOString().slice(0, 10);
  const next = (matches?.matches || [])
    .filter((m) => (m.home === name || m.away === name) && (m.kickoff ? Date.parse(m.kickoff) > now : m.date >= today))
    .sort((a, b) => a.date.localeCompare(b.date) || (a.kickoff || "").localeCompare(b.kickoff || ""))[0];
  let nextText = "";
  if (next) {
    const home = next.home === name;
    const p = home ? next.p?.[0] : next.p?.[2];
    nextText = ` Next: ${home ? "v" : "at"} ${home ? next.away : next.home}, ${when(next)}` +
      (Number.isFinite(p) ? `, ${share(p)}% to win.` : ".");
  }

  const card = `/assets/share/team/${want}.png`;
  return withPreview(context, {
    title: parts.join(" · "),
    description: `${leagueName(team.league)}.${nextText} Its rating and results since 1993/94, its last ten and how its season chances have moved.`,
    image: (await exists(context, card)) ? card : "/assets/share/team.png",
    alt: `${name}: ${leagueName(team.league)}, and its divisions season by season since 1993/94`,
  });
}

