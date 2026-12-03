/**
 * 土豆特工房间中继：一个 Durable Object 对应一个 4 位房号。
 * 只转发 WebSocket 消息，游戏逻辑仍由房主客户端权威模拟。
 * 房主断开时，若还有其他玩家，将房主身份交给下一位，房间号保持有效。
 */
export class RoomDurableObject {
  constructor(ctx, env) {
    this.ctx = ctx;
    this.env = env;
  }

  attachment(ws) {
    try {
      return ws.deserializeAttachment() || {};
    } catch (e) {
      return {};
    }
  }

  isHostSock(ws) {
    const tags = this.ctx.getTags(ws) || [];
    const att = this.attachment(ws);
    return tags.includes("host") || att.role === "host";
  }

  liveSockets() {
    return this.ctx.getWebSockets().filter((ws) => ws.readyState === 1 || ws.readyState === 0);
  }

  listHosts() {
    return this.liveSockets().filter((ws) => this.isHostSock(ws));
  }

  listGuests() {
    return this.liveSockets().filter((ws) => !this.isHostSock(ws));
  }

  peerIdOf(ws) {
    const tags = this.ctx.getTags(ws) || [];
    const idTag = tags.find((t) => t.startsWith("id:"));
    if (idTag) return idTag.slice(3);
    const att = this.attachment(ws);
    return att.peerId || "";
  }

  async fetch(request) {
    const url = new URL(request.url);
    if (request.headers.get("Upgrade") !== "websocket") {
      return new Response("Expected WebSocket", { status: 426 });
    }
    const room = String(url.searchParams.get("room") || "");
    const role = url.searchParams.get("role") === "host" ? "host" : "guest";
    if (!/^\d{4}$/.test(room)) {
      return new Response("invalid room", { status: 400 });
    }

    const pair = new WebSocketPair();
    const [client, server] = Object.values(pair);
    const live = this.liveSockets();
    const hosts = this.listHosts();

    const hint = url.searchParams.get("hint") || "";
    const colo = url.searchParams.get("colo") || "";
    const country = url.searchParams.get("country") || "";
    const label = url.searchParams.get("label") || "";
    const autoHint = url.searchParams.get("autoHint") || "";
    const regionInfo = { hint: hint || autoHint, colo, country, label };

    if (role === "host") {
      if (hosts.length > 0) {
        server.accept();
        this.safeSend(server, { type: "_sys", event: "error", code: "room_taken" });
        server.close(4003, "room_taken");
        return new Response(null, { status: 101, webSocket: client });
      }
      this.ctx.acceptWebSocket(server, ["host", hint ? `hint:${hint}` : "hint:auto"]);
      try { server.serializeAttachment({ role: "host" }); } catch (e) {}
      this.safeSend(server, { type: "_sys", event: "created", room, ...regionInfo });
      return new Response(null, { status: 101, webSocket: client });
    }

    if (hosts.length === 0) {
      server.accept();
      this.safeSend(server, { type: "_sys", event: "error", code: "room_not_found" });
      server.close(4001, "room_not_found");
      return new Response(null, { status: 101, webSocket: client });
    }
    if (live.length >= 4) {
      server.accept();
      this.safeSend(server, { type: "_sys", event: "error", code: "room_full" });
      server.close(4002, "room_full");
      return new Response(null, { status: 101, webSocket: client });
    }

    const peerId = crypto.randomUUID();
    const hostHint = (this.ctx.getTags(hosts[0]) || []).find((x) => x.startsWith("hint:"));
    const liveHint = (hostHint && hostHint.slice(5)) || hint || autoHint;
    this.ctx.acceptWebSocket(server, ["guest", `id:${peerId}`]);
    try { server.serializeAttachment({ role: "guest", peerId, joinedAt: Date.now() }); } catch (e) {}
    this.safeSend(server, {
      type: "_sys",
      event: "joined",
      room,
      peerId,
      hint: liveHint,
      colo,
      country,
      label,
    });
    for (const h of this.listHosts()) {
      this.safeSend(h, { type: "_sys", event: "peer-join", peerId });
    }
    return new Response(null, { status: 101, webSocket: client });
  }

  safeSend(ws, obj) {
    try {
      ws.send(JSON.stringify(obj));
    } catch (e) {}
  }

  async webSocketMessage(ws, message) {
    let text = message;
    if (typeof text !== "string") {
      try {
        text = new TextDecoder().decode(message);
      } catch (e) {
        return;
      }
    }
    let msg;
    try {
      msg = JSON.parse(text);
    } catch (e) {
      return;
    }
    const isHost = this.isHostSock(ws);

    if (msg && msg.type === "_ping") {
      this.safeSend(ws, { type: "_pong", t: msg.t || 0 });
      return;
    }

    if (isHost) {
      if (msg && (msg.type === "_resign" || msg.type === "_host_leave")) {
        this.promoteFrom(ws);
        try { ws.close(4000, "resigned"); } catch (e) {}
        return;
      }
      if (msg && msg.type === "_kick" && msg.to) {
        for (const g of this.ctx.getWebSockets(`id:${msg.to}`)) {
          try {
            g.close(4005, "kicked");
          } catch (e) {}
        }
        return;
      }
      const payload = msg && Object.prototype.hasOwnProperty.call(msg, "data") ? msg.data : msg;
      if (msg && msg.to) {
        for (const g of this.ctx.getWebSockets(`id:${msg.to}`)) {
          this.safeSend(g, { type: "_data", data: payload });
        }
      } else {
        for (const g of this.listGuests()) {
          this.safeSend(g, { type: "_data", data: payload });
        }
      }
      return;
    }

    const peerId = this.peerIdOf(ws);
    for (const h of this.listHosts()) {
      this.safeSend(h, { type: "_data", peerId, data: msg });
    }
  }


  promoteFrom(ws) {
    const otherHosts = this.listHosts().filter((h) => h !== ws);
    if (otherHosts.length > 0) return false;
    const guests = this.listGuests().filter((g) => g !== ws);
    if (guests.length === 0) return false;
    guests.sort((a, b) => (this.attachment(a).joinedAt || 0) - (this.attachment(b).joinedAt || 0));
    const next = guests[0];
    const peerId = this.peerIdOf(next);
    try { next.serializeAttachment({ role: "host", peerId }); } catch (e) {}
    this.safeSend(next, { type: "_sys", event: "promoted", peerId });
    for (const g of guests) {
      if (g !== next) this.safeSend(g, { type: "_sys", event: "host_migrated", peerId });
    }
    return true;
  }

  async webSocketClose(ws) {
    this.notifyDisconnect(ws);
  }

  async webSocketError(ws) {
    this.notifyDisconnect(ws);
  }

  notifyDisconnect(ws) {
    let tags = [];
    try { tags = this.ctx.getTags(ws) || []; } catch (e) {}
    const att = this.attachment(ws);
    const wasHost = tags.includes("host") || att.role === "host";
    const remainingHosts = this.listHosts().filter((h) => h !== ws);
    if (wasHost || remainingHosts.length === 0) {
      this.promoteFrom(ws);
      return;
    }
    const peerId = this.peerIdOf(ws) || (tags.find((t) => t && t.startsWith("id:")) || "").slice(3);
    if (!peerId) return;
    for (const h of remainingHosts) {
      this.safeSend(h, { type: "_sys", event: "peer-leave", peerId });
    }
  }
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const room = url.searchParams.get("room") || url.pathname.split("/").pop();
    if (!/^\d{4}$/.test(room || "")) {
      return new Response("ok", { status: 200 });
    }
    const id = env.ROOMS.idFromName(room);
    const stub = env.ROOMS.get(id);
    return stub.fetch(request);
  },
};
