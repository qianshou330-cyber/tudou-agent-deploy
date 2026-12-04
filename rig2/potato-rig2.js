/*!
 * [RIG2] 《土豆特工》9 层部件化角色程序动画引擎
 * 渲染顺序（从底到顶）：
 *   1. back（背部挂件）→ 2. hair_back（后发）→ 3. body（光头身体+肤色）
 *   4. foot_l / foot_r（左右独立脚）→ 5. clothes（上衣/服装）
 *   6. face（6 种动态表情）→ 7. face_acc（面部饰品）
 *   8a. hair_front（前发/刘海）→ 8b. head_acc（头饰/帽子）
 *   9. hands（独立浮动小圆手 + 武器 360° 瞄准，支持 1–6 把武器环绕与独臂特例）
 */
(function (global) {
  'use strict';

  const SKIN_TINTS = {
    normal: null,
    vampire: { color: '#f1e4e8', alpha: 0.48 },
    chili:   { color: '#ef4444', alpha: 0.42 },
    frost:   { color: '#38bdf8', alpha: 0.44 },
    gold:    { color: '#facc15', alpha: 0.46 }
  };

  // 死亡部件四散的确定性初速度方向（按层）
  const DEATH_VEL = {
    back:       [-125, -140, -5.2],
    hair_back:  [-65,  -175, -3.4],
    body:       [12,   -95,   2.1],
    foot_l:     [-105, -55,  -6.8],
    foot_r:     [110,  -50,   6.4],
    clothes:    [-25,  -125, -2.5],
    face:       [35,   -185,  4.8],
    face_acc:   [130,  -165,  7.5],
    hair_front: [55,   -215,  5.6],
    head_acc:   [-15,  -245, -8.2],
    hand_l:     [-155, -110, -7.2],
    hand_r:     [155,  -115,  7.2]
  };

  const cache = Object.create(null);
  const tintCache = new Map();

  function loadChar(baseUrl, id, resTag) {
    const key = id + '@' + (resTag || '2x');
    if (cache[key]) return cache[key].promise;
    const rec = { id, res: resTag || '2x', ready: false, def: null, img: null, promise: null };
    cache[key] = rec;
    const dir = baseUrl.replace(/\/$/, '') + '/' + id + '/';
    rec.promise = fetch(dir + 'rig2.json')
      .then(r => { if (!r.ok) throw new Error('rig2 json ' + r.status); return r.json(); })
      .then(def => new Promise((resolve, reject) => {
        rec.def = def;
        const im = new Image();
        im.onload = () => {
          rec.img = im;
          rec.ready = true;
          resolve(rec);
        };
        im.onerror = () => reject(new Error('rig2 img err: ' + id));
        im.src = dir + (rec.res === '1x' ? def.atlas['1x'] : def.atlas['2x']);
      }));
    return rec.promise;
  }

  function getChar(id, resTag) {
    const rec = cache[id + '@' + (resTag || '2x')];
    return (rec && rec.ready) ? rec : null;
  }

  function getTintedPart(rec, frameName, tintKey, flashWhite) {
    const f = rec.def.frames[frameName];
    if (!f) return null;
    const sc = rec.res === '1x' ? 0.5 : 1;
    const sx = Math.round(f.x * sc), sy = Math.round(f.y * sc);
    const sw = Math.max(1, Math.round(f.w * sc)), sh = Math.max(1, Math.round(f.h * sc));
    const ck = rec.id + '|' + rec.res + '|' + frameName + '|' + (tintKey || '') + '|' + (flashWhite ? 'W' : '0');
    let cv = tintCache.get(ck);
    if (cv) return cv;
    if (tintCache.size > 160) tintCache.clear();
    cv = document.createElement('canvas');
    cv.width = sw; cv.height = sh;
    const g = cv.getContext('2d');
    g.drawImage(rec.img, sx, sy, sw, sh, 0, 0, sw, sh);
    if (flashWhite) {
      g.globalCompositeOperation = 'source-atop';
      g.fillStyle = 'rgba(255,255,255,0.52)';
      g.fillRect(0, 0, sw, sh);
      g.globalCompositeOperation = 'source-over';
    } else if (tintKey && SKIN_TINTS[tintKey]) {
      const tk = SKIN_TINTS[tintKey];
      g.globalCompositeOperation = 'source-atop';
      g.globalAlpha = tk.alpha;
      g.fillStyle = tk.color;
      g.fillRect(0, 0, sw, sh);
      g.globalAlpha = 1;
      g.globalCompositeOperation = 'source-over';
    }
    tintCache.set(ck, cv);
    return cv;
  }

  function drawFrame(ctx, rec, frameName, ox, oy, rot, sxMul, syMul, opt) {
    const f = rec.def.frames[frameName];
    if (!f) return;
    const sc = rec.res === '1x' ? 0.5 : 1;
    const dw = f.w, dh = f.h;
    const ax = (f.anchor ? f.anchor[0] : 0.5) * dw;
    const ay = (f.anchor ? f.anchor[1] : 0.5) * dh;
    const px = (f.offset ? f.offset[0] : 0) + (ox || 0);
    const py = (f.offset ? f.offset[1] : 0) + (oy || 0);

    ctx.save();
    ctx.translate(px, py);
    if (rot) ctx.rotate(rot);
    if (sxMul !== 1 || syMul !== 1) ctx.scale(sxMul || 1, syMul || 1);

    const flash = !!(opt && opt.flashWhite);
    const tint = (frameName === 'body' && opt && opt.skinTint) ? opt.skinTint : null;
    if (flash || (tint && SKIN_TINTS[tint])) {
      const cv = getTintedPart(rec, frameName, tint, flash);
      if (cv) ctx.drawImage(cv, -ax, -ay, dw, dh);
    } else {
      ctx.drawImage(
        rec.img,
        Math.round(f.x * sc), Math.round(f.y * sc),
        Math.max(1, Math.round(f.w * sc)), Math.max(1, Math.round(f.h * sc)),
        -ax, -ay, dw, dh
      );
    }
    ctx.restore();
  }

  /**
   * 绘制单个 RIG2 角色（在 384×384 逻辑空间内缩放到 size 像素）
   * opt: {
   *   size: 66,          // 目标绘制像素尺寸
   *   state: 'idle'|'walk'|'hit'|'crit'|'happy'|'lowhp'|'death'|'victory',
   *   t: 0,              // 动画时间（秒）
   *   facing: 1|-1,      // 朝向（1=右，-1=左）
   *   hitDir: 1|-1,      // 受击方向
   *   skinTint: 'normal'|'chili'|'frost'|'gold'|'vampire',
   *   hideBangs: false,  // 头盔隐藏前发标记
   *   weapons: [{ angle: 0, img: Image, w: 68, h: 36, recoil: 0 }], // 0..6 把武器
   *   showShadow: true
   * }
   */
  function draw(ctx, rec, x, y, opt) {
    if (!rec || !rec.ready || !rec.def) return false;
    opt = opt || {};
    const size = opt.size || 66;
    const st = opt.state || 'idle';
    const t = opt.t || 0;
    const facing = opt.facing === -1 ? -1 : 1;
    const rigScale = size / (rec.def.rigSpace || 384);
    const F = rec.def.frames;

    // 1. 计算程序动画变形参数
    let bodyY = 0, bodyRot = 0, sqX = 1, sqY = 1;
    let footLY = 0, footRY = 0, footLX = 0, footRX = 0, footLRot = 0, footRRot = 0;
    let sway = 0, flashWhite = false;
    let faceName = 'face_normal';

    if (st === 'idle') {
      const b = Math.sin(t * 3.4);
      bodyY = b * 4.5;
      sqX = 1 + b * 0.028;
      sqY = 1 - b * 0.028;
      sway = Math.sin(t * 2.2) * 0.05;
    } else if (st === 'walk') {
      const ph = t * 11.5;
      const hop = Math.abs(Math.sin(ph));
      bodyY = -hop * 14;
      bodyRot = Math.sin(ph) * 0.085;
      sqX = 1 - hop * 0.06 + (1 - hop) * 0.05;
      sqY = 1 + hop * 0.07 - (1 - hop) * 0.04;
      const sL = Math.sin(ph), sR = Math.sin(ph + Math.PI);
      footLX = sL * 16; footLY = -Math.max(0, sL) * 20; footLRot = sL * 0.28;
      footRX = sR * 16; footRY = -Math.max(0, sR) * 20; footRRot = sR * 0.28;
      sway = -Math.sin(ph - 0.65) * 0.14;
    } else if (st === 'hit') {
      const dir = opt.hitDir || -facing;
      bodyY = -4;
      bodyRot = dir * 0.16;
      sqX = 1.15; sqY = 0.86;
      flashWhite = (opt.flash !== false) && ((t % 0.18) < 0.09);
      faceName = F.face_hurt ? 'face_hurt' : 'face_normal';
      sway = -dir * 0.18;
    } else if (st === 'crit') {
      const p = Math.sin(Math.min(1, t * 4) * Math.PI);
      bodyY = -8 * p;
      sqX = 1.07; sqY = 0.96;
      faceName = F.face_crit ? 'face_crit' : 'face_normal';
      sway = 0.08;
    } else if (st === 'happy') {
      const hop = Math.abs(Math.sin(t * 6.5));
      bodyY = -hop * 16;
      sqX = 1 + (1 - hop) * 0.05;
      sqY = 1 + hop * 0.06;
      faceName = F.face_happy ? 'face_happy' : 'face_normal';
      sway = Math.sin(t * 5) * 0.09;
    } else if (st === 'lowhp') {
      bodyY = Math.sin(t * 4.2) * 3;
      bodyRot = Math.sin(t * 28) * 0.028;
      faceName = F.face_sweat ? 'face_sweat' : 'face_normal';
      sway = Math.sin(t * 9) * 0.05;
    } else if (st === 'victory') {
      const cyc = (t % 1.1) / 1.1;
      const jump = Math.sin(cyc * Math.PI);
      bodyY = -jump * 42;
      bodyRot = cyc < 0.7 ? (cyc / 0.7) * Math.PI * 2 : 0;
      sqX = 1 - jump * 0.08;
      sqY = 1 + jump * 0.10;
      footLY = -jump * 10; footRY = -jump * 10;
      faceName = F.face_happy ? 'face_happy' : 'face_normal';
      sway = Math.sin(t * 8) * 0.15;
    } else if (st === 'death') {
      faceName = F.face_ko ? 'face_ko' : 'face_normal';
    }

    ctx.save();
    ctx.translate(x, y);
    ctx.scale(rigScale, rigScale);

    // 地面投影（死亡后期淡出）
    if (opt.showShadow !== false) {
      const shAlpha = st === 'death' ? Math.max(0, 0.36 * (1 - t * 1.4)) : 0.34;
      const shScale = Math.max(0.55, 1 + bodyY / 160);
      if (shAlpha > 0.01) {
        ctx.save();
        ctx.fillStyle = `rgba(12,10,18,${shAlpha.toFixed(3)})`;
        ctx.beginPath();
        ctx.ellipse(0, 108, 72 * shScale, 20 * shScale, 0, 0, Math.PI * 2);
        ctx.fill();
        ctx.restore();
      }
    }

    // 死亡状态：全部 9 层部件按物理初速度四散弹飞！
    if (st === 'death') {
      const dt = Math.max(0, Math.min(1.2, t));
      const gAcc = 460;
      const alpha = dt > 0.65 ? Math.max(0, 1 - (dt - 0.65) / 0.45) : 1;
      ctx.globalAlpha = alpha;
      const order = ['back', 'hair_back', 'body', 'foot_l', 'foot_r', 'clothes', faceName, 'face_acc', 'hair_front', 'head_acc', 'hand_l', 'hand_r'];
      for (let i = 0; i < order.length; i++) {
        const pn = order[i];
        if (!F[pn]) continue;
        const vk = pn.startsWith('face') ? 'face' : pn;
        const v = DEATH_VEL[vk] || [0, -120, 3];
        const dx = v[0] * dt;
        const dy = v[1] * dt + 0.5 * gAcc * dt * dt;
        const rot = v[2] * dt;
        drawFrame(ctx, rec, pn, dx, dy, rot, 1, 1, { skinTint: opt.skinTint });
      }
      ctx.restore();
      return true;
    }

    // 主体 1..8b 层（按 facing 左右翻转；手和武器在外部世界朝向绘制，不随身体翻转）
    ctx.save();
    ctx.scale(facing, 1);

    const drawOpt = { flashWhite, skinTint: opt.skinTint };

    // 1. 背部挂件 Back（受走路延迟摆动）
    if (F.back) {
      ctx.save();
      ctx.translate(0, bodyY);
      ctx.rotate(bodyRot + sway * 1.3);
      ctx.scale(sqX, sqY);
      drawFrame(ctx, rec, 'back', 0, 0, 0, 1, 1, drawOpt);
      ctx.restore();
    }
    if (F.bracer && F.bracer.layer === 'back') {
      ctx.save();
      ctx.translate(0, bodyY);
      ctx.rotate(bodyRot);
      ctx.scale(sqX, sqY);
      drawFrame(ctx, rec, 'bracer', 0, 0, 0, 1, 1, drawOpt);
      ctx.restore();
    }

    // 2. 后发 Hair_Back（带延迟飘动）
    if (F.hair_back) {
      ctx.save();
      ctx.translate(0, bodyY);
      ctx.rotate(bodyRot + sway);
      ctx.scale(sqX, sqY);
      drawFrame(ctx, rec, 'hair_back', 0, 0, 0, 1, 1, drawOpt);
      ctx.restore();
    }

    // 3. 身体 Body（光头土豆 + 可换肤色）
    ctx.save();
    ctx.translate(0, bodyY);
    ctx.rotate(bodyRot);
    ctx.scale(sqX, sqY);
    drawFrame(ctx, rec, 'body', 0, 0, 0, 1, 1, drawOpt);
    ctx.restore();

    // 4. 腿/脚 Feet（左右独立分层交替迈步）
    if (F.foot_l) drawFrame(ctx, rec, 'foot_l', footLX, footLY, footLRot, 1, 1, drawOpt);
    if (F.foot_r) drawFrame(ctx, rec, 'foot_r', footRX, footRY, footRRot, 1, 1, drawOpt);

    // 5. 服装 Clothes
    ctx.save();
    ctx.translate(0, bodyY);
    ctx.rotate(bodyRot);
    ctx.scale(sqX, sqY);
    if (F.clothes) drawFrame(ctx, rec, 'clothes', 0, 0, 0, 1, 1, drawOpt);

    // 6. 表情/五官 Face
    if (F[faceName]) drawFrame(ctx, rec, faceName, 0, 0, 0, 1, 1, drawOpt);

    // 7. 面部饰品 Face_Acc
    if (F.face_acc) drawFrame(ctx, rec, 'face_acc', 0, 0, 0, 1, 1, drawOpt);

    // 8a. 前发/刘海 Hair_Front
    if (F.hair_front && !opt.hideBangs) drawFrame(ctx, rec, 'hair_front', 0, 0, 0, 1, 1, drawOpt);

    // 8b. 头饰 Head_Acc
    if (F.head_acc) drawFrame(ctx, rec, 'head_acc', 0, 0, 0, 1, 1, drawOpt);

    ctx.restore(); // body transform
    ctx.restore(); // facing flip

    // 9. 武器与双手 Hands（D33：每把武器配 1 只浮动小手球，360° 瞄准旋转；独臂特工仅显示 1 只手）
    const weapons = opt.weapons || [];
    const oneArm = !!rec.def.oneArm;
    const handFrameL = F.hand_l ? 'hand_l' : (F.hand_r ? 'hand_r' : null);
    const handFrameR = F.hand_r ? 'hand_r' : (F.hand_l ? 'hand_l' : null);
    const handFloat = Math.sin(t * 4.8) * 6;

    if (weapons.length === 0) {
      // 无武器展示态（大厅/胜利/和平/小怪）：
      if ((st === 'happy' || st === 'victory') && F.hand_peace) {
        drawFrame(ctx, rec, 'hand_peace', 0, bodyY + handFloat - 12, Math.sin(t * 7) * 0.14, facing, 1, drawOpt);
        if (!oneArm && handFrameL) drawFrame(ctx, rec, handFrameL, 0, bodyY - handFloat, 0, facing, 1, drawOpt);
      } else {
        if (!oneArm && handFrameL) drawFrame(ctx, rec, handFrameL, 0, bodyY + handFloat, 0, facing, 1, drawOpt);
        if (handFrameR) drawFrame(ctx, rec, handFrameR, 0, bodyY - handFloat, 0, facing, 1, drawOpt);
      }
    } else {
      const count = oneArm ? 1 : Math.min(6, weapons.length);
      for (let i = 0; i < count; i++) {
        const wp = weapons[i] || {};
        const aim = wp.angle || 0;
        let hx, hy;
        if (count === 1) {
          hx = facing * 96;
          hy = bodyY + 14 + handFloat;
        } else if (count === 2) {
          hx = (i === 0 ? -96 : 96);
          hy = bodyY + 14 + (i === 0 ? handFloat : -handFloat);
        } else {
          // 3–6 把武器环绕身体一圈，保持清晰间距
          const slotAng = (i / count) * Math.PI * 2 - Math.PI * 0.5;
          hx = Math.cos(slotAng) * 126;
          hy = bodyY + Math.sin(slotAng) * 102 + Math.sin(t * 4.5 + i * 1.3) * 5;
        }
        const recoil = wp.recoil || 0;
        const rx = hx - Math.cos(aim) * recoil;
        const ry = hy - Math.sin(aim) * recoil;
        const hf = (rx < 0 && handFrameL) ? handFrameL : handFrameR;

        ctx.save();
        ctx.translate(rx, ry);
        ctx.rotate(aim);
        const flipW = Math.cos(aim) < 0 ? -1 : 1;
        if (flipW < 0) ctx.scale(1, -1);

        // 先画武器（略靠前），再叠抓握的小圆手球
        if (wp.img && wp.img.complete && wp.img.naturalWidth > 0) {
          const ww = wp.w || 92, wh = wp.h || 56;
          ctx.drawImage(wp.img, -ww * 0.32, -wh * 0.5, ww, wh);
        } else if (wp.color) {
          // 兜底矢量枪形
          ctx.fillStyle = wp.color;
          ctx.strokeStyle = '#141118';
          ctx.lineWidth = 6;
          ctx.beginPath();
          ctx.roundRect(-14, -12, 64, 24, 8);
          ctx.fill(); ctx.stroke();
        }
        if (hf) {
          const f = F[hf];
          const sc = rec.res === '1x' ? 0.5 : 1;
          const hw = f.w * 0.82, hh = f.h * 0.82;
          ctx.drawImage(
            rec.img,
            Math.round(f.x * sc), Math.round(f.y * sc),
            Math.max(1, Math.round(f.w * sc)), Math.max(1, Math.round(f.h * sc)),
            -hw * 0.5, -hh * 0.5, hw, hh
          );
        }
        ctx.restore();
      }
    }

    ctx.restore();
    return true;
  }

  global.PotatoRig2 = {
    VER: 'rig2-0.1',
    SKIN_TINTS,
    loadChar,
    getChar,
    draw,
    cache
  };
})(typeof window !== 'undefined' ? window : globalThis);
