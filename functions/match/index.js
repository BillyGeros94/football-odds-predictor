// /match/?m=<date>-<home>-<away>: the match and the model's chances in the link preview.
import { bookmakers, data, leagueName, share, slug, when, withPreview } from "../_lib/share.js";

export async function onRequestGet(context) {
  const want = new URL(context.request.url).searchParams.get("m") || "";
  if (!/^\d{4}-\d{2}-\d{2}-[a-z0-9-]{1,120}$/.test(want)) return context.next();
  const M = await data(context, "matches");
  const m = (M?.matches || []).find((x) => `${x.date}-${slug(x.home)}-${slug(x.away)}` === want);
  if (!m || !Array.isArray(m.p) || m.p.length !== 3) return context.next();

  const [h, d, a] = m.p.map(share);
  const market = bookmakers(m.odds);
  const marketText = market ? ` The bookmakers: ${market.map(share).join("%, ")}%.` : "";
  return withPreview(context, {
    title: `${m.home} v ${m.away} · ${h}% · ${d}% · ${a}%`,
    description: `${leagueName(m.league)}, ${when(m)}. The model: ${m.home} ${h}%, draw ${d}%, ${m.away} ${a}%.${marketText}`,
    image: "/assets/share/match.png",
    alt: `${m.home} v ${m.away}: home win, draw or away win`,
  });
}
