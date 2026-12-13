/* PotatoRig — tiny 2D bone runtime + procedural anims for 土豆特工 (Canvas2D, no deps, ~10KB)
 * Rig def: bones (name,parent,pivot,part) + parts (png, rest position) in a shared rest space.
 * Each bone has local {dx,dy,rot,sx,sy}; world = parent · T(pivot+d) · R · S · T(-pivot).
 * The tail is drawn as vertical slices with a per-column offset so it bends like cloth.
 */
(function (G) {
  'use strict';
  const TAU = Math.PI * 2;

  class Spring { // damped spring, semi-implicit Euler with substeps
    constructor(k = 300, d = 14, x = 0) { this.k = k; this.d = d; this.x = x; this.v = 0; this.t = x; }
    kick(v) { this.v += v; return this; }
    step(dt) {
      const n = Math.max(1, Math.ceil(dt / (1 / 240))), h = dt / n;
      for (let i = 0; i < n; i++) { this.v += (-this.k * (this.x - this.t) - this.d * this.v) * h; this.x += this.v * h; }
      return this.x;
    }
  }

  class PotatoRig {
    constructor(def, images) {
      this.def = def; this.img = images;
      this.bones = {}; this.order = [];
      for (const b of def.bones) {
        const bone = { ...b, dx: 0, dy: 0, rot: 0, sx: 1, sy: 1, hidden: false, alpha: 1, world: null };
        this.bones[b.name] = bone; this.order.push(bone);
      }
      this.drawList = this.order.filter(b => b.part).sort((a, b) => def.parts[a.part].z - def.parts[b.part].z);
      this.tailBend = { curl: 0, wave: 0, phase: 0, lift: 0 };
      this.extra = null; // callback(ctx, rig) drawn in face space (expressions)
    }
    reset() { for (const b of this.order) { b.dx = b.dy = b.rot = 0; b.sx = b.sy = 1; b.hidden = false; b.alpha = 1; } }
    solve() {
      for (const b of this.order) { // def order is parent-first
        const p = b.parent ? this.bones[b.parent].world : new DOMMatrix();
        const [px, py] = b.pivot;
        b.world = p.translate(px + b.dx, py + b.dy).rotate(b.rot * 180 / Math.PI).scale(b.sx, b.sy).translate(-px, -py);
      }
    }
    point(bone, x, y) { return new DOMPoint(x, y).matrixTransform(this.bones[bone].world); }
    draw(ctx, base, skipSolve) { // base: DOMMatrix mapping rig space -> canvas [AUDITFIX]
      if (!skipSolve) this.solve();
      for (const b of this.drawList) {
        if (b.name === 'mouth' && this.extra) { ctx.setTransform(base.multiply(this.bones.face.world)); this.extra(ctx, this); }
        if (b.hidden) continue;
        const part = this.def.parts[b.part], im = this.img[b.part];
        if (!im) continue;
        const m = base.multiply(b.world);
        ctx.setTransform(m);
        ctx.globalAlpha = b.alpha;
        if (b.name === 'tail') this.drawTail(ctx, im, part, b);
        else ctx.drawImage(im, part.x, part.y, part.w, part.h);
        ctx.globalAlpha = 1;
      }
    }
    drawTail(ctx, im, part, b) {
      // slice columns; offset each by bend(d) where d = distance from the knot (pivot) toward the tip (left)
      const tb = this.tailBend, L = part.w, piv = b.pivot[0], step = 3;
      for (let sx = 0; sx < part.w; sx += step) {
        const w = Math.min(step, part.w - sx);
        const d = Math.max(0, piv - (part.x + sx + w / 2)), u = d / L;
        const off = tb.curl * u * u * L * 0.6 + tb.wave * Math.sin(u * 5.2 - tb.phase) * u * 26 + tb.lift * u * L * 0.25;
        ctx.drawImage(im, sx, 0, w + 0.75, part.h, part.x + sx, part.y + off, w + 0.75, part.h);
      }
    }
    drawBones(ctx, base) {
      this.solve(); ctx.save();
      for (const b of this.order) {
        const p = new DOMPoint(b.pivot[0], b.pivot[1]).matrixTransform(base.multiply(b.world));
        if (b.parent) {
          const pb = this.bones[b.parent];
          const q = new DOMPoint(pb.pivot[0], pb.pivot[1]).matrixTransform(base.multiply(pb.world));
          ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.strokeStyle = 'rgba(56,240,255,.9)'; ctx.lineWidth = 2.5;
          ctx.beginPath(); ctx.moveTo(q.x, q.y); ctx.lineTo(p.x, p.y); ctx.stroke();
        }
        ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.fillStyle = '#ffde59'; ctx.strokeStyle = '#120605'; ctx.lineWidth = 2;
        ctx.beginPath(); ctx.arc(p.x, p.y, 5, 0, TAU); ctx.fill(); ctx.stroke();
      }
      ctx.restore();
    }
  }

  // ---------- procedural animation controller ----------
  const INK = '#120605';
  function ink(ctx, w) { ctx.strokeStyle = INK; ctx.lineWidth = w; ctx.lineCap = 'round'; ctx.lineJoin = 'round'; }

  class PotatoAnimator {
    constructor(rig, mode = 'idle', seed = 1) {
      this.rig = rig; this.mode = mode; this.t = 0; this.seed = seed;
      this.sq = new Spring(420, 11, 0);        // squash (+ = wide/short)
      this.kx = new Spring(260, 16, 0);        // knockback x
      this.lean = new Spring(200, 12, 0);      // body tilt
      this.tailR = new Spring(90, 6, 0);       // tail swing (secondary)
      this.tailC = new Spring(60, 5, 0);       // tail curl
      this.gunK = new Spring(900, 28, 0);      // gun recoil distance
      this.gunR = new Spring(700, 20, 0);      // gun muzzle climb
      this.armK = new Spring(500, 18, 0);
      this.flash = 0; this.squint = 0; this.blink = 0; this.nextBlink = 1.2 + (seed % 3) * 0.7; this.blinkT = -1;
      this.shake = 0; this.events = []; this.prevHop = 0; this.fireT = 0; this.shot = 0; this.hitT = 99;
      rig.extra = (ctx) => this.drawFace(ctx);
    }
    setMode(m) { this.mode = m; this.t = 0; this.hitT = 99; this.nextShot = null; }
    hit() { this.hitT = 0; this.sq.kick(9); this.kx.kick(-2600); this.lean.kick(-5); this.tailR.kick(-6); this.tailC.kick(-5); this.flash = 1; this.shake = 10; this.events.push({ type: 'hit' }); }
    fire() {
      this.gunK.kick(-1500); this.gunR.kick(-14); this.armK.kick(-6); this.sq.kick(2.2); this.lean.kick(-1.6); this.tailR.kick(-1.5);
      this.shake = Math.max(this.shake, 4); this.events.push({ type: 'shot', t: 0 });
    }
    update(dt) {
      this.t += dt; const t = this.t, r = this.rig, B = r.bones, m = this.mode;
      r.reset();
      let hop = 0, phase = 0, bodyDy = 0;
      // --- mode drivers
      if (m === 'walk') {
        phase = t * 2 * Math.PI * 1.9; // ~1.9 steps per second per foot
        hop = Math.abs(Math.sin(phase));
        // landing impulse → squash spring (overshoot gives the jelly wobble)
        if (this.prevHop > 0.15 && hop < this.prevHop && hop < 0.12 && !this.landed) { this.sq.kick(5.5); this.landed = true; this.tailR.kick(2.5); }
        if (hop > 0.3) this.landed = false;
        this.prevHop = hop;
        this.sq.t = -hop * 0.10;                 // stretch on the way up
        bodyDy = -hop * 46;
        this.lean.t = 0.07 + Math.sin(phase) * 0.06;
        this.tailR.t = 0.10; this.tailC.t = 0.10 + hop * 0.12;
      } else if (m === 'hit') {
        if (t > 0.35 && (this.hitT > 1.25)) this.hit();
        this.sq.t = 0; this.lean.t = 0; this.tailR.t = 0; this.tailC.t = 0;
      } else if (m === 'fire') {
        // SMG bursts: 5 shots ~12/s, then a short pause
        if (this.nextShot == null) { this.nextShot = 0.25; this.burstN = 0; }
        while (t >= this.nextShot) { this.fire(); this.burstN++; if (this.burstN >= 5) { this.burstN = 0; this.nextShot += 0.62; } else this.nextShot += 0.085; }
        this.sq.t = 0; this.lean.t = -0.02; this.tailR.t = 0.02; this.tailC.t = 0.03;
      } else { this.sq.t = 0; this.lean.t = 0; this.tailR.t = 0; this.tailC.t = 0; }
      this.hitT += dt;
      // --- springs
      const sq = this.sq.step(dt) * 0.045, kx = this.kx.step(dt), lean = this.lean.step(dt);
      const tr = this.tailR.step(dt), tc = this.tailC.step(dt);
      const gk = this.gunK.step(dt) * 0.02, gr = this.gunR.step(dt) * 0.01, ak = this.armK.step(dt) * 0.01;
      const breathe = Math.sin(t * 3.1 + this.seed) * 0.018;
      // --- body
      B.root.dx = kx * 0.12;
      B.body.dy = bodyDy;
      B.body.sx = 1 + sq + breathe; B.body.sy = 1 - sq * 1.1 - breathe;
      B.body.rot = lean;
      // --- feet (alternate)
      if (m === 'walk') {
        const s = Math.sin(phase);
        B.foot_l.dy = -Math.max(0, s) * 26; B.foot_l.rot = -Math.max(0, s) * 0.45 + 0.05;
        B.foot_r.dy = -Math.max(0, -s) * 26; B.foot_r.rot = Math.max(0, -s) * 0.45 - 0.05;
        B.arm_l.rot = Math.sin(phase + Math.PI) * 0.35; B.arm_r.rot = Math.sin(phase) * 0.30 + 0.05;
      } else if (m === 'hit') {
        const h = this.hitT, e = Math.exp(-h * 7);
        B.arm_l.rot = -0.9 * e * Math.cos(h * 18); B.arm_r.rot = 0.9 * e * Math.cos(h * 18);
        B.foot_l.rot = -0.3 * e; B.foot_r.rot = 0.3 * e;
      } else if (m === 'fire') {
        B.arm_r.rot = 0.52 + ak; B.arm_r.dx = gk * 0.25;
        B.gun.rot = -0.52 + gr; B.gun.dx = gk; 
        B.arm_l.rot = Math.sin(t * 2.2) * 0.06;
      } else {
        B.arm_l.rot = Math.sin(t * 2.0) * 0.07; B.arm_r.rot = -Math.sin(t * 2.0) * 0.07;
      }
      B.gun.hidden = m !== 'fire';
      // --- tail: swing + curl + travelling wave (cloth-like)
      B.tail.rot = tr * 0.12 + Math.sin(t * 5.5) * 0.03;
      r.tailBend.curl = tc * 0.6 + Math.sin(t * 3.3) * 0.04;
      r.tailBend.wave = (m === 'walk' ? 1.1 : 0.55) + (m === 'hit' ? Math.exp(-this.hitT * 4) * 1.5 : 0);
      r.tailBend.phase = t * (m === 'walk' ? 12 : 7);
      r.tailBend.lift = -bodyDy / 46 * 0.25;
      // --- face
      this.blinkT = this.blinkT >= 0 ? this.blinkT + dt : this.blinkT;
      if (t > this.nextBlink && this.blinkT < 0) { this.blinkT = 0; }
      if (this.blinkT >= 0) { const bt = this.blinkT / 0.16; this.blink = bt < 0.45 ? bt / 0.45 : Math.max(0, 1 - (bt - 0.45) / 0.55); if (bt >= 1) { this.blinkT = -1; this.blink = 0; this.nextBlink = t + 2.2 + ((this.seed * 7 + Math.floor(t)) % 3) * 0.6; } }
      this.squint = m === 'hit' ? (this.hitT < 0.42 ? 1 : 0) : 0;
      const fireSquint = m === 'fire' ? 1 : 0;
      B.face.dy = -bodyDy * 0.04 + (m === 'walk' ? hop * 4 : 0);
      for (const e of ['eye_l', 'eye_r']) { B[e].sy = Math.max(0.1, 1 - this.blink * 0.9) * (fireSquint ? 0.82 : 1); B[e].hidden = this.squint > 0 || this.blink > 0.55; }
      const hb = this.squint ? 1 : 0;
      B.brow_l.dy = -hb * 9 + fireSquint * 4; B.brow_r.dy = -hb * 9 + fireSquint * 4;
      B.brow_l.rot = hb * -0.35 + fireSquint * 0.12; B.brow_r.rot = hb * 0.35 - fireSquint * 0.12;
      B.mouth.hidden = this.squint > 0; B.mouth.sx = fireSquint ? 1.15 : 1;
      // --- flash & shake decay
      this.flash = Math.max(0, this.flash - dt * 10);
      this.shake = Math.max(0, this.shake - dt * 60);
      for (const ev of this.events) ev.t = (ev.t || 0) + dt;
      this.events = this.events.filter(ev => ev.t < 0.6);
    }
    drawFace(ctx) { // painted-in expressions, in face space (rig px)
      if (this.squint) {
        ink(ctx, 11);
        ctx.beginPath(); ctx.moveTo(408, 306); ctx.lineTo(440, 324); ctx.lineTo(408, 342); ctx.stroke(); // >
        ctx.beginPath(); ctx.moveTo(606, 296); ctx.lineTo(574, 314); ctx.lineTo(606, 332); ctx.stroke(); // <
        // open "ouch" mouth
        ctx.save(); ctx.translate(508, 356); ctx.rotate(-0.06);
        ctx.fillStyle = '#4a1414'; ink(ctx, 8);
        ctx.beginPath(); ctx.ellipse(0, 0, 22, 17, 0, 0, TAU); ctx.fill(); ctx.stroke();
        ctx.fillStyle = '#d9616b'; ctx.beginPath(); ctx.ellipse(0, 8, 11, 6, 0, 0, Math.PI); ctx.fill();
        ctx.restore();
      } else if (this.blink > 0.55) {
        ink(ctx, 9);
        ctx.beginPath(); ctx.moveTo(405, 326); ctx.quadraticCurveTo(426, 334, 448, 326); ctx.stroke();
        ctx.beginPath(); ctx.moveTo(568, 314); ctx.quadraticCurveTo(590, 322, 612, 314); ctx.stroke();
      }
    }
  }

  G.PotatoRig = PotatoRig; G.PotatoAnimator = PotatoAnimator; G.PotatoSpring = Spring;
})(typeof window !== 'undefined' ? window : globalThis);
