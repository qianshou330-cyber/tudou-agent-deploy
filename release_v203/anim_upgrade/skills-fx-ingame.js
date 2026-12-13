/* SkillsGameFX — port of rig_demo/v2/skills-fx.js + skills.html drawEffects
 * mobile-portrait scale. Used by anim_upgrade (formal in-game port).
 * Afterimages are player-only. All lists stay within FX_CAPS.
 */
(function (G) {
  'use strict';
  const TAU = Math.PI * 2;
  const INK = '#120605';
  // Naive 66/384 is too small on a 390px-wide phone. Boost so FX read clearly.
  const UNIT = (66 * 2.15) / 384; // ~0.37
  function u(n, min) { const v = n * UNIT; return min != null ? Math.max(min, v) : v; }

  function clamp01(t) { return t < 0 ? 0 : t > 1 ? 1 : t; }
  function ink(ctx, w) {
    ctx.strokeStyle = INK; ctx.lineWidth = w; ctx.lineCap = 'round'; ctx.lineJoin = 'round';
  }
  function star(c, x, y, r1, r2, n, rot, fill, lw) {
    c.beginPath();
    for (let i = 0; i < n * 2; i++) {
      const a = rot + i * Math.PI / n, r = i % 2 ? r2 : r1 * (0.85 + 0.3 * ((i * 37) % 7) / 7);
      c.lineTo(x + Math.cos(a) * r, y + Math.sin(a) * r);
    }
    c.closePath(); c.fillStyle = fill; c.fill();
    c.strokeStyle = INK; c.lineWidth = lw; c.lineJoin = 'round'; c.stroke();
  }
  function irregularCircle(c, x, y, r, n, seed) {
    c.beginPath();
    for (let i = 0; i <= n; i++) {
      const a = i / n * TAU;
      const k = 1 + 0.045 * Math.sin(a * 5 + seed * 3) + 0.02 * Math.sin(a * 9 + seed);
      const px = x + Math.cos(a) * r * k, py = y + Math.sin(a) * r * k;
      if (i === 0) c.moveTo(px, py); else c.lineTo(px, py);
    }
    c.closePath();
  }

  const MAX_EV = 24; // local cap, plus FX_CAPS for ghosts/shells/particles

  const api = {
    events: [],
    label: '',
    _aiAcc: 0,
    _dashing: false,

    reset() {
      this.events = [];
      this.label = '';
      this._aiAcc = 0;
      this._dashing = false;
    },

    push(ev) {
      ev.t = ev.t || 0;
      this.events.push(ev);
      while (this.events.length > MAX_EV) this.events.shift();
    },

    onShot(x, y, angle) {
      this.push({ type: 'shot', t: 0, x, y, angle: angle || 0 });
    },
    onSlash(x, y, angle, range, which) {
      this.push({ type: 'slash', t: 0, x, y, angle: angle || 0, range: range || 70, which: which || 0, ready: 0 });
    },
    onShockwave(x, y) {
      this.push({ type: 'shockwave', t: 0, x, y });
      this.push({ type: 'burst', t: 0, x, y });
    },
    onChargeMote(x, y, ang) {
      this.push({ type: 'mote', t: 0, x, y, ang, life: 0.45 });
    },
    onHit(x, y, text, color) {
      this.push({ type: 'hit', t: 0, x, y, text: text || '12', color: color || '#ff5a5a' });
    },
    onUltBurst(x, y) {
      this.push({ type: 'ultburst', t: 0, x, y });
    },

    onDashStart(game) {
      this._dashing = true;
      this._aiAcc = 0;
      if (game && game.player) this.onShockwave(game.player.x, game.player.y + 18);
    },

    update(dt, game) {
      if (!game) return;
      for (const ev of this.events) ev.t += dt;
      this.events = this.events.filter(ev => ev.t < 0.85);

      const p = game.player;
      const dashing = p && (p.dashTime || 0) > 0;
      if (dashing) {
        if (!this._dashing) this.onDashStart(game);
        this._aiAcc += dt;
        // denser than the original 0.75-random cyan ghosts; player only
        if (this._aiAcc >= 0.038) {
          this._aiAcc = 0;
          const _push = (G.AnimUpgrade && G.AnimUpgrade.ctx && G.AnimUpgrade.ctx.pushFx);
          const ghosts = game.dashGhosts;
          const item = {
            x: p.x, y: p.y, facing: p.facing || 1,
            charId: game.char && game.char.id,
            life: 0.30, maxLife: 0.30, gold: true, player: true
          };
          if (_push) _push('dashGhosts', item);
          else if (ghosts) {
            while (ghosts.length >= 10) ghosts.shift();
            ghosts.push(item);
          }
        }
      } else {
        this._dashing = false;
      }

      // ult lift / halo driven by 叶川之怒 or demo flag
      if (p) {
        if ((game.wrathVfxTimer || 0) > 0 || game._demoUlt) {
          p.ultLift = 1;
          if (game._demoUlt && !game._demoUltBurst) {
            game._demoUltBurst = true;
            this.onUltBurst(p.x, p.y);
          }
        } else {
          p.ultLift = Math.max(0, (p.ultLift || 0) - dt * 2.4);
        }
      }
    },

    drawWorld(ctx, game) {
      if (!game) return;
      ctx.save();
      try {
      const evs = this.events;
      for (const ev of evs) {
        if (ev.type === 'shot') this.drawShot(ctx, ev);
        else if (ev.type === 'slash') this.drawSlash(ctx, ev);
        else if (ev.type === 'shockwave') this.drawShockwave(ctx, ev);
        else if (ev.type === 'burst') this.drawBurst(ctx, ev);
        else if (ev.type === 'mote') this.drawMote(ctx, ev);
        else if (ev.type === 'hit') this.drawHitNum(ctx, ev);
        else if (ev.type === 'ultburst') this.drawUltBurst(ctx, ev);
        else if (ev.type === 'dust') this.drawDust(ctx, ev);
      }
      const p = game.player;
      if (p && ((p.dashTime || 0) > 0)) this.drawSpeedLines(ctx, p);
      if (p && ((p.ultLift || 0) > 0.05 || game._demoUlt || (game.wrathVfxTimer || 0) > 0)) {
        this.drawHalo(ctx, p, game);
      }
      if (p && (p.chargeP || 0) > 0.05) this.drawChargeGlow(ctx, p);
      } finally { ctx.restore(); } // [AUDITFIX] REND-14
    },

    drawShot(ctx, ev) {
      const ang = ev.angle, ux = Math.cos(ang), uy = Math.sin(ang);
      const mzX = ev.x, mzY = ev.y;
      if (ev.t < 0.09) {
        const r = u(52, 26) + 6 * ((ev.t * 1000 | 0) % 3);
        star(ctx, mzX + ux * r * 0.35, mzY + uy * r * 0.35, r, r * 0.42, 7, ang + ev.t * 20, '#ffd23f', u(5, 2.4));
        star(ctx, mzX + ux * r * 0.35, mzY + uy * r * 0.35, r * 0.5, r * 0.22, 6, ang + 0.4, '#fff7d1', 0.5);
      }
      if (ev.t < 0.22) {
        const d0 = ev.t * u(2600, 520);
        const d1 = Math.max(0, d0 - u(150, 36));
        ctx.lineCap = 'round';
        ctx.strokeStyle = INK; ctx.lineWidth = u(14, 5);
        ctx.beginPath(); ctx.moveTo(mzX + ux * d1, mzY + uy * d1); ctx.lineTo(mzX + ux * d0, mzY + uy * d0); ctx.stroke();
        ctx.strokeStyle = '#ffe58a'; ctx.lineWidth = u(7, 2.6); ctx.stroke();
      }
      // casing (also goes through game.shells via hook; this is the demo-style oversized shell)
      const tt = ev.t;
      const cx = ev.x - Math.cos(ang + 1.2) * u(260, 70) * tt;
      const cy = ev.y - u(520, 90) * tt + u(1600, 280) * tt * tt;
      if (tt < 0.7 && !(G.__vfx1 && G.__vfx1.on)) { // [VFX1] 弹壳改由 VFX1 统一画
        ctx.save(); ctx.translate(cx, cy); ctx.rotate(tt * 26);
        ctx.fillStyle = '#e0a83a'; ctx.strokeStyle = INK; ctx.lineWidth = u(3.5, 2);
        const w = u(22, 16), h = u(10, 7);
        ctx.beginPath();
        if (ctx.roundRect) ctx.roundRect(-w / 2, -h / 2, w, h, 3);
        else ctx.rect(-w / 2, -h / 2, w, h);
        ctx.fill(); ctx.stroke();
        ctx.restore();
      }
    },

    drawSlash(ctx, ev) {
      if (G.__feel1 && G.__feel1.on) return this.drawSlashFeel(ctx, ev); // [FEEL1-7a]
      if (!ev.ready) {
        ev.cx = ev.x; ev.cy = ev.y + 4;
        ev.r = Math.max(u(300, 96), (ev.range || 70) * 1.35);
        if (ev.which === 0) { ev.a0 = ev.angle - 2.05; ev.sweep = 2.15; }
        else { ev.a0 = ev.angle + 0.15; ev.sweep = -2.15; }
        ev.ready = 1;
      }
      const life = ev.t / 0.40;
      if (life >= 1) return;
      const shown = Math.min(1, life * 2.2);
      const a0 = ev.a0;
      const a1 = ev.a0 + ev.sweep * shown;
      const fade = life < 0.45 ? 1 : 1 - (life - 0.45) / 0.55;
      const wide = u(44 - life * 14, 14);
      ctx.save(); ctx.globalAlpha = fade; ctx.lineCap = 'round'; ctx.lineJoin = 'round';
      const anti = ev.sweep < 0;
      ctx.beginPath(); ctx.arc(ev.cx, ev.cy, ev.r, a0, a1, anti);
      ctx.strokeStyle = INK; ctx.lineWidth = wide; ctx.stroke();
      ctx.beginPath(); ctx.arc(ev.cx, ev.cy, ev.r, a0, a1, anti);
      ctx.strokeStyle = '#ffd23f'; ctx.lineWidth = wide * 0.62; ctx.stroke();
      ctx.beginPath(); ctx.arc(ev.cx, ev.cy, ev.r, a0, a1, anti);
      ctx.strokeStyle = '#fff7d1'; ctx.lineWidth = wide * 0.28; ctx.stroke();
      if (life > 0.12) {
        ctx.globalAlpha = fade * 0.75;
        ctx.beginPath(); ctx.arc(ev.cx, ev.cy, ev.r * 0.78, a0 + ev.sweep * 0.08, a1, anti);
        ctx.strokeStyle = INK; ctx.lineWidth = wide * 0.48; ctx.stroke();
        ctx.beginPath(); ctx.arc(ev.cx, ev.cy, ev.r * 0.78, a0 + ev.sweep * 0.08, a1, anti);
        ctx.strokeStyle = '#c0263a'; ctx.lineWidth = wide * 0.24; ctx.stroke();
      }
      if (ev.t < 0.14) {
        const tipA = ev.a0 + ev.sweep * Math.min(1, ev.t / 0.09);
        const tx = ev.cx + Math.cos(tipA) * ev.r, ty = ev.cy + Math.sin(tipA) * ev.r;
        star(ctx, tx, ty, u(64 - ev.t * 220, 16), u(24, 8), 7, tipA, '#fff2b0', u(5, 2.2));
      }
      ctx.restore();
    },

    // [FEEL1-7a] 细、淡、快：0.16s 的短刀光拖尾，半径贴近武器射程，不画深色粗墨带/内圈红弧/大星芒
    drawSlashFeel(ctx, ev) {
      if (!ev.ready) {
        ev.cx = ev.x; ev.cy = ev.y + 4;
        ev.r = Math.max(40, (ev.range || 70) * 0.95);
        if (ev.which === 0) { ev.a0 = ev.angle - 1.12; ev.sweep = 2.24; } // [AUDITFIX] 对齐近战扇区 ±1.12rad
        else { ev.a0 = ev.angle; ev.sweep = 0; }
        ev.ready = 1;
      }
      const life = ev.t / 0.16;
      if (life >= 1) return;
      const a = Math.pow(1 - life, 1.5);
      ctx.save(); ctx.lineCap = 'round';
      if (ev.sweep) {
        const head = Math.min(1, life * 3.2), tail = Math.max(0, head - 0.55);
        const anti = ev.sweep < 0;
        const s0 = ev.a0 + ev.sweep * tail, s1 = ev.a0 + ev.sweep * head;
        ctx.globalAlpha = a * 0.45; ctx.strokeStyle = '#fff7d1'; ctx.lineWidth = 5;
        ctx.beginPath(); ctx.arc(ev.cx, ev.cy, ev.r, s0, s1, anti); ctx.stroke();
        ctx.globalAlpha = a * 0.9; ctx.strokeStyle = '#ffffff'; ctx.lineWidth = 1.8;
        ctx.beginPath(); ctx.arc(ev.cx, ev.cy, ev.r, s0 + (s1 - s0) * 0.3, s1, anti); ctx.stroke();
      } else {
        const ca = Math.cos(ev.angle), sa = Math.sin(ev.angle);
        const r0 = ev.r * (0.35 + 0.4 * life), r1 = ev.r * (0.75 + 0.35 * Math.min(1, life * 3));
        ctx.globalAlpha = a * 0.5; ctx.strokeStyle = '#fff7d1'; ctx.lineWidth = 4.5;
        ctx.beginPath(); ctx.moveTo(ev.cx + ca * r0, ev.cy + sa * r0); ctx.lineTo(ev.cx + ca * r1, ev.cy + sa * r1); ctx.stroke();
        ctx.globalAlpha = a * 0.9; ctx.strokeStyle = '#ffffff'; ctx.lineWidth = 1.6;
        ctx.beginPath(); ctx.moveTo(ev.cx + ca * (r0 + 6), ev.cy + sa * (r0 + 6)); ctx.lineTo(ev.cx + ca * r1, ev.cy + sa * r1); ctx.stroke();
      }
      ctx.restore();
    },

    drawShockwave(ctx, ev) {
      const gx = ev.x, gy = ev.y + 8;
      if (ev.t < 0.22) {
        const a = 1 - ev.t / 0.22;
        const r = u(60, 22) + ev.t * u(700, 240);
        irregularCircle(ctx, ev.x, ev.y - 8, r, 40, ev.t);
        ctx.strokeStyle = INK; ctx.lineWidth = u(8, 3.2) * a; ctx.stroke();
        ctx.strokeStyle = `rgba(255,247,209,${0.9 * a})`; ctx.lineWidth = u(4, 1.8) * a; ctx.stroke();
      }
      const rings = [0, 0.06, 0.14];
      for (const d of rings) {
        const tt = ev.t - d;
        if (tt < 0 || tt > 0.65) continue;
        const r = u(90, 36) + tt * u(980, 280);
        const a = 1 - tt / 0.65;
        ctx.save();
        ctx.translate(gx, gy);
        ctx.scale(1, 0.32);
        irregularCircle(ctx, 0, 0, r, 48, tt * 5 + d * 9);
        ctx.strokeStyle = INK; ctx.lineWidth = (u(14, 5.5) * a) / 0.32; ctx.stroke();
        ctx.strokeStyle = `rgba(255,210,63,${0.95 * a})`; ctx.lineWidth = (u(7, 3) * a) / 0.32; ctx.stroke();
        ctx.restore();
      }
    },

    drawBurst(ctx, ev) {
      const n = 12;
      for (let i = 0; i < n; i++) {
        const ang = i / n * TAU + 0.2;
        const life = ev.t / 0.55;
        if (life >= 1) continue;
        const d = u(80, 22) + life * u(460, 110);
        const a = 1 - life;
        const x = ev.x + Math.cos(ang) * d, y = ev.y + Math.sin(ang) * d * 0.78;
        ctx.globalAlpha = a;
        ctx.fillStyle = i % 2 ? '#ffd23f' : '#fff7d1';
        ink(ctx, u(3.2, 1.6));
        ctx.beginPath(); ctx.arc(x, y, Math.max(2.2, u(10, 4) - life * u(8, 3)), 0, TAU); ctx.fill(); ctx.stroke();
      }
      ctx.globalAlpha = 1;
    },

    drawMote(ctx, ev) {
      const life = ev.t / (ev.life || 0.45);
      if (life >= 1) return;
      const d = u(240, 70) - life * u(190, 52);
      const x = ev.x + Math.cos(ev.ang) * d, y = ev.y + Math.sin(ev.ang) * d * 0.85;
      ctx.globalAlpha = (1 - life) * 0.9;
      ctx.fillStyle = '#ffd23f'; ink(ctx, u(2.5, 1.4));
      ctx.beginPath(); ctx.arc(x, y, u(5, 3.2), 0, TAU); ctx.fill(); ctx.stroke();
      ctx.globalAlpha = 1;
    },

    drawHitNum(ctx, ev) {
      if (ev.t < 0.12) star(ctx, ev.x, ev.y, u(70, 22) - ev.t * u(200, 60), u(26, 9), 8, ev.t * 8, '#fff2b0', u(5, 2.2));
      if (ev.t < 0.7) {
        const a = 1 - Math.max(0, (ev.t - 0.4) / 0.3);
        ctx.save();
        ctx.globalAlpha = a;
        const pop = ev.t < 0.12 ? 0.7 + ev.t / 0.12 * 0.7 : 1.15 - Math.min(0.15, (ev.t - 0.12) * 0.4);
        ctx.translate(ev.x + 16, ev.y - 28 - ev.t * u(160, 70));
        ctx.scale(pop, pop);
        ctx.font = '900 28px PotatoSans, "PingFang SC", sans-serif';
        ctx.textAlign = 'center';
        ctx.lineJoin = 'round';
        ctx.lineWidth = 7; ctx.strokeStyle = INK; ctx.strokeText(ev.text, 0, 0);
        ctx.fillStyle = ev.color || '#ff5a5a'; ctx.fillText(ev.text, 0, 0);
        ctx.restore();
      }
    },

    drawUltBurst(ctx, ev) {
      if (ev.t > 0.28) return;
      const a = 1 - ev.t / 0.28, r = u(40, 16) + ev.t * u(420, 140);
      irregularCircle(ctx, ev.x, ev.y + 16, r, 36, ev.t);
      ctx.strokeStyle = INK; ctx.lineWidth = u(7, 3) * a; ctx.stroke();
      ctx.strokeStyle = `rgba(255,210,63,${a})`; ctx.lineWidth = u(3.5, 1.6); ctx.stroke();
    },

    drawDust(ctx, ev) {
      if (ev.t > 0.4) return;
      const a = 1 - ev.t / 0.4;
      const side = ev.side || 1;
      for (let i = 0; i < 5; i++) {
        const dx = side * (u(30, 10) + i * u(22, 7) + ev.t * u(80, 24));
        const dy = -u(8, 3) - ev.t * u(30, 10) + (i % 2) * u(6, 2);
        ctx.globalAlpha = a * (0.5 + i * 0.08);
        ctx.fillStyle = '#c4b49a'; ink(ctx, u(3, 1.4));
        ctx.beginPath(); ctx.ellipse(ev.x - dx, ev.y + dy, u(16 - i, 6), u(8 - i * 0.6, 3), 0, 0, TAU); ctx.fill(); ctx.stroke();
      }
      ctx.globalAlpha = 1;
    },

    drawSpeedLines(ctx, p) {
      const chestX = p.x, chestY = p.y - 8;
      const dir = (p.facing || 1);
      ctx.lineCap = 'round';
      for (let i = 0; i < 7; i++) {
        const yy = chestY - u(90, 24) + i * u(30, 9);
        const len = u(40, 16) + (i * 37 % 50) * UNIT * 2;
        ctx.globalAlpha = 0.4 + (i % 3) * 0.12;
        ctx.strokeStyle = INK; ctx.lineWidth = u(5, 2.2);
        ctx.beginPath(); ctx.moveTo(chestX - 12 * dir, yy); ctx.lineTo(chestX - 12 * dir - len * dir, yy); ctx.stroke();
        ctx.strokeStyle = '#ffe58a'; ctx.lineWidth = u(2, 1.2); ctx.stroke();
      }
      ctx.globalAlpha = 1;
    },

    drawHalo(ctx, p, game) {
      const chestX = p.x, chestY = p.y - 6;
      const t = (game && game.animTime) || (p.ultT || 0);
      const alpha = Math.min(1, (p.ultLift || 0.8) * 1.2);
      ctx.save(); ctx.globalAlpha = alpha; ctx.lineCap = 'round'; ctx.lineJoin = 'round';
      const gx = p.x, gy = p.y + 18;
      const rot = t * 0.7;
      ctx.beginPath(); ctx.ellipse(gx, gy, u(300, 92), u(90, 28), 0, 0, TAU);
      ctx.strokeStyle = INK; ctx.lineWidth = u(7, 3.2); ctx.stroke();
      ctx.strokeStyle = '#c0263a'; ctx.lineWidth = u(3.5, 1.8); ctx.stroke();
      ctx.beginPath(); ctx.ellipse(gx, gy, u(242, 74), u(72, 22), 0, 0, TAU);
      ctx.strokeStyle = INK; ctx.lineWidth = u(4.5, 2.2); ctx.stroke();
      ctx.strokeStyle = '#ffd23f'; ctx.lineWidth = u(2.2, 1.2); ctx.stroke();
      for (let i = 0; i < 12; i++) {
        const a = rot + i / 12 * TAU;
        const csa = Math.cos(a), sna = Math.sin(a);
        ctx.beginPath();
        ctx.moveTo(gx + csa * u(270, 82), gy + sna * u(81, 25));
        ctx.lineTo(gx + csa * u(300, 92), gy + sna * u(90, 28));
        ctx.strokeStyle = INK; ctx.lineWidth = u(5, 2.2); ctx.stroke();
        ctx.strokeStyle = '#ffd23f'; ctx.lineWidth = u(2.2, 1.2); ctx.stroke();
      }
      ctx.beginPath(); ctx.ellipse(chestX, chestY, u(250, 78), u(300, 92), t * 0.9, 0, TAU);
      ctx.strokeStyle = INK; ctx.lineWidth = u(6, 2.8); ctx.stroke();
      ctx.strokeStyle = '#ffd23f'; ctx.lineWidth = u(3, 1.5); ctx.stroke();
      ctx.beginPath(); ctx.ellipse(chestX, chestY, u(310, 96), u(250, 78), -t * 0.55, 0, TAU);
      ctx.strokeStyle = INK; ctx.lineWidth = u(4.5, 2.2); ctx.stroke();
      ctx.strokeStyle = '#c0263a'; ctx.lineWidth = u(2.2, 1.2); ctx.stroke();
      for (let i = 0; i < 8; i++) {
        const a = t * 1.6 + i / 8 * TAU;
        const rr = u(250, 78) + Math.sin(t * 3 + i) * u(18, 6);
        star(ctx, chestX + Math.cos(a) * rr, chestY + Math.sin(a) * rr * 0.85,
          u(13, 6), u(6, 3), 4, a, i % 2 ? '#ffd23f' : '#fff7d1', u(2.6, 1.3));
      }
      ctx.restore();
    },

    drawChargeGlow(ctx, p) {
      const g = p.chargeP;
      ctx.save();
      ctx.globalAlpha = 0.25 + 0.55 * g;
      const r = 28 + 18 * g + Math.sin((p.chargeT || 0) * 22) * 3;
      ctx.fillStyle = 'rgba(255,210,63,0.35)';
      ctx.beginPath(); ctx.ellipse(p.x, p.y + 6, r * 1.15, r * 0.85, 0, 0, TAU); ctx.fill();
      ctx.strokeStyle = INK; ctx.lineWidth = 2.4; ctx.globalAlpha = 0.55 * g;
      ctx.stroke();
      ctx.restore();
    }
  };

  G.SkillsGameFX = api;
})(typeof window !== 'undefined' ? window : globalThis);
