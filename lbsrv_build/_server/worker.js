export { RoomDurableObject } from "../../relay/room.js";
import { pickHint, normalizeHint, HINT_LABELS } from "../../functions/_lib/region.js";

export default {
  async fetch(request, env) {
    const url = new URL(request.url);

    if (url.pathname === "/region") {
      const cf = request.cf || {};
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

    if (url.pathname === "/ws") {
      const room = url.searchParams.get("room") || "";
      if (!/^\d{4}$/.test(room)) {
        return new Response("invalid room", { status: 400 });
      }
      if (!env.ROOMS) {
        return new Response("rooms binding missing", { status: 500 });
      }
      const cf = request.cf || {};
      const role = url.searchParams.get("role") === "host" ? "host" : "guest";
      const requested = normalizeHint(url.searchParams.get("hint"));
      const autoHint = pickHint(cf);
      const hint = role === "host" ? (requested || autoHint) : "";
      const inner = new URL(request.url);
      if (hint) inner.searchParams.set("hint", hint);
      inner.searchParams.set("autoHint", autoHint);
      inner.searchParams.set("colo", cf.colo || "");
      inner.searchParams.set("country", cf.country || "");
      inner.searchParams.set("label", HINT_LABELS[hint || autoHint] || "");
      const id = env.ROOMS.idFromName(room);
      const stub = hint ? env.ROOMS.get(id, { locationHint: hint }) : env.ROOMS.get(id);
      return stub.fetch(new Request(inner.toString(), request));
    }

    if (env.ASSETS) return env.ASSETS.fetch(request);
    return new Response("not found", { status: 404 });
  },
};
