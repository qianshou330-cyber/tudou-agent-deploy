import { pickHint, normalizeHint, HINT_LABELS } from "./_lib/region.js";

export async function onRequest(context) {
  const url = new URL(context.request.url);
  const room = url.searchParams.get("room") || "";
  if (!/^\d{4}$/.test(room)) {
    return new Response("invalid room", { status: 400 });
  }
  if (!context.env.ROOMS) {
    return new Response("rooms binding missing", { status: 500 });
  }

  const cf = context.request.cf || {};
  const role = url.searchParams.get("role") === "host" ? "host" : "guest";
  const requested = normalizeHint(url.searchParams.get("hint"));
  const autoHint = pickHint(cf);
  const hint = role === "host" ? (requested || autoHint) : "";

  const inner = new URL(context.request.url);
  if (hint) inner.searchParams.set("hint", hint);
  inner.searchParams.set("autoHint", autoHint);
  inner.searchParams.set("colo", cf.colo || "");
  inner.searchParams.set("country", cf.country || "");
  inner.searchParams.set("label", HINT_LABELS[hint || autoHint] || "");

  const id = context.env.ROOMS.idFromName(room);
  const stub = hint
    ? context.env.ROOMS.get(id, { locationHint: hint })
    : context.env.ROOMS.get(id);
  return stub.fetch(new Request(inner.toString(), context.request));
}
