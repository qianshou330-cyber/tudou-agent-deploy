import { pickHint, HINT_LABELS } from "./_lib/region.js";

export async function onRequest(context) {
  const cf = context.request.cf || {};
  const hint = pickHint(cf);
  const body = {
    hint,
    label: HINT_LABELS[hint] || hint,
    country: cf.country || "",
    continent: cf.continent || "",
    colo: cf.colo || "",
    city: cf.city || "",
    hints: HINT_LABELS,
  };
  return new Response(JSON.stringify(body), {
    status: 200,
    headers: {
      "content-type": "application/json; charset=utf-8",
      "cache-control": "no-store",
    },
  });
}
