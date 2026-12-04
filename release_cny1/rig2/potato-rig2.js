/*!
 * [RIG2] 《土豆特工》9 层部件化角色程序动画引擎
 * 渲染顺序（从底到顶）：
 *   1. back（背部挂件）→ 2. hair_back（后发）→ 3. foot_l / foot_r（左右独立脚，在身体后方自然探出）
 *   4. body（统一光头身体+换肤色）→ 5. clothes（贴身服装）→ 6. face（6 种动态表情）
 *   7. face_acc（面部饰品）→ 8a. hair_front（前发/刘海）→ 8b. head_acc（头饰/帽子/宠物）
 *   9. hands（独立浮动小圆手 + 武器 360° 瞄准，支持 1–6 把武器环绕与独臂特例）
 *
 * 动画特性（含 P1-① 脚底原点 + 面积守恒呼吸 + 待机/走路平滑过渡）：
 *   - 主体缩放与摇摆以脚底中心（FOOT_PIVOT_Y=98）为变形原点，呼吸/压扁不浮空；
 *   - 待机呼吸严格面积守恒：sqY = 1 + sin(t*4.5)*0.04, sqX = 1 / sqY；
 *   - 停步时走路摇摆与颠簸在 ~0.12s 内平滑插值归零（blendWalk），杜绝突兀跳回；
 *   - 支持 opt.overrides 跨图集动态叠穿任意部件（局内 16 件道具外观 + 2027 羊年全员通用皮肤）。
 */
(function (global) {
  'use strict';

  const FOOT_PIVOT_Y = 98; // rigSpace=240 下脚底/影子接触线纵坐标

  const SKIN_TINTS = {
    normal: null,
    vampire: { color: '#f1e4e8', alpha: 0.48 },
    chili:   { color: '#ef4444', alpha: 0.42 },
    frost:   { color: '#38bdf8', alpha: 0.44 },
    gold:    { color: '#facc15', alpha: 0.48 }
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
    const rec = { id, res: resTag || '2x', ready: false, failed: false, def: null, img: null, promise: null };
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
        im.onerror = () => { rec.failed = true; reject(new Error('rig2 img err: ' + id)); };
        im.src = dir + (rec.res === '1x' ? def.atlas['1x'] : def.atlas['2x']);
      }))
      .catch(err => { rec.failed = true; throw err; });
    return rec.promise;
  }

  function getChar(id, resTag) {
    const rec = cache[id + '@' + (resTag || '2x')];
    return (rec && rec.ready) ? rec : null;
  }

  function clearCache() {
    for (const k of Object.keys(cache)) delete cache[k];
    tintCache.clear();
  }

  function blendWalk(ent, moving, dt) {
    if (!ent) return moving ? 1 : 0;
    const cur = typeof ent._r2wb === 'number' ? ent._r2wb : (moving ? 1 : 0);
    const target = moving ? 1 : 0;
    const step = Math.min(1, Math.max(0, (dt || 0.016) / 0.12));
    const nxt = cur + (target - cur) * step;
    ent._r2wb = Math.abs(nxt - target) < 0.01 ? target : nxt;
    return ent._r2wb;
  }

  function getTintedPart(rec, frameName, tintKey, flashWhite, overlayTint) {
    const f = rec.def.frames[frameName];
    if (!f) return null;
    const sc = rec.res === '1x' ? 0.5 : 1;
    const sx = Math.round(f.x * sc), sy = Math.round(f.y * sc);
    const sw = Math.max(1, Math.round(f.w * sc)), sh = Math.max(1, Math.round(f.h * sc));
    const ck = rec.id + '|' + rec.res + '|' + frameName + '|' + (tintKey || '') + '|' + (flashWhite ? 'W' : '0') + '|' + (overlayTint || '');
    let cv = tintCache.get(ck);
    if (cv) return cv;
    if (tintCache.size > 320) tintCache.clear();
    cv = document.createElement('canvas');
    cv.width = sw; cv.height = sh;
    const g = cv.getContext('2d');
    g.drawImage(rec.img, sx, sy, sw, sh, 0, 0, sw, sh);
    if (tintKey && SKIN_TINTS[tintKey]) {
      const tk = SKIN_TINTS[tintKey];
      g.globalCompositeOperation = 'source-atop';
      g.globalAlpha = tk.alpha;
      g.fillStyle = tk.color;
      g.fillRect(0, 0, sw, sh);
      g.globalAlpha = 1;
    }
    if (overlayTint) {
      g.globalCompositeOperation = 'source-atop';
      g.fillStyle = overlayTint;
      g.fillRect(0, 0, sw, sh);
    }
    if (flashWhite) {
      g.globalCompositeOperation = 'source-atop';
      g.fillStyle = 'rgba(255,255,255,0.56)';
      g.fillRect(0, 0, sw, sh);
    }
    g.globalCompositeOperation = 'source-over';
    tintCache.set(ck, cv);
    return cv;
  }

  function drawFrame(ctx, rec, frameName, ox, oy, rot, sxMul, syMul, opt) {
    if (!rec || !rec.ready || !rec.def || !rec.def.frames) return;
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
    const ovTint = (opt && opt.overlayTint) ? opt.overlayTint : null;
    if (flash || ovTint || (tint && SKIN_TINTS[tint])) {
      const cv = getTintedPart(rec, frameName, tint, flash, ovTint);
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

  function resolveLayer(rec, slotName, overrides) {
    if (overrides && overrides[slotName]) {
      const ov = overrides[slotName];
      if (ov && ov.rec && ov.rec.ready && ov.frame && ov.rec.def && ov.rec.def.frames[ov.frame]) {
        return { rec: ov.rec, frame: ov.frame, ox: ov.ox || 0, oy: ov.oy || 0, hideBangs: !!ov.hideBangs };
      }
    }
    if (rec && rec.def && rec.def.frames && rec.def.frames[slotName]) {
      return { rec, frame: slotName, ox: 0, oy: 0, hideBangs: false };
    }
    return null;
  }

  function applyFootPivot(ctx, bodyY, bodyRot, sqX, sqY) {
    ctx.translate(0, FOOT_PIVOT_Y + bodyY);
    if (bodyRot) ctx.rotate(bodyRot);
    if (sqX !== 1 || sqY !== 1) ctx.scale(sqX, sqY);
    ctx.translate(0, -FOOT_PIVOT_Y);
  }

  /**
   * 绘制单个 RIG2 角色（在 rigSpace=240 逻辑空间内缩放到 size 像素）
   * opt: {
   *   size: 66,          // 目标绘制像素尺寸
   *   state: 'idle'|'walk'|'hit'|'crit'|'happy'|'lowhp'|'death'|'victory',
   *   t: 0,              // 动画时间（秒）
   *   walkBlend: null,   // 0..1 待机/走路平滑混合权重（省略则由 state 推导）
   *   facing: 1|-1,      // 朝向（1=右，-1=左）
   *   hitDir: 1|-1,      // 受击方向
   *   skinTint: 'normal'|'chili'|'frost'|'gold'|'vampire',
   *   hideBangs: false,  // 头盔隐藏前发标记
   *   overrides: {},     // 跨图集动态叠穿 { clothes/head_acc/back/face_acc/foot_l/foot_r/face_happy: { rec, frame, hideBangs } }
   *   weapons: [{ angle: 0, img: Image, w: 68, h: 36, recoil: 0, thrust: 0, sweepRot: 0 }],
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
    const rigScale = size / (rec.def.rigSpace || 240);
    const F = rec.def.frames;
    const ov = opt.overrides || null;
    const effSkin = opt.skinTint || rec.def.defaultSkin || 'normal';

    // 1. 计算程序动画变形参数（脚底原点 + 面积守恒呼吸 + 平滑过渡）
    let bodyY = 0, bodyRot = 0, sqX = 1, sqY = 1;
    let footLY = 0, footRY = 0, footLX = 0, footRX = 0, footLRot = 0, footRRot = 0;
    let sway = 0, flashWhite = false;
    let faceName = 'face_normal';

    const wb = (typeof opt.walkBlend === 'number') ? Math.max(0, Math.min(1, opt.walkBlend)) : (st === 'walk' ? 1 : 0);

    // 基础待机面积守恒呼吸
    const idleSqY = 1 + Math.sin(t * 4.5) * 0.04;
    const idleSqX = 1 / idleSqY;
    const idleSway = Math.sin(t * 2.2) * 0.045;

    if (st === 'idle' || st === 'walk') {
      const ph = t * 12.0;
      const hop = Math.abs(Math.sin(ph));
      const wBodyY = -hop * 12;
      const wRot = Math.sin(ph) * 0.095;
      const wSqY = 1 + hop * 0.055 - (1 - hop) * 0.045;
      const wSqX = 1 / wSqY;
      const sL = Math.sin(ph), sR = Math.sin(ph + Math.PI);
      bodyY = wBodyY * wb;
      bodyRot = wRot * wb;
      sqY = idleSqY + (wSqY - idleSqY) * wb;
      sqX = idleSqX + (wSqX - idleSqX) * wb;
      footLX = sL * 15 * wb; footLY = -Math.max(0, sL) * 18 * wb; footLRot = sL * 0.26 * wb;
      footRX = sR * 15 * wb; footRY = -Math.max(0, sR) * 18 * wb; footRRot = sR * 0.26 * wb;
      sway = idleSway + (-Math.sin(ph - 0.65) * 0.14 - idleSway) * wb;
    } else if (st === 'hit') {
      const dir = opt.hitDir || -facing;
      bodyY = -2;
      bodyRot = dir * 0.14;
      sqY = 0.88; sqX = 1 / sqY;
      flashWhite = (opt.flash !== false) && ((t % 0.18) < 0.09);
      faceName = F.face_hurt ? 'face_hurt' : 'face_normal';
      sway = -dir * 0.16;
    } else if (st === 'crit') {
      const p = Math.sin(Math.min(1, t * 4) * Math.PI);
      bodyY = -7 * p;
      sqY = 0.95; sqX = 1 / sqY;
      faceName = F.face_crit ? 'face_crit' : 'face_normal';
      sway = 0.08;
    } else if (st === 'happy') {
      const hop = Math.abs(Math.sin(t * 6.5));
      bodyY = -hop * 14;
      sqY = 1 + hop * 0.05 - (1 - hop) * 0.04; sqX = 1 / sqY;
      faceName = F.face_happy ? 'face_happy' : 'face_normal';
      sway = Math.sin(t * 5) * 0.09;
    } else if (st === 'lowhp') {
      bodyRot = Math.sin(t * 28) * 0.026;
      sqY = 1 + Math.sin(t * 6.0) * 0.03; sqX = 1 / sqY;
      faceName = F.face_sweat ? 'face_sweat' : 'face_normal';
      sway = Math.sin(t * 9) * 0.05;
    } else if (st === 'victory') {
      const cyc = (t % 1.1) / 1.1;
      const jump = Math.sin(cyc * Math.PI);
      bodyY = -jump * 40;
      bodyRot = cyc < 0.7 ? (cyc / 0.7) * Math.PI * 2 : 0;
      sqY = 1 + jump * 0.09; sqX = 1 / sqY;
      footLY = -jump * 10; footRY = -jump * 10;
      faceName = F.face_happy ? 'face_happy' : 'face_normal';
      sway = Math.sin(t * 8) * 0.15;
    } else if (st === 'death') {
      faceName = F.face_ko ? 'face_ko' : 'face_normal';
    }

    ctx.save();
    ctx.translate(x, y);
    ctx.scale(rigScale, rigScale);

    // 地面投影（独立绘制，不随角色摇摆旋转，离地时微缩）
    if (opt.showShadow !== false) {
      const shAlpha = st === 'death' ? Math.max(0, 0.36 * (1 - t * 1.4)) : 0.34;
      const shScale = Math.max(0.55, 1 + bodyY / 160);
      if (shAlpha > 0.01) {
        ctx.save();
        ctx.fillStyle = `rgba(12,10,18,${shAlpha.toFixed(3)})`;
        ctx.beginPath();
        ctx.ellipse(0, 102, 72 * shScale, 19 * shScale, 0, 0, Math.PI * 2);
        ctx.fill();
        ctx.restore();
      }
    }

    // 死亡状态：全部部件按物理初速度四散弹飞
    if (st === 'death') {
      const dt = Math.max(0, Math.min(1.2, t));
      const gAcc = 460;
      const alpha = dt > 0.65 ? Math.max(0, 1 - (dt - 0.65) / 0.45) : 1;
      ctx.globalAlpha = alpha;
      const order = ['back', 'hair_back', 'foot_l', 'foot_r', 'body', 'clothes', faceName, 'face_acc', 'hair_front', 'head_acc', 'hand_l', 'hand_r'];
      for (let i = 0; i < order.length; i++) {
        const pn = order[i];
        const lyr = resolveLayer(rec, pn, ov);
        if (!lyr) continue;
        const vk = pn.startsWith('face') ? 'face' : pn;
        const v = DEATH_VEL[vk] || [0, -120, 3];
        const dx = v[0] * dt;
        const dy = v[1] * dt + 0.5 * gAcc * dt * dt;
        const rot = v[2] * dt;
        drawFrame(ctx, lyr.rec, lyr.frame, dx + lyr.ox, dy + lyr.oy, rot, 1, 1, { skinTint: effSkin });
      }
      ctx.restore();
      return true;
    }

    // 主体 1..8b 层（按 facing 左右翻转；手和武器在外部世界朝向绘制）
    ctx.save();
    ctx.scale(facing, 1);

    const drawOpt = { flashWhite, skinTint: effSkin, overlayTint: opt.tint || null };

    // 1. 背部挂件 Back（受走路延迟摆动）
    const lBack = resolveLayer(rec, 'back', ov);
    if (lBack) {
      ctx.save();
      applyFootPivot(ctx, bodyY, bodyRot + sway * 1.25, sqX, sqY);
      drawFrame(ctx, lBack.rec, lBack.frame, lBack.ox, lBack.oy, 0, 1, 1, drawOpt);
      ctx.restore();
    }
    if (F.bracer && F.bracer.layer === 'back') {
      ctx.save();
      applyFootPivot(ctx, bodyY, bodyRot, sqX, sqY);
      drawFrame(ctx, rec, 'bracer', 0, 0, 0, 1, 1, drawOpt);
      ctx.restore();
    }

    // 2. 后发 Hair_Back（带延迟飘动）
    const lHairBack = resolveLayer(rec, 'hair_back', ov);
    if (lHairBack) {
      ctx.save();
      applyFootPivot(ctx, bodyY, bodyRot + sway, sqX, sqY);
      drawFrame(ctx, lHairBack.rec, lHairBack.frame, lHairBack.ox, lHairBack.oy, 0, 1, 1, drawOpt);
      ctx.restore();
    }

    // 3. 腿/脚 Feet（放在身体后方，自然从土豆底部探出！）
    if (!opt.hideFeet) {
      const lFootL = resolveLayer(rec, 'foot_l', ov);
      const lFootR = resolveLayer(rec, 'foot_r', ov);
      if (lFootL) drawFrame(ctx, lFootL.rec, lFootL.frame, footLX + lFootL.ox, footLY + lFootL.oy, footLRot, 1, 1, drawOpt);
      if (lFootR) drawFrame(ctx, lFootR.rec, lFootR.frame, footRX + lFootR.ox, footRY + lFootR.oy, footRRot, 1, 1, drawOpt);
    }

    // 4..8b 共享脚底原点的身体核心组（身体 → 贴身衣服 → 表情 → 面饰 → 前发 → 头饰）
    ctx.save();
    applyFootPivot(ctx, bodyY, bodyRot, sqX, sqY);

    // 4. 身体 Body（统一光头土豆 + 可换肤色）
    drawFrame(ctx, rec, 'body', 0, 0, 0, 1, 1, drawOpt);

    // 5. 服装 Clothes（贴合身体轮廓，底肚透出真实肤色）
    const lClothes = resolveLayer(rec, 'clothes', ov);
    if (lClothes) drawFrame(ctx, lClothes.rec, lClothes.frame, lClothes.ox, lClothes.oy, 0, 1, 1, drawOpt);

    // 6. 表情/五官 Face（皮肤表情覆盖 normal/happy，战斗受击/低血/阵亡保留对应表情）
    const useFaceOv = (faceName === 'face_normal' || faceName === 'face_happy') && ov && ov.face;
    const lFace = useFaceOv ? resolveLayer(rec, 'face', ov) : resolveLayer(rec, faceName, ov);
    if (lFace) drawFrame(ctx, lFace.rec, lFace.frame, lFace.ox, lFace.oy, 0, 1, 1, drawOpt);

    // 7. 面部饰品 Face_Acc
    const lFaceAcc = resolveLayer(rec, 'face_acc', ov);
    if (lFaceAcc) drawFrame(ctx, lFaceAcc.rec, lFaceAcc.frame, lFaceAcc.ox, lFaceAcc.oy, 0, 1, 1, drawOpt);

    // 8a. 前发/刘海 Hair_Front
    const lHeadAcc = resolveLayer(rec, 'head_acc', ov);
    const hideBangs = !!(opt.hideBangs || (lHeadAcc && lHeadAcc.hideBangs));
    const lHairFront = resolveLayer(rec, 'hair_front', ov);
    if (lHairFront && !hideBangs) drawFrame(ctx, lHairFront.rec, lHairFront.frame, lHairFront.ox, lHairFront.oy, 0, 1, 1, drawOpt);

    // 8b. 头饰 Head_Acc
    if (lHeadAcc) drawFrame(ctx, lHeadAcc.rec, lHeadAcc.frame, lHeadAcc.ox, lHeadAcc.oy, 0, 1, 1, drawOpt);

    ctx.restore(); // body pivot
    ctx.restore(); // facing flip

    // 9. 武器与双手 Hands（D33：每把武器配 1 只浮动小手球，360° 瞄准旋转；独臂特工仅显示 1 只手）
    if (!opt.skipHands) {
      const weapons = opt.skipWeapons ? [] : (opt.weapons || []);
      const oneArm = !!rec.def.oneArm;
      const handFrameL = F.hand_l ? 'hand_l' : (F.hand_r ? 'hand_r' : null);
      const handFrameR = F.hand_r ? 'hand_r' : (F.hand_l ? 'hand_l' : null);
      const handFloat = Math.sin(t * 4.8) * 5.5;
      const sparkOn = !!opt.handSpark;

      if (weapons.length === 0) {
        if ((st === 'happy' || st === 'victory') && F.hand_peace) {
          drawFrame(ctx, rec, 'hand_peace', 0, bodyY + handFloat - 10, Math.sin(t * 7) * 0.14, facing, 1, drawOpt);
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
            hx = facing * 94;
            hy = bodyY + 12 + handFloat;
          } else if (count === 2) {
            hx = (i === 0 ? -94 : 94);
            hy = bodyY + 12 + (i === 0 ? handFloat : -handFloat);
          } else {
            const slotAng = (i / count) * Math.PI * 2 - Math.PI * 0.5;
            hx = Math.cos(slotAng) * 124;
            hy = bodyY + Math.sin(slotAng) * 100 + Math.sin(t * 4.5 + i * 1.3) * 5;
          }
          const shift = (wp.thrust || 0) - (wp.recoil || 0);
          const rx = hx + Math.cos(aim) * shift;
          const ry = hy + Math.sin(aim) * shift;
          const hf = (rx < 0 && handFrameL) ? handFrameL : handFrameR;

          ctx.save();
          ctx.translate(rx, ry);
          ctx.rotate(aim + (wp.sweepRot || 0));
          if (wp.drawAura) { try { wp.drawAura(ctx); } catch (e) {} }
          if (Math.cos(aim) < 0) ctx.scale(1, -1);

          if (wp.img && wp.img.complete && wp.img.naturalWidth > 0) {
            const ww = wp.w || 128, wh = wp.h || 128;
            ctx.drawImage(wp.img, -ww * 0.36, -wh * 0.5, ww, wh);
          } else if (wp.color) {
            ctx.fillStyle = wp.color;
            ctx.strokeStyle = '#141118';
            ctx.lineWidth = 6;
            ctx.beginPath();
            ctx.roundRect(-14, -12, 64, 24, 8);
            ctx.fill(); ctx.stroke();
          }
          if (sparkOn) {
            const sp = Math.sin(t * 16 + i * 2.1) * 0.5 + 0.5;
            ctx.fillStyle = sp > 0.5 ? '#fde047' : '#ef4444';
            ctx.strokeStyle = '#141118';
            ctx.lineWidth = 3;
            ctx.beginPath();
            ctx.arc(-18, 6, 8 + sp * 4, 0, Math.PI * 2);
            ctx.fill(); ctx.stroke();
          }
          if (hf) {
            const f = F[hf];
            const sc = rec.res === '1x' ? 0.5 : 1;
            const hw = f.w * 0.72, hh = f.h * 0.72;
            if (flashWhite || drawOpt.overlayTint) {
              const cv = getTintedPart(rec, hf, null, flashWhite, drawOpt.overlayTint);
              if (cv) ctx.drawImage(cv, -hw * 0.52, -hh * 0.45, hw, hh);
            } else {
              ctx.drawImage(
                rec.img,
                Math.round(f.x * sc), Math.round(f.y * sc),
                Math.max(1, Math.round(f.w * sc)), Math.max(1, Math.round(f.h * sc)),
                -hw * 0.52, -hh * 0.45, hw, hh
              );
            }
          }
          ctx.restore();
        }
      }
    }

    ctx.restore();
    return true;
  }

  global.PotatoRig2 = {
    VER: 'rig2-20261204-v2',
    FOOT_PIVOT_Y,
    SKIN_TINTS,
    loadChar,
    getChar,
    clearCache,
    blendWalk,
    draw
  };
})(typeof window !== 'undefined' ? window : globalThis);
