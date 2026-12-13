/* PotatoGameRig — in-game adapter: pose 2D bone heroes from walkPhase/hitFlash
 * and draw 道具布娃娃 (paper-doll gear) in bone space.
 * Local only (site-rig). Does not change netcode.
 */
(function (G) {
  'use strict';
  const TAU = Math.PI * 2;
  const CHAR_IDS = ['balanced', 'brawler', 'ranger', 'engineer', 'demoman', 'detective', 'vampire'];
  const BASE = (function () {
    // resolve relative to this script so preview.html and index.html both work
    const s = document.currentScript && document.currentScript.src;
    if (s) return s.replace(/[^/]+$/, 'heroes/');
    return 'rig/heroes/';
  })();

  const ready = Object.create(null);
  const rigs = Object.create(null);
  let tintBuf = null, tintCtx = null;
  function getTint() {
    if (!tintBuf) {
      tintBuf = document.createElement('canvas');
      tintBuf.width = tintBuf.height = 160;
      tintCtx = tintBuf.getContext('2d');
    }
    return tintCtx;
  }

  function loadOne(id) {
    return fetch(BASE + id + '/rig.json').then(r => {
      if (!r.ok) throw new Error('rig ' + id + ' ' + r.status);
      return r.json();
    }).then(def => {
      const images = {};
      const names = Object.keys(def.parts);
      return Promise.all(names.map(name => new Promise((res, rej) => {
        const im = new Image();
        im.onload = () => { images[name] = im; res(); };
        im.onerror = () => rej(new Error('part ' + id + '/' + name));
        im.src = BASE + id + '/' + (def.parts[name].file || (name + '.webp'));
      }))).then(() => {
        rigs[id] = new G.PotatoRig(def, images);
        ready[id] = true;
      });
    });
  }

  let loadP = null;
  function load() {
    if (!loadP) loadP = Promise.all(CHAR_IDS.map(id => loadOne(id).catch(err => {
      console.warn('[PotatoGameRig]', err);
    }))).then(() => { api.ready = true; });
    return loadP;
  }

  function has(id) { return !!ready[id]; }

  function bone(rig, name) { return rig.bones[name] || null; }

  // Drive bones from already-synced game state (no local clocks for locomotion).
  function pose(rig, st) {
    rig.reset();
    const B = rig.bones;
    const size = (rig.def.size && rig.def.size[0]) || 384;
    const k = size / 66; // rig-px per in-game px
    const moving = !!st.moving;
    const phase = st.walkPhase || 0;
    const hop = moving ? Math.abs(Math.sin(phase)) : 0;
    const boost = st.animBoost ? 1 : 0;
    const t = st.t || 0;
    const hit = st.hitFlash || 0;          // counts down from ~0.22
    const dashing = (st.dashTime || 0) > 0;

    if (B.body) {
      if (moving) {
        B.body.sx = 1.13 - hop * 0.22;
        B.body.sy = 0.88 + hop * 0.24;
        B.body.rot = Math.sin(phase) * (0.11 + 0.05 * boost);
        B.body.dy = -hop * (7.5 + 2.8 * boost) * k;
      } else {
        const br = Math.sin(t * 4);
        B.body.sx = 1 + br * 0.03;
        B.body.sy = 1 - br * 0.03;
        B.body.dy = br * 1.2 * k;
      }
      if (dashing) {
        B.body.sx *= 1.14;
        B.body.sy *= 0.88;
        B.body.rot += (st.facing || 1) * 0.12;
      }
      if (hit > 0) {
        const e = Math.min(1, hit / 0.22);
        B.body.sx *= 1 + (0.16 + 0.10 * boost) * e;
        B.body.sy *= 1 - (0.12 + 0.08 * boost) * e;
        B.body.dx = -(8 + 4 * boost) * k * e * Math.sin(hit * 40);
      }
    }

    const lift = (4.2 + 1.8 * boost) * k;
    const cid = (rig.def && (rig.def.id || rig.def.name)) || '';
    const isDet = /detective/.test(cid);
    if (moving) {
      const s = Math.sin(phase);
      if (B.foot_l) { B.foot_l.dy = -Math.max(0, s) * lift; B.foot_l.rot = -Math.max(0, s) * 0.45; }
      if (B.foot_r) { B.foot_r.dy = -Math.max(0, -s) * lift; B.foot_r.rot = Math.max(0, -s) * 0.45; }
      if (B.arm_l) B.arm_l.rot = Math.sin(phase + Math.PI) * (isDet ? 0.12 : 0.35) * (1 + 0.35 * boost);
      if (B.arm_r) B.arm_r.rot = Math.sin(phase) * (isDet ? 0.18 : 0.30) * (1 + 0.35 * boost) + 0.05;
      if (B.hat) B.hat.rot = Math.sin(phase) * 0.04;
      if (B.hair) B.hair.rot = Math.sin(phase * 0.5) * 0.06;
      if (B.jacket) B.jacket.rot = Math.sin(phase) * 0.03;
      if (B.cape_l) B.cape_l.rot = Math.sin(t * 4.2) * 0.08 + Math.sin(phase) * 0.05;
      if (B.cape_r) B.cape_r.rot = -Math.sin(t * 4.2 + 0.5) * 0.08 + Math.sin(phase + 1) * 0.05;
    } else {
      if (B.arm_l) B.arm_l.rot = Math.sin(t * 2.0) * (isDet ? 0.03 : 0.07);
      if (B.arm_r) B.arm_r.rot = -Math.sin(t * 2.0) * (isDet ? 0.03 : 0.07);
      if (B.hair) B.hair.rot = Math.sin(t * 3.0) * 0.03;
      if (B.cape_l) B.cape_l.rot = Math.sin(t * 3.2) * 0.07;
      if (B.cape_r) B.cape_r.rot = -Math.sin(t * 3.2 + 0.5) * 0.07;
    }

    if (hit > 0) {
      const e = Math.exp(-((0.22 - hit) * 7));
      const h = 0.22 - hit;
      if (B.arm_l) B.arm_l.rot = -(0.9 + 0.25 * boost) * e * Math.cos(h * 18);
      if (B.arm_r) B.arm_r.rot = (0.9 + 0.25 * boost) * e * Math.cos(h * 18);
      if (B.foot_l) B.foot_l.rot = -0.3 * e;
      if (B.foot_r) B.foot_r.rot = 0.3 * e;
    }

    // anim_upgrade: charge squat + ult lift
    const _chg = st.chargeP || 0;
    if (_chg > 0 && B.body) {
      const pulse = 1 + Math.sin((st.t || 0) * 22) * 0.04 * _chg;
      B.body.sx *= (1 + 0.26 * _chg) * pulse;
      B.body.sy *= (1 - 0.32 * _chg) / pulse;
      B.body.dy += 10 * _chg * k;
      if (B.arm_l) { B.arm_l.rot = 0.55 * _chg; B.arm_l.dy = 8 * _chg * k; }
      if (B.arm_r) { B.arm_r.rot = -0.55 * _chg; B.arm_r.dy = 8 * _chg * k; }
    }
    const _ultLift = st.ultLift || 0;
    if (_ultLift > 0 && B.body) {
      B.body.dy -= 16 * k * _ultLift;
      if (B.arm_l) B.arm_l.rot = -0.75 * _ultLift;
      if (B.arm_r) B.arm_r.rot = 0.75 * _ultLift;
    }

    // Recoil / slash: if a weapon is kicking, pull the nearer arm a little
    const recoil = maxRecoil(st.weapons);
    if (recoil > 0 && B.arm_r) {
      B.arm_r.rot += -recoil * 0.35;
      B.arm_r.dx += -recoil * 3 * k;
    }
    if (st.slash > 0 && B.arm_r) {
      B.arm_r.rot += (st.slash - 0.5) * 1.1;
    }

    // Hide baked-in guns in combat so they don't double with orbit weapons
    const showBaked = !!st.showBakedGuns;
    ['gun', 'gun_l', 'gun_r', 'wrench'].forEach(n => { if (B[n]) B[n].hidden = !showBaked; });

    // Tail cloth (全能 only)
    if (B.tail) {
      B.tail.rot = Math.sin(t * 5.5) * 0.03 + (moving ? 0.08 : 0);
      rig.tailBend.curl = (moving ? 0.12 : 0.04) + Math.sin(t * 3.3) * 0.04;
      rig.tailBend.wave = moving ? 1.1 : 0.55;
      rig.tailBend.phase = t * (moving ? 12 : 7);
      rig.tailBend.lift = -hop * 0.25;
    }

    // Blink / squint (eyes if present)
    const blinkCycle = (t + (st.seed || 0)) % 3.4;
    const blink = blinkCycle < 0.14 ? Math.sin((blinkCycle / 0.14) * Math.PI) : 0;
    const squint = hit > 0.08 ? 1 : 0;
    ['eye_l', 'eye_r'].forEach(e => {
      if (!B[e]) return;
      B[e].sy = Math.max(0.12, 1 - blink * 0.9);
      B[e].hidden = squint > 0 || blink > 0.55;
    });
    if (B.brow_l) { B.brow_l.dy = -squint * 5; B.brow_l.rot = -squint * 0.25; }
    if (B.brow_r) { B.brow_r.dy = -squint * 5; B.brow_r.rot = squint * 0.25; }
    if (B.mouth) B.mouth.hidden = squint > 0;

    if (B.face && moving) B.face.dy = hop * 0.4 * k;
    if (typeof st.poseFn === 'function') { try { st.poseFn(B, k, st); } catch (e) {} }
  }

  function maxRecoil(weapons) {
    if (!weapons || !weapons.length) return 0;
    let m = 0;
    for (const w of weapons) {
      const r = (w && (w.recoil || w.swingAnim)) || 0;
      if (r > m) m = r;
    }
    return m;
  }

  function heroBase(x, y, facing, size, drawSize) {
    const s = (drawSize || 66) / size;
    return new DOMMatrix().translate(x, y).scale((facing || 1) * s, s).translate(-size / 2, -size / 2);
  }

  function attachBone(rig, pointName) {
    const B = rig.bones;
    if (pointName === 'feetL') return B.foot_l ? 'foot_l' : 'body';
    if (pointName === 'feetR') return B.foot_r ? 'foot_r' : 'body';
    if (pointName === 'chest') return 'body';
    if (pointName === 'eyes') return B.face ? 'face' : 'body';
    if (pointName === 'mouth') return B.mouth ? 'mouth' : (B.face ? 'face' : 'body');
    if (pointName === 'headTop') return B.hat ? 'hat' : (B.hair ? 'hair' : (B.face ? 'face' : 'body'));
    return 'body';
  }

  function withBone(ctx, rig, base, pointName, fn) {
    const pts = rig.def.points || {};
    const pt = pts[pointName];
    const bName = attachBone(rig, pointName);
    const b = rig.bones[bName] || rig.bones.body;
    if (!b || !b.world || !pt) return;
    ctx.save();
    ctx.setTransform(base.multiply(b.world));
    ctx.lineJoin = 'round';
    ctx.lineCap = 'round';
    fn(pt[0], pt[1]);
    ctx.restore();
  }

  const ORBIT_ITEM_IDS = ['core', 'medkit', 'magnet', 'dumbbell', 'lemon', 'coffee'];
  function drawGear(ctx, rig, base, st, facing) {
    const items = st.items;
    if (!items || !items.length) return;
    let owned;
    if (items instanceof Set) owned = items;
    else {
      const _rk = items.length + '|' + items[items.length - 1] + '|' + (items._ver || 0);
      if (items._rigSet && items._rigSetKey === _rk) owned = items._rigSet;
      else { owned = new Set(items); try { items._rigSet = owned; items._rigSetKey = _rk; } catch (e) {} }
    }
    const size = rig.def.size[0];
    const ink = '#0e0b0a';
    const t = st.t || 0;

    if (owned.has('boots')) {
      ['feetL', 'feetR'].forEach((pn, idx) => {
        withBone(ctx, rig, base, pn, (bx, by) => {
          const bw = 0.105 * size, bh = 0.065 * size;
          const flameLen = bh + size * (0.045 + Math.sin(t * 26 + idx * 2) * 0.02);
          ctx.fillStyle = '#fb923c'; ctx.strokeStyle = ink; ctx.lineWidth = 1.5 * size / 66;
          ctx.beginPath();
          ctx.moveTo(bx - bw * 0.5, by + bh * 0.45);
          ctx.lineTo(bx + bw * 0.5, by + bh * 0.45);
          ctx.lineTo(bx - bw * 0.12, by + flameLen);
          ctx.closePath(); ctx.fill(); ctx.stroke();
          ctx.fillStyle = '#fef08a';
          ctx.beginPath();
          ctx.moveTo(bx - bw * 0.25, by + bh * 0.45);
          ctx.lineTo(bx + bw * 0.25, by + bh * 0.45);
          ctx.lineTo(bx - bw * 0.12, by + flameLen * 0.72);
          ctx.closePath(); ctx.fill();
          ctx.fillStyle = '#dc2626'; ctx.strokeStyle = ink; ctx.lineWidth = 1.8 * size / 66;
          ctx.beginPath();
          if (ctx.roundRect) ctx.roundRect(bx - bw, by - bh * 0.5, bw * 2.25, bh * 1.5, bh * 0.55);
          else ctx.rect(bx - bw, by - bh * 0.5, bw * 2.25, bh * 1.5);
          ctx.fill(); ctx.stroke();
          ctx.fillStyle = '#f8fafc';
          ctx.beginPath();
          if (ctx.roundRect) ctx.roundRect(bx - bw + 1.5 * size / 66, by + bh * 0.35, bw * 2.25 - 3 * size / 66, bh * 0.55, bh * 0.25);
          else ctx.rect(bx - bw, by + bh * 0.35, bw * 2.25, bh * 0.55);
          ctx.fill();
        });
      });
    }

    if (owned.has('vest')) {
      withBone(ctx, rig, base, 'chest', (vx, vy) => {
        const torsoW = 0.44; // default; per-hero not critical at 66px
        const vw = size * torsoW * 0.44, vh = size * 0.115;
        ctx.fillStyle = '#2d3a30'; ctx.strokeStyle = ink; ctx.lineWidth = 1.6 * size / 66;
        for (const side of [-1, 1]) {
          ctx.beginPath(); ctx.rect(vx + side * vw * 0.62 - 2.2 * size / 66, vy - vh * 1.45, 4.4 * size / 66, vh * 0.55); ctx.fill(); ctx.stroke();
        }
        ctx.fillStyle = 'rgba(54, 68, 56, 0.94)'; ctx.lineWidth = 1.9 * size / 66;
        ctx.beginPath();
        if (ctx.roundRect) ctx.roundRect(vx - vw, vy - vh, vw * 2, vh * 2, vh * 0.42);
        else ctx.rect(vx - vw, vy - vh, vw * 2, vh * 2);
        ctx.fill(); ctx.stroke();
        ctx.beginPath(); ctx.moveTo(vx, vy - vh + 1.5 * size / 66); ctx.lineTo(vx, vy + vh - 1.5 * size / 66); ctx.stroke();
        ctx.fillStyle = '#fbbf24';
        ctx.beginPath(); ctx.rect(vx - 2.5 * size / 66, vy - 2.5 * size / 66, 5 * size / 66, 5 * size / 66); ctx.fill(); ctx.stroke();
      });
    }

    if (owned.has('glasses')) {
      withBone(ctx, rig, base, 'eyes', (ex, ey) => {
        const ew = size * 0.34 * 0.54, eh = size * 0.068, lensW = ew * 0.90;
        ctx.strokeStyle = ink; ctx.lineWidth = 3.2 * size / 66;
        ctx.beginPath(); ctx.moveTo(ex - ew - 2.5 * size / 66, ey); ctx.lineTo(ex + ew + 2.5 * size / 66, ey); ctx.stroke();
        for (const side of [-1, 1]) {
          const lx = ex + side * ew * 0.50;
          ctx.fillStyle = 'rgba(34, 211, 238, 0.88)'; ctx.strokeStyle = ink; ctx.lineWidth = 1.9 * size / 66;
          ctx.beginPath();
          if (ctx.roundRect) ctx.roundRect(lx - lensW * 0.5, ey - eh, lensW, eh * 2, eh * 0.55);
          else ctx.rect(lx - lensW * 0.5, ey - eh, lensW, eh * 2);
          ctx.fill(); ctx.stroke();
        }
      });
    }

    if (owned.has('scope')) {
      withBone(ctx, rig, base, 'eyes', (ex, ey) => {
        const ew = size * 0.34 * 0.54, eh = size * 0.068;
        const rx = ex + ew * 0.52, rr = eh * 0.58;
        ctx.fillStyle = 'rgba(239, 68, 68, 0.9)'; ctx.strokeStyle = ink; ctx.lineWidth = 1.5 * size / 66;
        ctx.beginPath(); ctx.arc(rx, ey, rr, 0, TAU); ctx.fill(); ctx.stroke();
        ctx.fillStyle = '#fee2e2';
        ctx.beginPath(); ctx.arc(rx, ey, rr * (0.45 + Math.sin(t * 10) * 0.12), 0, TAU); ctx.fill();
      });
    }

    if (owned.has('fang')) {
      withBone(ctx, rig, base, 'mouth', (mx, my) => {
        const mw = size * 0.16 * 0.50, fh = size * 0.072, fw = Math.max(2 * size / 66, size * 0.026);
        ctx.strokeStyle = ink; ctx.lineWidth = 1.8 * size / 66;
        ctx.beginPath(); ctx.moveTo(mx - mw - fw, my); ctx.lineTo(mx + mw + fw, my); ctx.stroke();
        for (const side of [-1, 1]) {
          const fx = mx + side * mw * 0.65;
          ctx.fillStyle = '#ffffff';
          ctx.beginPath(); ctx.moveTo(fx - fw, my); ctx.lineTo(fx + fw, my); ctx.lineTo(fx, my + fh); ctx.closePath(); ctx.fill();
          ctx.fillStyle = '#dc2626';
          ctx.beginPath(); ctx.moveTo(fx - fw * 0.48, my + fh * 0.52); ctx.lineTo(fx + fw * 0.48, my + fh * 0.52); ctx.lineTo(fx, my + fh); ctx.closePath(); ctx.fill();
          ctx.strokeStyle = ink; ctx.lineWidth = 1.4 * size / 66;
          ctx.beginPath(); ctx.moveTo(fx - fw, my); ctx.lineTo(fx, my + fh); ctx.lineTo(fx + fw, my); ctx.stroke();
        }
      });
    }

    if (owned.has('clover')) {
      withBone(ctx, rig, base, 'headTop', (hx, hy) => {
        const lr = size * 0.046;
        ctx.translate(hx, hy);
        ctx.rotate(Math.sin(t * 4.2) * 0.16);
        ctx.strokeStyle = '#16a34a'; ctx.lineWidth = 2 * size / 66;
        ctx.beginPath(); ctx.moveTo(0, lr * 0.8); ctx.lineTo(-lr * 0.35, -lr * 0.5); ctx.stroke();
        ctx.fillStyle = '#22c55e'; ctx.strokeStyle = ink; ctx.lineWidth = 1.4 * size / 66;
        for (const deg of [45, 135, 225, 315]) {
          const rad = deg * Math.PI / 180;
          ctx.beginPath(); ctx.arc(Math.cos(rad) * lr * 0.95, -lr + Math.sin(rad) * lr * 0.95, lr, 0, TAU); ctx.fill(); ctx.stroke();
        }
        ctx.fillStyle = '#bbf7d0';
        ctx.beginPath(); ctx.arc(0, -lr, lr * 0.38, 0, TAU); ctx.fill();
      });
    }

    // Orbit items stay in orbit, but parented to the body bone so they follow squash/lean
    const orbitPool = []; for (let oi = 0; oi < ORBIT_ITEM_IDS.length; oi++) if (owned.has(ORBIT_ITEM_IDS[oi])) orbitPool.push(ORBIT_ITEM_IDS[oi]); // [AUDITFIX]
    if (orbitPool.length) {
      const world = (rig.bones.body && rig.bones.body.world) || new DOMMatrix();
      ctx.save();
      ctx.setTransform(base.multiply(world));
      const cx = size / 2, cy = size / 2;
      const rx = 41 * size / 66, ry = 35 * size / 66;
      orbitPool.forEach((oid, idx) => {
        const ang = t * 1.05 + (idx * TAU) / orbitPool.length - Math.PI / 2;
        const ox = cx + Math.cos(ang) * rx;
        const oy = cy + Math.sin(ang) * ry + Math.sin(t * 5 + idx) * 2.2 * size / 66;
        ctx.save();
        ctx.translate(ox, oy);
        // un-flip item sprites so they stay readable when the hero faces left
        ctx.scale((facing || 1) < 0 ? -1 : 1, 1);
        ctx.scale(size / 66, size / 66);
        if (oid === 'core') {
          ctx.fillStyle = 'rgba(56, 189, 248, 0.34)';
          ctx.beginPath(); ctx.arc(0, 0, 14 + Math.sin(t * 8) * 2, 0, TAU); ctx.fill();
        }
        if (typeof st.drawItemSprite === 'function') {
          st.drawItemSprite(ctx, oid, oid === 'core' ? 24 : 20);
        } else {
          // preview fallback: labelled disc
          ctx.fillStyle = '#f8fafc';
          ctx.strokeStyle = ink; ctx.lineWidth = 1.6;
          ctx.beginPath(); ctx.arc(0, 0, oid === 'core' ? 12 : 10, 0, TAU); ctx.fill(); ctx.stroke();
          ctx.fillStyle = '#1e293b';
          ctx.font = '900 8px sans-serif';
          ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
          ctx.fillText(oid[0].toUpperCase(), 0, 0.5);
        }
        ctx.restore();
      });
      ctx.restore();
    }
  }

  function drawWeapons(ctx, rig, base, st, facing) {
    const weapons = st.weapons;
    if (!weapons || !weapons.length) return;
    if (typeof st.drawWeaponSprite !== 'function' && !st.previewWeapons) return;
    const size = rig.def.size[0];
    const world = (rig.bones.body && rig.bones.body.world) || new DOMMatrix();
    const cx = size / 2, cy = size / 2;
    const radius = 38 * size / 66;
    const wCount = weapons.length;
    ctx.save();
    ctx.setTransform(base.multiply(world));
    for (let i = 0; i < wCount; i++) {
      const w = weapons[i];
      const id = w.id || w[0];
      const tier = w.tier || w[1] || 1;
      const angle = (w.angle != null ? w.angle : w[2]) || 0;
      const recoil = w.recoil || 0;
      const swing = w.swingAnim || 0;
      const def = (typeof st.getWeaponDef === 'function') ? st.getWeaponDef(id) : null;
      const orbitAng = (Math.PI * 2 * i) / Math.max(1, wCount) - Math.PI / 2;
      const fSign = (facing || 1) < 0 ? -1 : 1; // [AUDITFIX] REND-02 抵消外层 X 镜像恢复世界朝向
      ctx.save();
      ctx.translate(cx + Math.cos(orbitAng) * radius * fSign, cy + Math.sin(orbitAng) * radius);
      if (fSign < 0) ctx.scale(-1, 1);
      ctx.scale(size / 66, size / 66);
      ctx.rotate(angle);
      const FE = (G.__feel1 && G.__feel1.on) ? G.__feel1 : null; // [FEEL1] 拍击更短更脆、后坐更狠更快回
      if (def && def.type === 'melee') {
        const thrust = FE ? FE.thrust(swing) : Math.sin(swing * Math.PI) * 24;
        const swingRot = def.swingStyle === 'sweep' ? (FE ? FE.sweepRot(swing) : (swing - 0.5) * 1.4) : 0;
        ctx.translate(thrust, 0);
        if (swing > 0) ctx.rotate(swingRot);
      } else if (recoil) {
        const rk = FE ? FE.recoilK(recoil) : recoil;
        ctx.translate(-rk * (FE ? FE.RECOIL_PX : 9), 0);
        ctx.rotate(-rk * (FE ? FE.RECOIL_ROT : 0.28));
      }
      if (tier > 1 && st.tierColor) {
        ctx.fillStyle = st.tierColor(tier);
        ctx.globalAlpha = 0.28;
        ctx.beginPath(); ctx.arc(4, 0, 15, 0, TAU); ctx.fill();
        ctx.globalAlpha = 1;
      }
      if (Math.cos(angle) < 0) ctx.scale(1, -1);
      if (typeof st.drawWeaponSprite === 'function') st.drawWeaponSprite(ctx, id, 46, tier); // [AUDITFIX] REND-11
      else if (st.previewWeapons) {
        ctx.fillStyle = '#cbd5e1'; ctx.strokeStyle = '#141118'; ctx.lineWidth = 2;
        ctx.beginPath(); ctx.roundRect ? ctx.roundRect(-16, -6, 36, 12, 3) : ctx.rect(-16, -6, 36, 12);
        ctx.fill(); ctx.stroke();
      }
      if (st.charColor) {
        ctx.fillStyle = st.charColor;
        ctx.strokeStyle = '#141118';
        ctx.lineWidth = 2.6;
        ctx.beginPath(); ctx.arc(-4, 3, 5.2, 0, TAU); ctx.fill(); ctx.stroke();
      }
      ctx.restore();
    }
    ctx.restore();
  }

  function drawUltHalo(ctx, rig, base, st) {
    if (!st.ult) return;
    const size = rig.def.size[0];
    const world = (rig.bones.body && rig.bones.body.world) || new DOMMatrix();
    const t = st.t || 0;
    ctx.save();
    ctx.setTransform(base.multiply(world));
    const cx = size / 2, cy = size / 2 + 8 * size / 66;
    for (let i = 0; i < 3; i++) {
      ctx.strokeStyle = i === 2 ? 'rgba(251,191,36,0.85)' : 'rgba(56,189,248,0.7)';
      ctx.lineWidth = (2.5 - i * 0.5) * size / 66;
      ctx.beginPath();
      ctx.ellipse(cx, cy, (28 + i * 8) * size / 66, (16 + i * 5) * size / 66, t * (0.8 + i * 0.3), 0, TAU);
      ctx.stroke();
    }
    ctx.restore();
  }

  // ctx is already translated to the character origin (feet-center / sprite center)
  function draw(ctx, charId, x, y, st, opt) {
    const rig = rigs[charId];
    if (!rig) return false;
    opt = opt || {};
    st = st || {};
    pose(rig, st);
    rig.solve();
    const size = rig.def.size[0];
    const facing = st.facing || 1;
    const drawSize = opt.size || 66;
    const base = heroBase(x, y, facing, size, drawSize);
    const flicker = st.invuln > 0 && Math.floor(st.invuln * 18) % 2 === 0;
    const alpha = flicker ? 0.55 : 1;

    const doDraw = (c, b) => {
      const prev = c.globalAlpha;
      c.globalAlpha = prev * alpha;
      rig.draw(c, b);
      c.globalAlpha = prev * alpha;
      if (!opt.skipGear) drawGear(c, rig, b, st, facing);
      if (!opt.skipHalo) drawUltHalo(c, rig, b, st);
      c.globalAlpha = prev;
    };

    ctx.save();
    if (opt.tint) {
      const g = getTint();
      g.setTransform(1, 0, 0, 1, 0, 0);
      g.clearRect(0, 0, 160, 160);
      const bbase = heroBase(80, 80, facing, size, drawSize);
      doDraw(g, bbase);
      g.setTransform(1, 0, 0, 1, 0, 0);
      g.globalCompositeOperation = 'source-atop';
      g.fillStyle = typeof opt.tint === 'function' ? opt.tint(g) : opt.tint;
      g.fillRect(0, 0, 160, 160);
      g.globalCompositeOperation = 'source-over';
      ctx.setTransform(1, 0, 0, 1, 0, 0); // wait — this would lose the caller's translation!
      // Use the current transform: drawImage in the CURRENT ctx space would be wrong
      // if we reset. Instead draw relative to the incoming transform.
    }
    // Always draw in the incoming ctx so translate(p.x,p.y) is honoured.
    // For tint, composite via an offscreen then drawImage at (x-80,y-80) IN CURRENT SPACE.
    if (opt.tint) {
      // doDraw already happened on tint canvas in its own space; restore incoming transform (we may have wrecked it above)
      // Fix: don't touch ctx transform. The save() above preserved it; we incorrectly setTransform.
      // We'll rewrite tint path cleanly below by not calling setTransform on ctx.
    }
    ctx.restore();

    // Clean path
    if (opt.tint) {
      const g = getTint();
      g.setTransform(1, 0, 0, 1, 0, 0);
      g.globalCompositeOperation = 'source-over';
      g.clearRect(0, 0, 160, 160);
      doDraw(g, heroBase(80, 80, facing, size, drawSize));
      g.setTransform(1, 0, 0, 1, 0, 0);
      g.globalCompositeOperation = 'source-atop';
      g.fillStyle = typeof opt.tint === 'function' ? opt.tint(g) : opt.tint;
      g.fillRect(0, 0, 160, 160);
      g.globalCompositeOperation = 'source-over';
      ctx.save();
      ctx.drawImage(tintBuf, x - 80, y - 80);
      ctx.restore();
    } else {
      ctx.save();
      doDraw(ctx, base);
      ctx.restore();
      ctx.setTransform(1, 0, 0, 1, 0, 0); // rig.draw leaves a leftover transform; reset to identity THEN
      // NO — the caller may have a camera transform! We must not reset to identity.
    }
    // rig.draw uses setTransform and leaves it dirty. Restore to whatever the caller had
    // by wrapping EVERYTHING in ctx.save/restore. Let me do a final clean implementation:
    return true;
  }

  // Redefine draw cleanly — the function above is messy. Replace via assignment after.
  function drawClean(ctx, charId, x, y, st, opt) {
    const rig = rigs[charId];
    if (!rig) return false;
    opt = opt || {};
    st = st || {};
    pose(rig, st);
    rig.solve();
    const size = rig.def.size[0];
    const facing = st.facing || 1;
    const drawSize = opt.size || 66;
    const flicker = st.invuln > 0 && Math.floor(st.invuln * 18) % 2 === 0;
    const alpha = flicker ? 0.55 : 1;

    function paint(c, b, aMul, withGear) {
      const prev = c.globalAlpha;
      c.globalAlpha = prev * aMul;
      rig.draw(c, b, true); // [AUDITFIX] PERF-13 复用已解算骨骼矩阵
      if (withGear && !opt.skipGear) drawGear(c, rig, b, st, facing);
      if (withGear && !opt.skipHalo) drawUltHalo(c, rig, b, st);
      c.globalAlpha = prev;
    }

    // Weapons parented to body: drawn on the live ctx (not tinted with the body)
    function weapons(c, b) {
      if (!opt.skipWeapons) drawWeapons(c, rig, b, st, facing);
    }

    const s = (drawSize) / size;
    const liveBase = ctx.getTransform().translate(x, y).scale((facing || 1) * s, s).translate(-size / 2, -size / 2);
    ctx.save();
    if (opt.tint) {
      const g = getTint();
      g.setTransform(1, 0, 0, 1, 0, 0);
      g.globalAlpha = 1;
      g.globalCompositeOperation = 'source-over';
      g.clearRect(0, 0, 160, 160);
      paint(g, heroBase(80, 80, facing, size, drawSize), alpha, false);
      g.setTransform(1, 0, 0, 1, 0, 0);
      g.globalCompositeOperation = 'source-atop';
      g.fillStyle = typeof opt.tint === 'function' ? opt.tint(g) : opt.tint;
      g.fillRect(0, 0, 160, 160);
      g.globalCompositeOperation = 'source-over';
      ctx.drawImage(tintBuf, x - 80, y - 80);
      if (!opt.skipGear) {
        const prev = ctx.globalAlpha;
        ctx.globalAlpha = prev * alpha;
        drawGear(ctx, rig, liveBase, st, facing);
        if (!opt.skipHalo) drawUltHalo(ctx, rig, liveBase, st);
        ctx.globalAlpha = prev;
      }
      weapons(ctx, liveBase);
    } else {
      paint(ctx, liveBase, alpha, true);
      weapons(ctx, liveBase);
    }
    ctx.restore();
    return true;
  }

  const api = {
    load, has, ready: false, rigs, pose,
    draw: drawClean,
    attachBone,
    CHAR_IDS
  };
  G.PotatoGameRig = api;
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => { load(); });
  } else {
    load();
  }
})(typeof window !== 'undefined' ? window : globalThis);
