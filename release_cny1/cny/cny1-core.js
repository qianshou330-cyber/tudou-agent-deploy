/*!
 * [CNY1] 2027 丁未羊年新春主题 + 新春商店 + 福气铜钱 + 头像框称号 + 武器外观（cny/cny1-core.js）
 * 严格遵循 D35 / D36 / D37 / D38 / D41 / P1-④：
 *  - 两段式节日窗口（北京时间）：上线–1/14「瑞雪迎春」、1/15 腊八–2/20 元宵「红火新春」、
 *    2/5 除夕 20:00–24:00 烟花夜、2/5–2/12 铜钱 ×2、2/21–2/27 兑换延展；已兑皮肤永久保留
 *  - 福气铜钱纯免费、零支付、只存本机 tudou_cny_v1、老玩家成就一次性补发、战中零写盘
 *  - 新春商店：左侧 PotatoRig2 实时动画试穿 + 右侧 8 分页货架 + 兑换烟花与红「福」印章
 *  - P1-④ 功能色保护：战斗地表绝不用大面积亮红/亮金，仅烘焙极低对比暖褐暗纹
 *  - 全模块零系统 emoji，全部使用手绘 rig2/assets/cny_lobby 与 cny_cosmetics 部件图集
 *  - URL 开关 ?cny1=0 一键关闭；支持 ?cny_phase=warm|red|fireworks|ext|off 与 window.__CNY1_NOW 测试
 */
(function (global) {
  'use strict';

  const SAVE_KEY = 'tudou_cny_v1';
  const THEME_OFF_KEY = 'tudou_theme_off';
  const ACH_KEY = 'tudou_ach_v1';
  const EVE_MS = Date.UTC(2027, 1, 5, 16, 0, 0); // 2027-02-06 00:00 CST (除夕终点)

  // 完整货架定义（D36 / D37）
  const CATALOG = [
    // 套装礼包
    { id: 'bundle_sheep', tab: 'bundle', kind: 'bundle', rarity: 3, name: '吉羊如意套装', price: 1200,
      parts: ['cny_sheep_hat', 'cny_tangzhuang', 'cny_sheep_shoe', 'cny_blush_face'],
      bonus: 'cny_gold_trail', previewFrame: 'cny_sheep_hat', pack: 'cny_cosmetics',
      desc: '含羊角帽/红唐装/羊头棉鞋/红脸蛋笑脸，集齐即送金色烟花拖尾' },
    { id: 'bundle_lion', tab: 'bundle', kind: 'bundle', rarity: 3, name: '醒狮闹春套装', price: 1400,
      parts: ['cny_lion_hat', 'cny_lion_cape', 'cny_gold_shades'],
      bonus: null, previewFrame: 'cny_lion_hat', pack: 'cny_cosmetics',
      desc: '含醒狮大头帽/舞狮金边披风/金框圆墨镜，全员通用' },
    // 头饰
    { id: 'cny_sheep_hat', tab: 'head', kind: 'part', slot: 'head_acc', rarity: 2, name: '羊角毛线帽', price: 350,
      frame: 'cny_sheep_hat', pack: 'cny_cosmetics', desc: '吉羊如意部件 · 软萌红金羊角针织帽' },
    { id: 'cny_lion_hat', tab: 'head', kind: 'part', slot: 'head_acc', rarity: 3, name: '醒狮大头帽', price: 550,
      frame: 'cny_lion_hat', pack: 'cny_cosmetics', desc: '醒狮闹春部件 · 威风喜庆大狮头' },
    { id: 'cny_fu_clip', tab: 'head', kind: 'part', slot: 'head_acc', rarity: 1, name: '鸿运福字发卡', price: 300,
      frame: 'cny_fu_clip', pack: 'cny_cosmetics', desc: '轻巧斜戴不挡刘海，鸿运当头' },
    // 服装
    { id: 'cny_tangzhuang', tab: 'clothes', kind: 'part', slot: 'clothes', rarity: 2, name: '喜庆红唐装', price: 450,
      frame: 'cny_tangzhuang', pack: 'cny_cosmetics', desc: '吉羊如意部件 · 贴身金盘扣小唐装' },
    // 背饰
    { id: 'cny_lion_cape', tab: 'back', kind: 'part', slot: 'back', rarity: 3, name: '舞狮金边披风', price: 500,
      frame: 'cny_lion_cape', pack: 'cny_cosmetics', desc: '醒狮闹春部件 · 跑动随风飘扬' },
    { id: 'cny_redpack_bag', tab: 'back', kind: 'part', slot: 'back', rarity: 2, name: '招财红包背包', price: 400,
      frame: 'cny_redpack_bag', pack: 'cny_cosmetics', desc: '鼓鼓囊囊大红包，背在身后超吉利' },
    // 鞋子
    { id: 'cny_sheep_shoe', tab: 'feet', kind: 'part', slot: 'feet', rarity: 2, name: '羊头小棉鞋', price: 300,
      frame: 'cny_sheep_shoe_l', pack: 'cny_cosmetics', desc: '吉羊如意部件 · 左右一对暖暖毛绒棉鞋' },
    // 特效（含表情、面饰、手环、肤色、套装赠送拖尾）
    { id: 'cny_blush_face', tab: 'fx', kind: 'part', slot: 'face', rarity: 1, name: '红脸蛋笑脸', price: 300,
      frame: 'cny_blush_face', pack: 'cny_cosmetics', desc: '吉羊如意部件 · 喜气洋洋弯眉笑眼' },
    { id: 'cny_gold_shades', tab: 'fx', kind: 'part', slot: 'face_acc', rarity: 2, name: '金框圆墨镜', price: 450,
      frame: 'cny_gold_shades', pack: 'cny_cosmetics', desc: '醒狮闹春部件 · 复古金边新年墨镜' },
    { id: 'cny_firecracker_band', tab: 'fx', kind: 'part', slot: 'handFx', rarity: 2, name: '鞭炮手环拖尾', price: 450,
      frame: 'cny_firework_proj', pack: 'cny_cosmetics', desc: '手部环绕喜庆火花脉冲特效' },
    { id: 'cny_skin_gold', tab: 'fx', kind: 'skinTint', slot: 'skinTint', tint: 'gold', rarity: 4, name: '限定「金羊」肤色', price: 2000,
      frame: 'cny_emblem', pack: 'cny_lobby', desc: '全员通用 · 尊贵闪耀金土豆肤色' },
    { id: 'cny_gold_trail', tab: 'fx', kind: 'trail', slot: 'trail', rarity: 4, name: '金色烟花拖尾', price: 0, setBonusOnly: true,
      frame: 'cny_firework_proj', pack: 'cny_cosmetics', desc: '集齐「吉羊如意」4 件套免费赠送' },
    // 装饰（头像框 & 称号，D38 联机房间与排行榜可见）
    { id: 'frame_snow_spring', tab: 'decor', kind: 'frame', slot: 'frame', rarity: 1, name: '瑞雪迎春金框', price: 280,
      badgeBg: 'linear-gradient(135deg,#38bdf8,#fbbf24)', border: '#fbbf24', desc: '冰蓝暖金双色框，联机房与排行榜展示' },
    { id: 'frame_golden_sheep', tab: 'decor', kind: 'frame', slot: 'frame', rarity: 3, name: '吉羊纳福祥云框', price: 480,
      badgeBg: 'linear-gradient(135deg,#f59e0b,#dc2626)', border: '#fde047', desc: '红金祥云框，联机房与排行榜展示' },
    { id: 'frame_lion_red', tab: 'decor', kind: 'frame', slot: 'frame', rarity: 4, name: '醒狮贺岁红金框', price: 600,
      badgeBg: 'linear-gradient(135deg,#991b1b,#fbbf24)', border: '#f59e0b', desc: '贺岁赤金典藏框，联机房与排行榜展示' },
    { id: 'title_snow_scout', tab: 'decor', kind: 'title', slot: 'title', rarity: 1, name: '称号 · 瑞雪先锋', price: 240,
      titleText: '瑞雪先锋', color: '#7dd3fc', desc: '联机房与排行榜名字旁展示「瑞雪先锋」' },
    { id: 'title_lucky_sheep', tab: 'decor', kind: 'title', slot: 'title', rarity: 3, name: '称号 · 吉羊纳福', price: 420,
      titleText: '吉羊纳福', color: '#fde047', desc: '联机房与排行榜名字旁展示「吉羊纳福」' },
    { id: 'title_lion_king', tab: 'decor', kind: 'title', slot: 'title', rarity: 4, name: '称号 · 醒狮贺岁', price: 580,
      titleText: '醒狮贺岁', color: '#fca5a5', desc: '联机房与排行榜名字旁展示「醒狮贺岁」' },
    // 武器外观（D37 纯改外观，绝不改任何数值）
    { id: 'wpn_redpack', tab: 'weapon', kind: 'wpnSkin', slot: 'wpnSkin', rarity: 3, name: '红包飞弹外观', price: 500,
      frame: 'cny_redpack_icon', pack: 'cny_lobby', desc: '纯外观：子弹化作飞舞小红包，零数值改动' },
    { id: 'wpn_firecracker', tab: 'weapon', kind: 'wpnSkin', slot: 'wpnSkin', rarity: 3, name: '喜庆爆竹外观', price: 500,
      frame: 'cny_firework_proj', pack: 'cny_cosmetics', desc: '纯外观：子弹化作火花小爆竹，零数值改动' }
  ];

  const TABS = [
    ['bundle', '套装'], ['head', '头饰'], ['clothes', '服装'], ['back', '背饰'],
    ['feet', '鞋子'], ['fx', '特效'], ['decor', '装饰'], ['weapon', '武器外观']
  ];
  const ITEM_BY_ID = Object.create(null);
  CATALOG.forEach(it => { ITEM_BY_ID[it.id] = it; });

  const TITLE_LABEL = {
    title_snow_scout: { text: '瑞雪先锋', bg: 'rgba(14,116,144,0.35)', bd: '#38bdf8', fg: '#bae6fd' },
    title_lucky_sheep: { text: '吉羊纳福', bg: 'rgba(180,83,9,0.40)', bd: '#fbbf24', fg: '#fef08a' },
    title_lion_king: { text: '醒狮贺岁', bg: 'rgba(153,27,27,0.52)', bd: '#f87171', fg: '#fecaca' }
  };
  const FRAME_STYLE = {
    frame_snow_spring: '2.5px solid #38bdf8;box-shadow:0 0 0 2px rgba(251,191,36,0.75);',
    frame_golden_sheep: '2.5px solid #fde047;box-shadow:0 0 8px rgba(250,204,21,0.65);',
    frame_lion_red: '2.5px solid #f59e0b;box-shadow:0 0 10px rgba(239,68,68,0.75);'
  };

  function getQs(k) {
    try { return new URLSearchParams(global.location ? global.location.search : '').get(k); } catch (e) { return null; }
  }

  function create(deps) {
    deps = deps || {};
    const on = getQs('cny1') !== '0';
    const urlPhase = (getQs('cny_phase') || '').toLowerCase();
    const urlTheme = (getQs('theme') || '').toLowerCase();
    let remoteTheme = null;
    let currentPhase = 'off';
    let isFireworks = false;
    let isDoubleCoins = false;
    let shopOpen = false;
    let activeTab = 'bundle';
    let previewChar = 'balanced';
    let previewOverrides = null;
    let previewRaf = 0;
    let celebBursts = [];
    let fuStampT = 0;

    // 大厅红火粒子/烟花画布状态
    let cnyCanvas = null, cnyCtx = null, cnyRaf = 0, cnyLastTs = 0, cnyTicks = 0;
    let petals = [], fwShells = [], fwSparks = [];
    const croppedCache = Object.create(null);
    let lobbyAtlasReady = false;
    let origEmblemSrc = null;

    // 存档 tudou_cny_v1（纯免费、本机存储）
    let data = {
      v: 1,
      coins: 0,
      owned: [],
      equipped: {
        head_acc: '', clothes: '', back: '', feet: '',
        face: '', face_acc: '', handFx: '', skinTint: '', trail: '',
        frame: '', title: '', wpnSkin: ''
      },
      achGranted: [],
      firstRunDay: '',
      dailyBonusDay: '',
      totalEarned: 0
    };

    function loadSave() {
      try {
        const raw = localStorage.getItem(SAVE_KEY);
        if (raw) {
          const p = JSON.parse(raw);
          if (p && typeof p === 'object') {
            data.coins = Math.max(0, Number(p.coins) || 0);
            data.owned = Array.isArray(p.owned) ? [...new Set(p.owned)] : [];
            if (p.equipped && typeof p.equipped === 'object') {
              Object.assign(data.equipped, p.equipped);
            }
            data.achGranted = Array.isArray(p.achGranted) ? [...new Set(p.achGranted)] : [];
            data.firstRunDay = String(p.firstRunDay || '');
            data.dailyBonusDay = String(p.dailyBonusDay || '');
            data.totalEarned = Math.max(0, Number(p.totalEarned) || 0);
          }
        }
      } catch (e) {}
    }
    function writeSave() {
      if (!on) return;
      try { localStorage.setItem(SAVE_KEY, JSON.stringify(data)); } catch (e) {}
    }

    function nowMs() {
      if (typeof global.__CNY1_NOW === 'number') return global.__CNY1_NOW;
      if (typeof global.__THEME1_NOW === 'number') return global.__THEME1_NOW;
      return Date.now();
    }
    function bjParts(ms) {
      const d = new Date(ms + 8 * 3600 * 1000);
      return {
        y: d.getUTCFullYear(),
        m: d.getUTCMonth() + 1,
        d: d.getUTCDate(),
        h: d.getUTCHours(),
        key: `${d.getUTCFullYear()}-${String(d.getUTCMonth() + 1).padStart(2, '0')}-${String(d.getUTCDate()).padStart(2, '0')}`
      };
    }
    function isUserThemeOff() {
      if (urlTheme === 'off') return true;
      try { return localStorage.getItem(THEME_OFF_KEY) === '1'; } catch (e) { return false; }
    }
    function isReducedMotion() {
      try { return !!(global.matchMedia && global.matchMedia('(prefers-reduced-motion: reduce)').matches); } catch (e) { return false; }
    }

    // 日历判定（D35）
    function resolveSchedule() {
      if (!on) return { phase: 'off', fireworks: false, doubleCoins: false, shopAllowed: false, daysToEve: 0 };
      const ms = nowMs();
      const bj = bjParts(ms);
      const md = bj.m * 100 + bj.d;
      const daysToEve = Math.max(0, Math.ceil((EVE_MS - ms) / 86400000));

      if (urlPhase) {
        if (urlPhase === 'off') return { phase: 'off', fireworks: false, doubleCoins: false, shopAllowed: true, daysToEve };
        if (urlPhase === 'warm') return { phase: 'warm', fireworks: false, doubleCoins: false, shopAllowed: true, daysToEve };
        if (urlPhase === 'red') return { phase: 'red', fireworks: false, doubleCoins: true, shopAllowed: true, daysToEve };
        if (urlPhase === 'fireworks') return { phase: 'red', fireworks: true, doubleCoins: true, shopAllowed: true, daysToEve: 0 };
        if (urlPhase === 'ext') return { phase: 'ext', fireworks: false, doubleCoins: false, shopAllowed: true, daysToEve: 0 };
      }

      if (remoteTheme === 'off' || isUserThemeOff()) {
        // 关闭节日视觉装扮时，商店在活动期内仍可进入兑换已攒铜钱
        const inShopWin = (bj.y === 2026 && bj.m === 12) || (bj.y === 2027 && md <= 227);
        return { phase: 'off', fireworks: false, doubleCoins: (bj.y === 2027 && md >= 205 && md <= 212), shopAllowed: inShopWin, daysToEve };
      }

      // 正常日期窗口（2026-12-01..2027-01-14 warm；2027-01-15..2027-02-20 red；2027-02-21..2027-02-27 ext）
      const dbl = (bj.y === 2027 && md >= 205 && md <= 212);
      if ((bj.y === 2026 && bj.m === 12) || (bj.y === 2027 && md <= 114)) {
        return { phase: 'warm', fireworks: false, doubleCoins: false, shopAllowed: true, daysToEve };
      }
      if (bj.y === 2027 && md >= 115 && md <= 220) {
        const fw = (md === 205 && bj.h >= 20);
        return { phase: 'red', fireworks: fw, doubleCoins: dbl, shopAllowed: true, daysToEve };
      }
      if (bj.y === 2027 && md >= 221 && md <= 227) {
        return { phase: 'ext', fireworks: false, doubleCoins: false, shopAllowed: true, daysToEve: 0 };
      }
      return { phase: 'off', fireworks: false, doubleCoins: false, shopAllowed: false, daysToEve: 0 };
    }

    function isFestiveActive() {
      return on && (currentPhase === 'warm' || currentPhase === 'red');
    }

    // 切出图集单帧为 DataURL（供按钮图标、大厅灯笼/窗花/徽标、商店卡片使用）
    function cropFrameDataURL(packId, frameName) {
      const ck = packId + ':' + frameName;
      if (croppedCache[ck]) return croppedCache[ck];
      const R = global.__rig2;
      if (!R) return null;
      const rec = R.getPack(packId);
      if (!rec || !rec.ready || !rec.def || !rec.def.frames || !rec.def.frames[frameName]) return null;
      const f = rec.def.frames[frameName];
      const sc = rec.res === '1x' ? 0.5 : 1;
      const sx = Math.round(f.x * sc), sy = Math.round(f.y * sc);
      const sw = Math.max(1, Math.round(f.w * sc)), sh = Math.max(1, Math.round(f.h * sc));
      const cv = document.createElement('canvas');
      cv.width = sw; cv.height = sh;
      cv.getContext('2d').drawImage(rec.img, sx, sy, sw, sh, 0, 0, sw, sh);
      const url = cv.toDataURL('image/png');
      croppedCache[ck] = url;
      return url;
    }

    // 老玩家成就一次性补发 + 常规成就同步（D36）
    function syncAchievements(silent) {
      if (!on) return 0;
      let unlocked = [];
      try {
        const raw = localStorage.getItem(ACH_KEY);
        if (raw) {
          const obj = JSON.parse(raw);
          if (obj && obj.unlocked && typeof obj.unlocked === 'object') {
            unlocked = Object.keys(obj.unlocked).filter(k => obj.unlocked[k]);
          } else if (Array.isArray(obj)) {
            unlocked = obj;
          }
        }
      } catch (e) {}
      if (!unlocked.length) return 0;
      const newly = unlocked.filter(id => !data.achGranted.includes(id));
      if (!newly.length) return 0;
      const grant = newly.length * 20;
      data.achGranted.push(...newly);
      data.coins += grant;
      data.totalEarned += grant;
      writeSave();
      updateLobbyBtn();
      if (!silent && typeof global.showToast === 'function') {
        try { global.showToast(`老特工成就福利：补发 +${grant} 枚福气铜钱！`); } catch (e) {}
      }
      return grant;
    }

    // 铜钱入账接口（只在波次结束/局末/领奖等非战中时刻调用，遵守战中零写盘）
    function grantCoins(baseAmount, reason, allowDouble) {
      if (!on || baseAmount <= 0) return 0;
      const sch = resolveSchedule();
      let mult = 1;
      if (allowDouble && sch.doubleCoins) mult *= 2;
      const amt = Math.round(baseAmount * mult);
      if (amt <= 0) return 0;
      data.coins += amt;
      data.totalEarned += amt;
      writeSave();
      updateLobbyBtn();
      return amt;
    }

    function onWaveFinish(waveNum, danger) {
      if (!on) return 0;
      const d = Math.max(0, Math.min(5, Number(danger) || 0));
      const base = 2 + d;
      const bj = bjParts(nowMs());
      let mult = 1;
      if (data.firstRunDay === bj.key) mult *= 2; // 本日首局全程 ×2
      const got = grantCoins(base * mult, 'wave_' + waveNum, true);
      syncAchievements(true);
      return got;
    }

    function onRunStart() {
      if (!on) return;
      const bj = bjParts(nowMs());
      if (data.firstRunDay !== 'DONE:' + bj.key) data.firstRunDay = bj.key; // 标记今日首局（结束时锁止）
    }

    function onRunEnd(victory, danger, isDaily) {
      if (!on) return 0;
      const bj = bjParts(nowMs());
      const isFirstToday = (data.firstRunDay !== 'DONE:' + bj.key);
      let total = 0;
      if (victory) {
        const d = Math.max(0, Math.min(5, Number(danger) || 0));
        total += grantCoins((30 + d * 10) * (isFirstToday ? 2 : 1), 'victory', true);
      }
      if (isDaily && data.dailyBonusDay !== bj.key) {
        data.dailyBonusDay = bj.key;
        total += grantCoins(50, 'daily', true);
      }
      if (isFirstToday) {
        data.firstRunDay = 'DONE:' + bj.key;
        writeSave();
      }
      total += syncAchievements(true);
      if (total > 0) {
        try { if (global.CNY1Audio) global.CNY1Audio.playCoinChime(); } catch (e) {}
      }
      return total;
    }

    function checkSetBonuses() {
      const b = ITEM_BY_ID.bundle_sheep;
      if (b && b.parts.every(p => data.owned.includes(p)) && !data.owned.includes(b.bonus)) {
        data.owned.push(b.bonus);
        return b.bonus;
      }
      return null;
    }

    function isOwned(id) {
      const it = ITEM_BY_ID[id];
      if (!it) return false;
      if (it.kind === 'bundle') return it.parts.every(p => data.owned.includes(p));
      return data.owned.includes(id);
    }

    function bundlePrice(it) {
      if (!it || it.kind !== 'bundle') return it ? it.price : 0;
      const missing = it.parts.filter(p => !data.owned.includes(p));
      if (!missing.length) return 0;
      if (missing.length === it.parts.length) return it.price;
      const fullSum = it.parts.reduce((s, p) => s + (ITEM_BY_ID[p] ? ITEM_BY_ID[p].price : 0), 0);
      const missSum = missing.reduce((s, p) => s + (ITEM_BY_ID[p] ? ITEM_BY_ID[p].price : 0), 0);
      return Math.max(50, Math.round(it.price * (missSum / Math.max(1, fullSum))));
    }

    function hasAffordableUnowned() {
      for (const it of CATALOG) {
        if (it.setBonusOnly || isOwned(it.id)) continue;
        const p = it.kind === 'bundle' ? bundlePrice(it) : it.price;
        if (p > 0 && data.coins >= p) return true;
      }
      return false;
    }

    function buy(id) {
      const it = ITEM_BY_ID[id];
      if (!it || it.setBonusOnly) return { ok: false, reason: 'invalid' };
      if (isOwned(id)) return { ok: false, reason: 'owned' };
      const cost = it.kind === 'bundle' ? bundlePrice(it) : it.price;
      if (data.coins < cost) return { ok: false, reason: 'coins' };
      data.coins -= cost;
      if (it.kind === 'bundle') {
        it.parts.forEach(p => { if (!data.owned.includes(p)) data.owned.push(p); });
      } else {
        data.owned.push(id);
      }
      const bonus = checkSetBonuses();
      // 购买后自动装备新到手部件
      if (it.kind === 'bundle') {
        it.parts.forEach(p => equip(p, true));
        if (bonus) equip(bonus, true);
      } else {
        equip(id, true);
      }
      writeSave();
      triggerCelebrate();
      try { if (global.CNY1Audio) global.CNY1Audio.playRedeemFx(); } catch (e) {}
      try { if (global.__rig2) { global.__rig2.invalidatePortraits(); global.__rig2.decorateCharSelect(); } } catch (e) {}
      syncDecorToLb();
      updateLobbyBtn();
      renderShopGrid();
      return { ok: true, id, cost, bonus, coinsLeft: data.coins };
    }

    function equip(id, forceOn) {
      const it = ITEM_BY_ID[id];
      if (!it || it.kind === 'bundle') return false;
      if (!data.owned.includes(id)) return false;
      const sl = it.slot;
      if (!sl) return false;
      const val = it.kind === 'skinTint' ? it.tint : id;
      if (!forceOn && data.equipped[sl] === val) {
        data.equipped[sl] = '';
      } else {
        data.equipped[sl] = val;
      }
      writeSave();
      try { if (global.__rig2) { global.__rig2.invalidatePortraits(); global.__rig2.decorateCharSelect(); } } catch (e) {}
      if (sl === 'frame' || sl === 'title') syncDecorToLb();
      renderShopGrid();
      return true;
    }

    function syncDecorToLb() {
      try {
        if (typeof deps.syncDecor === 'function') deps.syncDecor(data.equipped.frame || '', data.equipped.title || '');
      } catch (e) {}
    }

    function getCosmeticsForRig(overrideMap) {
      const eq = overrideMap || data.equipped;
      const out = {};
      if (eq.head_acc) out.head_acc = eq.head_acc;
      if (eq.clothes) out.clothes = eq.clothes;
      if (eq.back) out.back = eq.back;
      if (eq.feet) out.feet = eq.feet;
      if (eq.face) out.face = eq.face;
      if (eq.face_acc) out.face_acc = eq.face_acc;
      if (eq.handFx) out.handFx = eq.handFx;
      if (eq.skinTint) out.skinTint = eq.skinTint;
      if (eq.trail) out.trail = eq.trail;
      if (eq.wpnSkin) out.wpnSkin = eq.wpnSkin;
      return out;
    }

    function lbDecor() {
      return {
        frame: (on && data.equipped.frame) || '',
        title: (on && data.equipped.title) || ''
      };
    }

    function renderTitlePill(titleId) {
      const m = TITLE_LABEL[titleId];
      if (!m) return '';
      return `<span class="cny-title-pill" style="display:inline-block;margin-left:5px;padding:1px 6px;border-radius:6px;font-size:10px;font-weight:900;background:${m.bg};border:1px solid ${m.bd};color:${m.fg};vertical-align:middle;">${m.text}</span>`;
    }
    function frameCss(frameId) {
      return FRAME_STYLE[frameId] || '';
    }

    // 注入一次全套新春 CSS（零 emoji，严格尊重 .title-actions order 与响应式）
    function injectStyles() {
      if (document.getElementById('cny1Style')) return;
      const st = document.createElement('style');
      st.id = 'cny1Style';
      st.textContent = `
        #cnyShopBtn{order:5;grid-column:1 / -1;display:flex;align-items:center;justify-content:center;gap:8px;min-height:46px;padding:8px 14px;border-radius:14px;border:2.5px solid #fbbf24;background:linear-gradient(180deg,#dc2626,#991b1b);color:#fef08a;font:900 15px PotatoSans,"PingFang SC",sans-serif;box-shadow:0 4px 0 #450a0a,0 0 14px rgba(251,191,36,0.28);cursor:pointer;position:relative;text-shadow:0 2px 0 #450a0a;transition:transform .1s}
        #cnyShopBtn:active{transform:translateY(2px)}
        #cnyShopBtn .cny-ico{width:24px;height:24px;object-fit:contain;display:inline-block}
        #cnyShopBtn .cny-coin-pill{padding:2px 8px;border-radius:99px;background:rgba(69,10,10,0.68);border:1.5px solid #fbbf24;color:#fde047;font-family:TANum,PotatoSans,sans-serif;font-size:12px}
        #cnyShopBtn .cny-dot{position:absolute;top:-5px;right:-4px;width:12px;height:12px;border-radius:50%;background:#fde047;border:2px solid #7f1d1d;box-shadow:0 0 8px #fde047;display:none}
        #cnyShopBtn.has-dot .cny-dot{display:block}
        .cny-eaves{position:absolute;top:46px;left:0;right:0;pointer-events:none;z-index:2;display:none;justify-content:space-between;padding:0 10px}
        html[data-cny="warm"] .cny-eaves,html[data-cny="red"] .cny-eaves{display:flex}
        .cny-lantern{width:38px;height:52px;object-fit:contain;transform-origin:50% 4%;animation:cnySwing 3.4s ease-in-out infinite;filter:drop-shadow(0 4px 8px rgba(220,38,38,0.45))}
        .cny-lantern.r{animation-delay:-1.7s}
        @keyframes cnySwing{0%,100%{transform:rotate(-5deg)}50%{transform:rotate(5deg)}}
        .cny-couplet{position:absolute;top:106px;width:24px;padding:7px 2px;border-radius:6px;background:linear-gradient(180deg,#b91c1c,#7f1d1d);border:1.5px solid #fbbf24;color:#fef08a;font:900 12px/1.25 PotatoSans,"PingFang SC",serif;text-align:center;writing-mode:vertical-rl;letter-spacing:2px;pointer-events:none;z-index:2;box-shadow:0 3px 8px rgba(0,0,0,0.45);display:none}
        .cny-couplet.l{left:10px}.cny-couplet.r{right:10px}
        html[data-cny="warm"] .cny-couplet,html[data-cny="red"] .cny-couplet{display:block}
        #titleOverlay[data-view="select"] .cny-eaves,#titleOverlay[data-view="select"] .cny-couplet{display:none!important}
        @media (max-width:450px){.cny-eaves{top:52px;padding:0 12px}.cny-couplet{display:none!important}.cny-lantern{width:32px;height:44px}}
        .cny-papercut{position:absolute;bottom:10px;right:12px;width:50px;height:50px;object-fit:contain;opacity:0.26;pointer-events:none;z-index:1;display:none}
        html[data-cny="warm"] .cny-papercut,html[data-cny="red"] .cny-papercut{display:block}
        html[data-cny="red"] #titleOverlay .title-screen-card{background:linear-gradient(180deg,#581016 0%,#2d0a0f 55%,#1d070b 100%)!important;border-color:#fbbf24!important;box-shadow:0 0 0 2px #991b1b,0 16px 40px rgba(0,0,0,0.65),0 0 28px rgba(251,191,36,0.22)!important}
        html[data-cny="red"] #theme1Ribbon{background:linear-gradient(90deg,#991b1b,#dc2626,#991b1b)!important;border-color:#fde047!important;color:#fef08a!important}
        html[data-cny="warm"] #theme1Ribbon{background:linear-gradient(90deg,#1e3a5f,#991b1b,#1e3a5f)!important;border-color:#fbbf24!important;color:#fef3c7!important}
        .cny-year-art{display:none;margin:2px auto 0;padding:2px 12px;border-radius:99px;background:linear-gradient(90deg,#b45309,#f59e0b,#b45309);border:2px solid #fef08a;color:#450a0a;font:900 13px PotatoSans,"PingFang SC",sans-serif;letter-spacing:1.5px;box-shadow:0 2px 0 #450a0a}
        html[data-cny="red"] .cny-year-art{display:inline-block}
        #cny1Canvas{position:fixed;inset:0;width:100%;height:100%;pointer-events:none;z-index:12;display:none}
        #cny1Canvas.active{display:block}
        /* 更新木牌新春红木金字皮肤 */
        html[data-cny="warm"] .pn-card,html[data-cny="red"] .pn-card{background:linear-gradient(180deg,#521318,#2a0b0e)!important;border-color:#fbbf24!important}
        /* 新春商店弹窗 */
        #cnyShopOverlay{position:fixed;inset:0;z-index:96;background:rgba(12,6,8,0.88);display:none;align-items:center;justify-content:center;padding:12px}
        #cnyShopOverlay.active{display:flex}
        .cny-shop-card{width:min(940px,100%);max-height:min(92vh,760px);display:flex;flex-direction:column;background:linear-gradient(180deg,#4c1116,#22080c);border:3px solid #fbbf24;border-radius:18px;box-shadow:0 12px 36px rgba(0,0,0,0.75);overflow:hidden;color:#fff7ed}
        .cny-shop-head{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:10px 12px;background:linear-gradient(90deg,#7f1d1d,#b91c1c,#7f1d1d);border-bottom:2.5px solid #fbbf24}
        .cny-shop-title{margin:0;font:900 clamp(15px,4.2vw,20px)/1.2 PotatoSans,"PingFang SC",sans-serif;color:#fef08a;text-shadow:0 2px 0 #450a0a;letter-spacing:0.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
        .cny-head-right{display:flex;align-items:center;gap:6px;flex-shrink:0}
        .cny-bal{display:inline-flex;align-items:center;gap:4px;padding:4px 9px;border-radius:99px;background:rgba(45,8,10,0.85);border:2px solid #fbbf24;color:#fde047;font:900 13px TANum,PotatoSans,sans-serif;white-space:nowrap;flex-shrink:0}
        .cny-close{min-height:34px;padding:0 11px;border-radius:10px;border:2px solid #fbbf24;background:#450a0a;color:#fef08a;font-weight:900;cursor:pointer;white-space:nowrap;flex-shrink:0}
        .cny-shop-body{display:grid;grid-template-columns:250px 1fr;gap:12px;padding:12px;overflow:hidden;flex:1;min-height:0}
        @media (max-width:700px){.cny-shop-body{grid-template-columns:1fr;grid-template-rows:auto 1fr;padding:8px;gap:8px}}
        .cny-preview-pane{display:flex;flex-direction:column;align-items:center;background:radial-gradient(circle at 50% 42%,rgba(220,38,38,0.28),rgba(20,6,10,0.82));border:2px solid rgba(251,191,36,0.55);border-radius:14px;padding:10px;position:relative}
        #cnyPreviewCv{width:190px;height:190px;display:block}
        @media (max-width:700px){#cnyPreviewCv{width:128px;height:128px}.cny-preview-pane{flex-direction:row;gap:10px;padding:8px;justify-content:space-between}}
        .cny-prev-meta{text-align:center;font-size:12px;color:#fde68a;width:100%}
        .cny-prev-chars{display:flex;gap:4px;flex-wrap:wrap;justify-content:center;margin-top:6px}
        .cny-mini-btn{padding:3px 7px;border-radius:8px;border:1.5px solid rgba(251,191,36,0.5);background:rgba(69,10,10,0.7);color:#fef3c7;font-size:11px;font-weight:800;cursor:pointer}
        .cny-mini-btn.on{background:#b91c1c;border-color:#fde047;color:#fef08a}
        .cny-right-pane{display:flex;flex-direction:column;min-height:0;overflow:hidden}
        .cny-tabs{display:flex;gap:5px;flex-wrap:wrap;margin-bottom:8px}
        .cny-tab{padding:5px 10px;border-radius:10px;border:1.5px solid rgba(251,191,36,0.45);background:rgba(69,10,10,0.65);color:#fed7aa;font:800 12px PotatoSans,"PingFang SC",sans-serif;cursor:pointer}
        .cny-tab.on{background:linear-gradient(180deg,#f59e0b,#d97706);border-color:#fef08a;color:#450a0a}
        .cny-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(168px,1fr));gap:8px;overflow-y:auto;padding-right:4px;flex:1}
        @media (max-width:520px){.cny-grid{grid-template-columns:repeat(2,1fr)}}
        .cny-card{background:rgba(30,8,12,0.88);border:2px solid #92400e;border-radius:12px;padding:8px;display:flex;flex-direction:column;gap:5px;cursor:pointer;transition:transform .1s,border-color .12s}
        .cny-card:hover{transform:translateY(-1px)}
        .cny-card.r1{border-color:#94a3b8}.cny-card.r2{border-color:#38bdf8}.cny-card.r3{border-color:#c084fc}.cny-card.r4{border-color:#fbbf24;box-shadow:0 0 10px rgba(251,191,36,0.22)}
        .cny-card.eq{box-shadow:0 0 0 2px #4ade80}
        .cny-card-top{display:flex;align-items:center;gap:8px}
        .cny-card-art{width:46px;height:46px;border-radius:10px;background:rgba(255,255,255,0.06);display:flex;align-items:center;justify-content:center;flex-shrink:0;overflow:hidden}
        .cny-card-art img{width:42px;height:42px;object-fit:contain}
        .cny-card-name{font:900 13px PotatoSans,"PingFang SC",sans-serif;color:#fef3c7;line-height:1.2}
        .cny-card-desc{font-size:11px;color:#d6b8a8;line-height:1.3;flex:1}
        .cny-card-act{min-height:30px;border-radius:8px;border:1.5px solid #fbbf24;background:linear-gradient(180deg,#dc2626,#991b1b);color:#fef08a;font:900 12px TANum,PotatoSans,sans-serif;cursor:pointer}
        .cny-card-act.own{background:#166534;border-color:#4ade80;color:#dcfce7}
        .cny-card-act.eq{background:#1e3a8a;border-color:#60a5fa;color:#dbeafe}
        .cny-card-act:disabled{opacity:0.48;cursor:not-allowed}
        .cny-note{font-size:11px;color:#fcd34d;margin-top:6px;text-align:center}
      `;
      document.head.appendChild(st);
    }

    function ensureLobbyDom() {
      const to = document.getElementById('titleOverlay');
      if (!to) return;
      const card = to.querySelector('.title-screen-card') || to.querySelector('.screen-card');
      if (card) {
        if (getComputedStyle(card).position === 'static') card.style.position = 'relative';
        if (!document.getElementById('cny1Eaves')) {
          const ev = document.createElement('div');
          ev.id = 'cny1Eaves';
          ev.className = 'cny-eaves';
          ev.setAttribute('aria-hidden', 'true');
          ev.innerHTML = '<img id="cnyLanternL" class="cny-lantern l" alt=""><img id="cnyLanternR" class="cny-lantern r" alt="">';
          card.insertBefore(ev, card.firstChild);
        }
        if (!document.getElementById('cnyCoupletL')) {
          const cl = document.createElement('div'); cl.id = 'cnyCoupletL'; cl.className = 'cny-couplet l'; cl.setAttribute('aria-hidden', 'true'); cl.textContent = '骏羊报喜迎新岁';
          const cr = document.createElement('div'); cr.id = 'cnyCoupletR'; cr.className = 'cny-couplet r'; cr.setAttribute('aria-hidden', 'true'); cr.textContent = '土豆特工贺大年';
          const pc = document.createElement('img'); pc.id = 'cnyPapercut'; pc.className = 'cny-papercut'; pc.alt = ''; pc.setAttribute('aria-hidden', 'true');
          card.appendChild(cl); card.appendChild(cr); card.appendChild(pc);
        }
      }
      const sub = to.querySelector('.hero-sub');
      if (sub && !document.getElementById('cnyYearArt')) {
        const ya = document.createElement('div');
        ya.id = 'cnyYearArt';
        ya.className = 'cny-year-art';
        ya.textContent = '2027 丁未羊年大吉';
        sub.insertAdjacentElement('beforebegin', ya);
      }
      // 大厅主按钮下方「新春商店」按钮（CSS Grid order: 5）
      const acts = to.querySelector('.title-actions');
      if (acts && !document.getElementById('cnyShopBtn')) {
        const btn = document.createElement('button');
        btn.id = 'cnyShopBtn';
        btn.type = 'button';
        btn.innerHTML = '<img id="cnyBtnIco" class="cny-ico" alt=""><span>新春商店</span><span id="cnyBtnCoins" class="cny-coin-pill">0 铜钱</span><span class="cny-dot" aria-hidden="true"></span>';
        btn.addEventListener('click', () => openShop());
        acts.appendChild(btn);
      }
      if (!cnyCanvas) {
        cnyCanvas = document.createElement('canvas');
        cnyCanvas.id = 'cny1Canvas';
        cnyCanvas.setAttribute('aria-hidden', 'true');
        to.appendChild(cnyCanvas);
        cnyCtx = cnyCanvas.getContext('2d');
      }
    }

    function paintLobbySprites() {
      const lUrl = cropFrameDataURL('cny_lobby', 'cny_lantern');
      const pUrl = cropFrameDataURL('cny_lobby', 'cny_papercut_sheep');
      const rUrl = cropFrameDataURL('cny_lobby', 'cny_redpack_icon');
      const eUrl = cropFrameDataURL('cny_lobby', 'cny_emblem');
      if (lUrl) {
        const l1 = document.getElementById('cnyLanternL'), l2 = document.getElementById('cnyLanternR');
        if (l1 && l1.src !== lUrl) l1.src = lUrl;
        if (l2 && l2.src !== lUrl) l2.src = lUrl;
      }
      if (pUrl) {
        const pc = document.getElementById('cnyPapercut');
        if (pc && pc.src !== pUrl) pc.src = pUrl;
      }
      if (rUrl) {
        const bi = document.getElementById('cnyBtnIco');
        if (bi && bi.src !== rUrl) bi.src = rUrl;
      }
      if (eUrl && isFestiveActive()) {
        document.querySelectorAll('#titleOverlay .hero-emblem').forEach(img => {
          if (origEmblemSrc == null) origEmblemSrc = img.getAttribute('src') || '';
          if (img.src !== eUrl) img.src = eUrl;
        });
      }
      lobbyAtlasReady = !!(lUrl && pUrl && rUrl && eUrl);
    }

    function updateLobbyBtn() {
      const btn = document.getElementById('cnyShopBtn');
      if (!btn) return;
      const sch = resolveSchedule();
      btn.style.display = (on && sch.shopAllowed) ? 'flex' : 'none';
      const cEl = document.getElementById('cnyBtnCoins');
      if (cEl) cEl.textContent = `${data.coins} 铜钱`;
      btn.classList.toggle('has-dot', hasAffordableUnowned());
    }

    // 红火新春飘落金币/红纸/梅花 + 除夕烟花夜画布（30fps，进战斗立即停）
    function seedPetals() {
      const w = global.innerWidth || 390, h = global.innerHeight || 844;
      if (cnyCanvas) { cnyCanvas.width = w; cnyCanvas.height = h; }
      petals = [];
      const n = Math.min(48, Math.max(20, Math.round((w * h) / 22000)));
      for (let i = 0; i < n; i++) {
        const kind = i % 3; // 0 金币, 1 红纸, 2 梅花
        petals.push({
          kind,
          x: Math.random() * w, y: Math.random() * h,
          vy: 22 + Math.random() * 24, ph: Math.random() * Math.PI * 2,
          rot: Math.random() * Math.PI * 2, vr: (Math.random() - 0.5) * 2.2,
          sz: kind === 0 ? 5.5 : (kind === 1 ? 6 : 5)
        });
      }
    }

    function spawnLobbyFirework(w, h) {
      const cx = w * (0.18 + Math.random() * 0.64);
      const cy = h * (0.14 + Math.random() * 0.34);
      const cols = ['#fde047', '#f97316', '#ef4444', '#fb7185', '#fef08a'];
      const col = cols[Math.floor(Math.random() * cols.length)];
      for (let i = 0; i < 18; i++) {
        const a = (i / 18) * Math.PI * 2 + Math.random() * 0.2;
        const sp = 55 + Math.random() * 85;
        fwSparks.push({ x: cx, y: cy, vx: Math.cos(a) * sp, vy: Math.sin(a) * sp, life: 0.9, maxLife: 0.9, c: col, r: 2.6 + Math.random() * 1.8 });
      }
    }

    function shouldAnimateLobby() {
      if (!on || (currentPhase !== 'red' && !isFireworks) || isReducedMotion() || document.hidden) return false;
      const to = document.getElementById('titleOverlay');
      return !!(to && to.classList.contains('active'));
    }

    function stopLobbyAnim() {
      if (cnyRaf) { cancelAnimationFrame(cnyRaf); cnyRaf = 0; }
      if (cnyCanvas) cnyCanvas.classList.remove('active');
    }

    let fwCooldown = 0.6;
    function lobbyFrame(now) {
      cnyRaf = 0;
      if (!shouldAnimateLobby()) { stopLobbyAnim(); return; }
      if (cnyLastTs && (now - cnyLastTs) < 32) { cnyRaf = requestAnimationFrame(lobbyFrame); return; }
      const dt = Math.min(0.08, cnyLastTs ? (now - cnyLastTs) / 1000 : 0.033);
      cnyLastTs = now;
      cnyTicks++;
      const w = cnyCanvas.width, h = cnyCanvas.height;
      cnyCtx.clearRect(0, 0, w, h);

      for (let i = 0; i < petals.length; i++) {
        const p = petals[i];
        p.ph += dt * 1.8;
        p.rot += p.vr * dt;
        p.y += p.vy * dt;
        p.x += Math.sin(p.ph) * 16 * dt;
        if (p.y > h + 12) { p.y = -12; p.x = Math.random() * w; }
        cnyCtx.save();
        cnyCtx.translate(p.x, p.y);
        cnyCtx.rotate(p.rot);
        if (p.kind === 0) {
          cnyCtx.fillStyle = '#fbbf24'; cnyCtx.strokeStyle = '#92400e'; cnyCtx.lineWidth = 1.4;
          cnyCtx.beginPath(); cnyCtx.arc(0, 0, p.sz, 0, Math.PI * 2); cnyCtx.fill(); cnyCtx.stroke();
          cnyCtx.fillStyle = '#450a0a'; cnyCtx.fillRect(-1.8, -1.8, 3.6, 3.6);
        } else if (p.kind === 1) {
          cnyCtx.fillStyle = '#ef4444';
          cnyCtx.fillRect(-p.sz * 0.8, -p.sz * 0.5, p.sz * 1.6, p.sz);
        } else {
          cnyCtx.fillStyle = '#fda4af';
          cnyCtx.beginPath(); cnyCtx.arc(0, 0, p.sz * 0.85, 0, Math.PI * 2); cnyCtx.fill();
        }
        cnyCtx.restore();
      }

      if (isFireworks) {
        fwCooldown -= dt;
        if (fwCooldown <= 0 && fwSparks.length < 120) {
          spawnLobbyFirework(w, h);
          fwCooldown = 1.1 + Math.random() * 0.9;
        }
      }
      for (let i = fwSparks.length - 1; i >= 0; i--) {
        const s = fwSparks[i];
        s.life -= dt;
        if (s.life <= 0) { fwSparks.splice(i, 1); continue; }
        s.x += s.vx * dt; s.y += s.vy * dt; s.vy += 90 * dt;
        cnyCtx.globalAlpha = Math.max(0, s.life / s.maxLife);
        cnyCtx.fillStyle = s.c;
        cnyCtx.beginPath(); cnyCtx.arc(s.x, s.y, s.r, 0, Math.PI * 2); cnyCtx.fill();
      }
      cnyCtx.globalAlpha = 1;
      cnyRaf = requestAnimationFrame(lobbyFrame);
    }

    function syncLobbyAnim() {
      if (shouldAnimateLobby()) {
        if (!petals.length) seedPetals();
        if (cnyCanvas) cnyCanvas.classList.add('active');
        if (!cnyRaf) { cnyLastTs = 0; cnyRaf = requestAnimationFrame(lobbyFrame); }
      } else {
        stopLobbyAnim();
      }
    }

    function apply() {
      if (!on) return;
      const sch = resolveSchedule();
      currentPhase = sch.phase;
      isFireworks = sch.fireworks;
      isDoubleCoins = sch.doubleCoins;

      ensureLobbyDom();
      if (currentPhase === 'warm' || currentPhase === 'red') {
        document.documentElement.setAttribute('data-cny', currentPhase);
        const rb = document.getElementById('theme1Ribbon');
        if (rb) {
          if (currentPhase === 'warm') {
            rb.textContent = `瑞雪迎春 · 距 2027 羊年除夕还有 ${sch.daysToEve} 天`;
          } else if (isFireworks) {
            rb.textContent = '除夕烟花夜 · 福气铜钱双倍狂欢';
          } else {
            const bj = bjParts(nowMs());
            const md = bj.m * 100 + bj.d;
            rb.textContent = (md === 205) ? '除夕快乐 · 2027 丁未羊年' : (md >= 206 ? '新春快乐 · 2027 羊年大吉' : '红火新春 · 2027 丁未羊年');
          }
        }
        paintLobbySprites();
      } else {
        document.documentElement.removeAttribute('data-cny');
        if (origEmblemSrc) {
          document.querySelectorAll('#titleOverlay .hero-emblem').forEach(img => {
            if (img.src.startsWith('data:image/png')) img.src = origEmblemSrc;
          });
        }
      }
      updateLobbyBtn();
      syncLobbyAnim();
    }

    // ===== 新春商店 UI + 实时动画试穿预览 =====
    function ensureShopDom() {
      if (document.getElementById('cnyShopOverlay')) return;
      const ov = document.createElement('div');
      ov.id = 'cnyShopOverlay';
      ov.setAttribute('role', 'dialog');
      ov.setAttribute('aria-modal', 'true');
      ov.setAttribute('aria-label', '2027 羊年新春商店');
      ov.innerHTML = `
        <div class="cny-shop-card">
          <div class="cny-shop-head">
            <h2 class="cny-shop-title">2027 羊年 · 新春商店</h2>
            <div class="cny-head-right">
              <span id="cnyShopDbl" style="display:none;padding:3px 8px;border-radius:8px;background:#fde047;color:#7f1d1d;font-size:11px;font-weight:900;">铜钱 ×2 活动中</span>
              <span class="cny-bal"><img id="cnyBalIco" style="width:18px;height:18px;object-fit:contain;" alt=""><span id="cnyShopBal">0</span></span>
              <button type="button" id="cnyShopClose" class="cny-close">关闭</button>
            </div>
          </div>
          <div class="cny-shop-body">
            <div class="cny-preview-pane">
              <canvas id="cnyPreviewCv" width="240" height="240"></canvas>
              <div class="cny-prev-meta">
                <div id="cnyPrevLabel" style="font-weight:900;color:#fef08a;">实时试穿预览</div>
                <div id="cnyPrevDecor" style="margin-top:4px;min-height:20px;"></div>
                <div class="cny-prev-chars" id="cnyPrevChars"></div>
                <button type="button" id="cnyPrevReset" class="cny-mini-btn" style="margin-top:6px;">恢复已装备</button>
              </div>
            </div>
            <div class="cny-right-pane">
              <div class="cny-tabs" id="cnyTabs"></div>
              <div class="cny-grid" id="cnyGrid"></div>
              <div class="cny-note">纯免费游玩赚取福气铜钱（每波+通关+每日+成就补发），不接真钱，已兑换皮肤永久保留、全员通用</div>
            </div>
          </div>
        </div>`;
      document.body.appendChild(ov);
      ov.addEventListener('click', ev => { if (ev.target === ov) closeShop(); });
      document.getElementById('cnyShopClose').addEventListener('click', closeShop);
      document.getElementById('cnyPrevReset').addEventListener('click', () => { previewOverrides = null; renderPreviewMeta(); });
      document.addEventListener('keydown', ev => { if (ev.key === 'Escape' && shopOpen) closeShop(); });
    }

    function triggerCelebrate() {
      fuStampT = 1.1;
      celebBursts = [];
      const cols = ['#fde047', '#f97316', '#ef4444', '#4ade80', '#38bdf8'];
      for (let i = 0; i < 28; i++) {
        const a = (i / 28) * Math.PI * 2 + Math.random() * 0.2;
        const sp = 55 + Math.random() * 110;
        celebBursts.push({ x: 120, y: 118, vx: Math.cos(a) * sp, vy: Math.sin(a) * sp, life: 0.85, maxLife: 0.85, c: cols[i % cols.length], r: 3 + Math.random() * 2.5 });
      }
    }

    function previewItem(it) {
      if (!it) return;
      const base = Object.assign({}, data.equipped);
      if (it.kind === 'bundle') {
        it.parts.forEach(pid => {
          const p = ITEM_BY_ID[pid];
          if (p && p.slot) base[p.slot] = p.kind === 'skinTint' ? p.tint : p.id;
        });
        if (it.bonus) base.trail = it.bonus;
      } else if (it.slot) {
        base[it.slot] = it.kind === 'skinTint' ? it.tint : it.id;
      }
      previewOverrides = base;
      renderPreviewMeta(it.name);
    }

    function renderPreviewMeta(hintName) {
      const lbl = document.getElementById('cnyPrevLabel');
      if (lbl) lbl.textContent = hintName ? ('试穿：' + hintName) : '当前已装备造型';
      const eq = previewOverrides || data.equipped;
      const dec = document.getElementById('cnyPrevDecor');
      if (dec) {
        const fCss = frameCss(eq.frame);
        const fTag = eq.frame ? `<span style="display:inline-block;padding:1px 7px;border-radius:8px;font-size:10px;${fCss}color:#fef08a;">${ITEM_BY_ID[eq.frame]?.name || '头像框'}</span>` : '';
        const tTag = renderTitlePill(eq.title);
        const wTag = eq.wpnSkin ? `<span style="display:inline-block;margin-left:4px;padding:1px 6px;border-radius:6px;font-size:10px;background:rgba(220,38,38,0.45);border:1px solid #fbbf24;color:#fef08a;">${ITEM_BY_ID[eq.wpnSkin]?.name || ''}</span>` : '';
        dec.innerHTML = (fTag + tTag + wTag) || '<span style="color:#b48a78;font-size:11px;">点右侧商品卡片即可实时试穿</span>';
      }
      const chWrap = document.getElementById('cnyPrevChars');
      if (chWrap) {
        const picks = [['balanced', '全能'], ['onearm', '独臂'], ['engineer', '机械'], ['loudmouth', '大嗓门']];
        chWrap.innerHTML = picks.map(([id, nm]) => `<button type="button" class="cny-mini-btn${previewChar === id ? ' on' : ''}" data-pchar="${id}">${nm}</button>`).join('');
        chWrap.querySelectorAll('[data-pchar]').forEach(b => {
          b.onclick = () => {
            previewChar = b.dataset.pchar;
            if (global.__rig2) global.__rig2.loadPack(previewChar);
            renderPreviewMeta(hintName);
          };
        });
      }
    }

    function renderShopGrid() {
      const bal = document.getElementById('cnyShopBal');
      if (bal) bal.textContent = String(data.coins);
      const bi = document.getElementById('cnyBalIco');
      const rUrl = cropFrameDataURL('cny_lobby', 'cny_redpack_icon');
      if (bi && rUrl) bi.src = rUrl;
      const dbl = document.getElementById('cnyShopDbl');
      if (dbl) dbl.style.display = isDoubleCoins ? 'inline-block' : 'none';

      const tabsEl = document.getElementById('cnyTabs');
      if (tabsEl) {
        tabsEl.innerHTML = TABS.map(([id, nm]) => `<button type="button" class="cny-tab${activeTab === id ? ' on' : ''}" data-ctab="${id}">${nm}</button>`).join('');
        tabsEl.querySelectorAll('[data-ctab]').forEach(b => {
          b.onclick = () => { activeTab = b.dataset.ctab; renderShopGrid(); };
        });
      }
      const grid = document.getElementById('cnyGrid');
      if (!grid) return;
      const items = CATALOG.filter(it => it.tab === activeTab);
      grid.innerHTML = '';
      items.forEach(it => {
        const own = isOwned(it.id);
        const eqVal = it.kind === 'skinTint' ? it.tint : it.id;
        const isEq = !!(it.slot && data.equipped[it.slot] === eqVal);
        const cost = it.kind === 'bundle' ? bundlePrice(it) : it.price;
        const artUrl = (it.pack && (it.frame || it.previewFrame)) ? cropFrameDataURL(it.pack, it.frame || it.previewFrame) : null;
        let artHtml = '';
        if (artUrl) {
          artHtml = `<img src="${artUrl}" alt="${it.name}">`;
        } else if (it.kind === 'frame') {
          artHtml = `<span style="width:32px;height:32px;border-radius:8px;background:${it.badgeBg};${frameCss(it.id)}display:block;"></span>`;
        } else if (it.kind === 'title') {
          artHtml = `<span style="padding:3px 6px;border-radius:6px;background:rgba(127,29,29,0.75);border:1.5px solid #fbbf24;color:${it.color};font-size:10px;font-weight:900;">${it.titleText}</span>`;
        }
        let btnTxt = `${cost} 铜钱兑换`;
        let btnCls = 'cny-card-act';
        let disabled = false;
        if (it.setBonusOnly && !own) {
          btnTxt = '集齐吉羊4件赠送'; disabled = true;
        } else if (own && it.kind === 'bundle') {
          btnTxt = '已集齐'; btnCls += ' own'; disabled = true;
        } else if (own) {
          btnTxt = isEq ? '已装备（点卸下）' : '点击装备';
          btnCls += isEq ? ' eq' : ' own';
        } else if (data.coins < cost) {
          disabled = true;
        }
        const card = document.createElement('div');
        card.className = `cny-card r${it.rarity || 1}${isEq ? ' eq' : ''}`;
        card.setAttribute('data-cny-id', it.id);
        card.innerHTML = `
          <div class="cny-card-top">
            <div class="cny-card-art">${artHtml}</div>
            <div class="cny-card-name">${it.name}</div>
          </div>
          <div class="cny-card-desc">${it.desc}</div>
          <button type="button" class="${btnCls}" ${disabled ? 'disabled' : ''}>${btnTxt}</button>`;
        card.addEventListener('click', ev => {
          previewItem(it);
          if (ev.target && ev.target.tagName === 'BUTTON') {
            ev.stopPropagation();
            if (own && it.kind !== 'bundle') equip(it.id);
            else if (!own) buy(it.id);
          }
        });
        grid.appendChild(card);
      });
      renderPreviewMeta();
    }

    function startPreviewLoop() {
      if (previewRaf) cancelAnimationFrame(previewRaf);
      const cv = document.getElementById('cnyPreviewCv');
      if (!cv) return;
      const g = cv.getContext('2d');
      let last = performance.now() / 1000;
      const tick = () => {
        previewRaf = 0;
        if (!shopOpen) return;
        const now = performance.now() / 1000;
        const dt = Math.min(0.06, Math.max(0.008, now - last));
        last = now;
        g.clearRect(0, 0, cv.width, cv.height);
        const R = global.__rig2;
        const PR = global.PotatoRig2;
        if (R && PR) {
          const rec = R.getPack(previewChar);
          if (rec) {
            const cos = getCosmeticsForRig(previewOverrides || data.equipped);
            const vis = R.buildVisuals(previewChar, [], cos, true);
            // 金色烟花拖尾预览
            if (vis.trail === 'cny_gold_trail') {
              for (let k = 0; k < 5; k++) {
                const a = now * 3 + k * 1.25;
                g.fillStyle = k % 2 ? '#fde047' : '#f97316';
                g.globalAlpha = 0.72;
                g.beginPath(); g.arc(120 + Math.cos(a) * 68, 134 + Math.sin(a * 1.3) * 28, 4.5, 0, Math.PI * 2); g.fill();
              }
              g.globalAlpha = 1;
            }
            PR.draw(g, rec, 120, 140, {
              size: 138, state: 'walk', walkBlend: 0.75, t: now, facing: 1,
              skinTint: vis.skinTint, overrides: vis.overrides, handSpark: vis.handSpark,
              showShadow: true
            });
            // 武器外观子弹试飞预览
            if (cos.wpnSkin) {
              const bx = 38 + ((now * 140) % 165);
              drawBulletSkin(g, bx, 44, 0, 7, 3, now, false, cos.wpnSkin);
            }
          }
        }
        // 兑换礼花与红「福」印章
        for (let i = celebBursts.length - 1; i >= 0; i--) {
          const p = celebBursts[i];
          p.life -= dt;
          if (p.life <= 0) { celebBursts.splice(i, 1); continue; }
          p.x += p.vx * dt; p.y += p.vy * dt; p.vy += 150 * dt;
          g.globalAlpha = Math.max(0, p.life / p.maxLife);
          g.fillStyle = p.c;
          g.beginPath(); g.arc(p.x, p.y, p.r, 0, Math.PI * 2); g.fill();
        }
        g.globalAlpha = 1;
        if (fuStampT > 0) {
          fuStampT = Math.max(0, fuStampT - dt);
          const sc = fuStampT > 0.9 ? (1.8 - (1.1 - fuStampT) * 4) : 1;
          g.save();
          g.translate(186, 54);
          g.rotate(-0.18);
          g.scale(sc, sc);
          g.globalAlpha = Math.min(1, fuStampT * 2.2);
          g.fillStyle = '#b91c1c'; g.strokeStyle = '#fde047'; g.lineWidth = 3;
          g.beginPath(); if (g.roundRect) g.roundRect(-24, -24, 48, 48, 8); else g.rect(-24, -24, 48, 48);
          g.fill(); g.stroke();
          g.fillStyle = '#fef08a'; g.font = '900 28px PotatoSans,"PingFang SC",serif'; g.textAlign = 'center'; g.textBaseline = 'middle';
          g.fillText('福', 0, 2);
          g.restore();
        }
        previewRaf = requestAnimationFrame(tick);
      };
      previewRaf = requestAnimationFrame(tick);
    }

    function openShop() {
      if (!on) return;
      ensureShopDom();
      shopOpen = true;
      previewOverrides = null;
      try { if (typeof deps.getSelectedChar === 'function') previewChar = deps.getSelectedChar() || 'balanced'; } catch (e) {}
      if (global.__rig2) {
        global.__rig2.loadPack(previewChar);
        global.__rig2.loadPack('cny_cosmetics').then(() => { if (shopOpen) renderShopGrid(); });
        global.__rig2.loadPack('cny_lobby').then(() => { if (shopOpen) renderShopGrid(); });
      }
      document.getElementById('cnyShopOverlay').classList.add('active');
      renderShopGrid();
      startPreviewLoop();
    }

    function closeShop() {
      shopOpen = false;
      if (previewRaf) { cancelAnimationFrame(previewRaf); previewRaf = 0; }
      const ov = document.getElementById('cnyShopOverlay');
      if (ov) ov.classList.remove('active');
    }

    // ===== 战斗内新春元素（严守 P1-④ 配色红线与零数值改动）=====
    // 1. 地表烘焙淡色暗纹（极低对比暖褐 multiply，绝不用大面积亮红/亮金！）
    function bakeArenaDecals(g, halfArena) {
      if (!isFestiveActive()) return;
      g.save();
      g.globalCompositeOperation = 'multiply';
      g.globalAlpha = 0.14;
      const corners = [[-360, -360], [360, -360], [-360, 360], [360, 360]];
      for (const [cx, cy] of corners) {
        g.save();
        g.translate(halfArena + cx, halfArena + cy);
        g.rotate(Math.PI / 4);
        g.strokeStyle = '#3b261d';
        g.lineWidth = 3;
        g.strokeRect(-26, -26, 52, 52);
        g.rotate(-Math.PI / 4);
        g.fillStyle = '#3b261d';
        g.font = '900 26px PotatoSans,"PingFang SC",serif';
        g.textAlign = 'center'; g.textBaseline = 'middle';
        g.fillText('福', 0, 1);
        g.restore();
      }
      g.restore();
    }

    // 2. 新春武器外观子弹绘制（纯外观！零伤害/零射速/零碰撞半径改动）
    function getWeaponSkin(slotAp) {
      if (!on) return '';
      if (slotAp && slotAp.wpnSkin) return slotAp.wpnSkin;
      return data.equipped.wpnSkin || '';
    }
    function drawBulletSkin(ctx, x, y, ang, r, tier, t, isLaser, forcedSkin) {
      const sk = forcedSkin || data.equipped.wpnSkin;
      if (!on || !sk || isLaser) return false;
      ctx.save();
      ctx.translate(x, y);
      ctx.rotate(ang);
      const s = Math.max(7, (r || 5) * 1.85);
      if (sk === 'wpn_redpack') {
        ctx.fillStyle = '#dc2626'; ctx.strokeStyle = '#141118'; ctx.lineWidth = 2.2;
        ctx.beginPath();
        if (ctx.roundRect) ctx.roundRect(-s, -s * 0.72, s * 2, s * 1.44, 3);
        else ctx.rect(-s, -s * 0.72, s * 2, s * 1.44);
        ctx.fill(); ctx.stroke();
        ctx.strokeStyle = '#fde047'; ctx.lineWidth = 1.6;
        ctx.beginPath(); ctx.moveTo(-s * 0.7, -s * 0.55); ctx.lineTo(0, 0); ctx.lineTo(-s * 0.7, s * 0.55); ctx.stroke();
        ctx.fillStyle = '#fde047'; ctx.beginPath(); ctx.arc(s * 0.2, 0, Math.max(2, s * 0.24), 0, Math.PI * 2); ctx.fill();
      } else if (sk === 'wpn_firecracker') {
        ctx.fillStyle = '#ef4444'; ctx.strokeStyle = '#141118'; ctx.lineWidth = 2.2;
        ctx.beginPath();
        if (ctx.roundRect) ctx.roundRect(-s, -s * 0.45, s * 1.8, s * 0.9, 3);
        else ctx.rect(-s, -s * 0.45, s * 1.8, s * 0.9);
        ctx.fill(); ctx.stroke();
        ctx.fillStyle = '#fbbf24';
        ctx.fillRect(-s * 0.4, -s * 0.45, s * 0.28, s * 0.9);
        ctx.fillRect(s * 0.25, -s * 0.45, s * 0.25, s * 0.9);
        // 尾端火花点
        ctx.fillStyle = '#fef08a';
        ctx.beginPath(); ctx.arc(-s - 2, Math.sin(t * 32) * 1.8, 3.2, 0, Math.PI * 2); ctx.fill();
      } else {
        ctx.restore();
        return false;
      }
      ctx.restore();
      return true;
    }

    // 3. 击杀小概率蹦出「福」字碎屑（走现有飘字池 + 受画质档控制）
    let fuKillCd = 0;
    function onEnemyKill(enemy, addFloatFn) {
      if (!isFestiveActive() || !enemy || typeof addFloatFn !== 'function') return;
      try { if (global.__gfxm4 && global.__gfxm4.Q2 && global.__gfxm4.Q2.tier === 'low') return; } catch (e) {}
      const now = performance.now();
      if (now - fuKillCd < 650) return;
      if (Math.random() < 0.16) {
        fuKillCd = now;
        addFloatFn(enemy.x, enemy.y - 14, '福', '#fde047', 12);
      }
    }

    function merchantFestive() {
      return isFestiveActive();
    }

    function applyRemote(th) {
      if (th === 'cny' || th === 'winter' || th === 'off') {
        remoteTheme = th;
        apply();
      }
    }

    // 注册给 RIG2 的皮肤提供者（D34）
    if (on) {
      loadSave();
      global.__RIG2_COSMETIC_PROVIDER = () => getCosmeticsForRig();
      const onDomReady = () => {
        injectStyles();
        ensureLobbyDom();
        syncAchievements(false);
        apply();
        // 预加载新春大厅装饰图集并绘制到按钮/灯笼/窗花/徽标
        if (global.__rig2) {
          global.__rig2.loadPack('cny_lobby').then(() => { paintLobbySprites(); updateLobbyBtn(); });
          global.__rig2.loadPack('cny_cosmetics').then(() => {
            try { global.__rig2.invalidatePortraits(); global.__rig2.decorateCharSelect(); } catch (e) {}
          });
        }
        const to = document.getElementById('titleOverlay');
        if (to) {
          new MutationObserver(() => {
            syncLobbyAnim();
            if (to.classList.contains('active') && isFestiveActive() && global.CNY1Audio) {
              // 仅在音频已由用户手势解锁后轻启大厅新春五声伴奏
              if (global.PotatoAudio && global.PotatoAudio.ctx && global.PotatoAudio.ctx.state === 'running') {
                global.CNY1Audio.startLobbyBgm();
              }
            } else if (global.CNY1Audio) {
              global.CNY1Audio.stopLobbyBgm();
            }
          }).observe(to, { attributes: true, attributeFilter: ['class'] });
        }
        document.addEventListener('visibilitychange', () => {
          syncLobbyAnim();
          if (document.hidden && global.CNY1Audio) global.CNY1Audio.stopLobbyBgm();
        });
        global.addEventListener('resize', () => { if (currentPhase === 'red' || isFireworks) seedPetals(); });
        // 跟随「节日装扮」设置按钮变化即时同步
        const tb = document.getElementById('paThemeBtn');
        if (tb) tb.addEventListener('click', () => setTimeout(apply, 20));
      };
      if (document.readyState === 'loading') {
        global.addEventListener('DOMContentLoaded', onDomReady, { once: true });
      } else {
        setTimeout(onDomReady, 0);
      }
    }

    return {
      VER: 'cny1-20261204',
      on,
      CATALOG,
      TABS,
      get phase() { return currentPhase; },
      get fireworks() { return isFireworks; },
      get doubleCoins() { return isDoubleCoins; },
      get ticks() { return cnyTicks; },
      get coins() { return data.coins; },
      get owned() { return data.owned.slice(); },
      get equipped() { return Object.assign({}, data.equipped); },
      get shopOpen() { return shopOpen; },
      get lobbyAtlasReady() { return lobbyAtlasReady; },
      apply,
      applyRemote,
      isFestiveActive,
      merchantFestive,
      openShop,
      closeShop,
      buy,
      equip,
      isOwned,
      grantCoins,
      syncAchievements,
      onRunStart,
      onWaveFinish,
      onRunEnd,
      bakeArenaDecals,
      getWeaponSkin,
      drawBulletSkin,
      onEnemyKill,
      lbDecor,
      renderTitlePill,
      frameCss,
      getCosmeticsForRig,
      updateLobbyBtn
    };
  }

  global.CNY1Core = { create };
})(typeof window !== 'undefined' ? window : globalThis);
