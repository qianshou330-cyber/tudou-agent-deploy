#!/usr/bin/env python3
"""[ICON1] 手绘图标全面替换占位 emoji（A-E 全清零）+ M6 每日挑战/图鉴/成就弹窗统一木牌换皮。

基线：release_m7_audit（index.html md5 白名单 + anim-upgrade.js md5 白名单）。
输出：新目录（默认 release_icon1），拷贝全部资源 + 切图 icons/*.webp + 打 [ICON1] 补丁。
开关：?noicon1=1 一键关闭。
规则：基线 md5 白名单；锚点各命中 1 次；--out 已存在拒绝；--help 不构建；不修改已有目录。
"""
import argparse, hashlib, pathlib, shutil, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
ICONS_SRC = ROOT / 'art_src' / 'icon1' / 'out_icons'
BASES = {
    '6830221cf74745806931f698f699b7c5': 'release_m7_audit（M6 + HOTFIX1 + AUDIT）',
}
ANIM_MD5 = '6e3d336a425955e9d4259d15c68464a4'
MARK = '[ICON1]'

ICON1_CSS = """<style id="icon1Style">
/* [ICON1] 手绘图标内联样式 + M6 每日/图鉴/成就木牌换皮 */
.ico-i { width: 1.25em; height: 1.25em; object-fit: contain; vertical-align: -0.25em; display: inline-block; pointer-events: none; }
.codex-row { display: flex; align-items: center; gap: 8px; padding: 8px; border-radius: 10px;
  border: 2px solid #0e0b0a; background: linear-gradient(180deg, #3a2c21, #261c15); box-shadow: 0 2px 0 #0e0b0a; }
.codex-row.locked { opacity: 0.56; background: #1e1712; }
.codex-row-ico { width: 38px; height: 38px; flex: 0 0 38px; border-radius: 8px; background: rgba(0,0,0,0.35);
  border: 1.5px solid #0e0b0a; display: flex; align-items: center; justify-content: center; overflow: hidden; }
.codex-row-ico img { width: 34px; height: 34px; object-fit: contain; display: block; }
.codex-row.locked .codex-row-ico img { filter: brightness(0.18) contrast(1.2); }
.m6-wood-card { max-width: 480px; width: 100%; max-height: 86vh; overflow-y: auto;
  background: radial-gradient(circle at 50% 0%, #443326 0%, #261c15 72%);
  border: 4px solid #0e0b0a; border-radius: 16px 20px 17px 19px; padding: 16px; color: #fff7e6;
  box-shadow: 0 8px 0 #0e0b0a, inset 0 0 0 2px rgba(255,226,170,0.16); }
.m6-wood-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; gap: 8px; }
.m6-wood-title { display: inline-flex; align-items: center; gap: 6px; padding: 5px 14px;
  background: linear-gradient(180deg, #7c5634, #52361f); border: 2.5px solid #0e0b0a; border-radius: 10px;
  color: #fde047; font-size: 18px; font-weight: 900; box-shadow: 0 3px 0 #0e0b0a;
  text-shadow: 1px 0 0 #0e0b0a,-1px 0 0 #0e0b0a,0 1px 0 #0e0b0a,0 -1px 0 #0e0b0a,0 2px 0 #0e0b0a; }
.m6-wood-close { background: linear-gradient(180deg,#574234,#3b2b20); color: #fff7e6; border: 2px solid #0e0b0a;
  border-radius: 9px; padding: 6px 12px; font-weight: 900; cursor: pointer; box-shadow: 0 2px 0 #0e0b0a; min-height: 36px; }
.m6-wood-box { background: rgba(14,11,10,0.34); border: 2px solid #0e0b0a; border-radius: 11px; padding: 12px;
  font-size: 13px; line-height: 1.7; margin-bottom: 12px; color: #f3ead9; }
.m6-wood-tab { flex: 1; padding: 7px 6px; border-radius: 9px; border: 2px solid #0e0b0a; background: #2c2119;
  color: #d6c8b2; font-weight: 900; cursor: pointer; box-shadow: 0 2px 0 #0e0b0a; }
.m6-wood-tab.on { background: linear-gradient(180deg,#f5c249,#d98a1c); color: #1b1108; }
#hpShieldBadge { display: none; align-items: center; gap: 2px; margin-left: 5px; padding: 0 5px;
  background: rgba(56,189,248,0.22); border: 1.5px solid #38bdf8; border-radius: 7px; color: #bae6fd; font-size: 11px; font-weight: 900; }
#hpShieldBadge.on { display: inline-flex; }
</style>
"""

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('--base', required=True, help='基线目录（release_m7_audit）')
ap.add_argument('--out', default='release_icon1', help='产物目录（必须不存在）')
a = ap.parse_args()

P = lambda s: pathlib.Path(s) if pathlib.Path(s).is_absolute() else ROOT / s
base, out = P(a.base), P(a.out)

if not ICONS_SRC.is_dir() or len(list(ICONS_SRC.glob('*.webp'))) < 56:
    sys.exit(f'拒绝：切图目录 {ICONS_SRC} 不完整，请先运行 python3 tools/icon_cut.py')

raw = (base / 'index.html').read_bytes()
md5 = hashlib.md5(raw).hexdigest()
if md5 not in BASES:
    sys.exit(f'拒绝：基线 md5 {md5} 不在白名单 {list(BASES)}')
html = raw.decode('utf-8')
if MARK in html:
    sys.exit('拒绝：基线里已有 [ICON1]')
if out.exists():
    sys.exit(f'拒绝：{out} 已存在，不覆盖')

anim_path = base / 'anim_upgrade' / 'anim-upgrade.js'
anim_raw = anim_path.read_bytes()
anim_md5 = hashlib.md5(anim_raw).hexdigest()
if anim_md5 != ANIM_MD5:
    sys.exit(f'拒绝：anim-upgrade.js md5 {anim_md5} ≠ {ANIM_MD5}')
anim_js = anim_raw.decode('utf-8')

anchors = [
    # 0. CSS 注入
    ('IC-01 head 注入 ICON1 样式与 M6 木牌换皮样式',
     '</head>',
     ICON1_CSS + '</head>'),

    # 1. 静态 HTML 占位去 emoji（E 类）
    ('IC-02 静态占位 levelRerollBtn 去 emoji',
     '<button id="levelRerollBtn" class="btn-secondary" style="width:100%;" type="button">🎲 刷新强化 (🟢 4)</button>',
     '<button id="levelRerollBtn" class="btn-secondary" style="width:100%;" type="button">刷新强化 (4)</button>'),
    ('IC-03 静态占位 shopRerollBtn/nextWaveBtn 去 emoji',
     """        <button id="shopRerollBtn" class="btn-secondary" type="button">🎲 刷新 (🟢 5)</button>
        <button id="nextWaveBtn" class="btn-primary" type="button">⚔️ 进入第 2 波</button>""",
     """        <button id="shopRerollBtn" class="btn-secondary" type="button">刷新 (5)</button>
        <button id="nextWaveBtn" class="btn-primary" type="button">进入第 2 波</button>"""),
    ('IC-04 静态占位 endTitle 去 emoji',
     '<h2 id="endTitle" class="modal-title">💀 倒在异星竞技场</h2>',
     '<h2 id="endTitle" class="modal-title">倒在异星竞技场</h2>'),

    # 2. 注册 28 个新图标进 HAND_DRAWN_URLS + 暴露 __ICON1_IMG（在 HAND_DRAWN_IMGS 预加载之前）
    ('IC-05 HAND_DRAWN_IMGS 前注册 ICON1 图标与开关',
     '  const HAND_DRAWN_IMGS = {};\n',
     """  /* [ICON1] 手绘图标替换全部占位 emoji；?noicon1=1 一键关闭 */
  const ICON1_ON = !/(?:^|[?&])noicon1=1(?:&|$)/.test(location.search || '');
  window.__icon1 = { on: ICON1_ON, count: 28 };
  if (ICON1_ON) {
    ['orbit_sat','ricochet','revenge_heart','mag_coil','lucky_coin','berserk_mask','flame_boots','scarecrow',
     'crucible','clearance','dicecup','stamp','hotbarrel','sheath','dropturret','megaphone'].forEach(id => {
      HAND_DRAWN_URLS['item_' + id] = 'icons/item_' + id + '@2x.webp';
    });
    ['calendar','book','pin','bolt','shield','wheat','warn','magnifier','crown','gem','bomb','bell'].forEach(k => {
      HAND_DRAWN_URLS['ui_' + k] = 'icons/ui_' + k + '@2x.webp';
    });
  }
  const HAND_DRAWN_IMGS = {};
  window.__ICON1_IMG = k => (ICON1_ON && HAND_DRAWN_IMGS[k]) || null;
"""),

    # 3. imgIco 加 drop_crate 兜底 + 扩展 UI_ICONS
    ('IC-06 imgIco 兜底与 UI_ICONS 扩充 14 项',
     """  function imgIco(key, size = 18) {
    const src = (typeof HAND_DRAWN_URLS !== 'undefined' && HAND_DRAWN_URLS[key]) ? HAND_DRAWN_URLS[key] : '';
    return `<img class="ui-ico" src="${src}" alt="" style="width:${size}px;height:${size}px;object-fit:contain;">`;
  }
  const UI_ICONS = {""",
     """  function imgIco(key, size = 18) {
    const fb = (typeof HAND_DRAWN_URLS !== 'undefined' && HAND_DRAWN_URLS.drop_crate) ? HAND_DRAWN_URLS.drop_crate : '';
    const src = (typeof HAND_DRAWN_URLS !== 'undefined' && HAND_DRAWN_URLS[key]) ? HAND_DRAWN_URLS[key] : fb;
    return `<img class="ui-ico ico-i" src="${src}" alt="" onerror="if(!this.dataset.fb){this.dataset.fb=1;this.src='${fb}';}" style="width:${size}px;height:${size}px;object-fit:contain;">`;
  }
  function icon1Inline(key, size = 16) {
    const fb = (typeof HAND_DRAWN_URLS !== 'undefined' && HAND_DRAWN_URLS.drop_crate) ? HAND_DRAWN_URLS.drop_crate : '';
    const src = (typeof HAND_DRAWN_URLS !== 'undefined' && HAND_DRAWN_URLS[key]) ? HAND_DRAWN_URLS[key] : fb;
    return `<img class="ico-i" src="${src}" alt="" onerror="if(!this.dataset.fb){this.dataset.fb=1;this.src='${fb}';}" style="width:${size}px;height:${size}px;">`;
  }
  function icon1SetText(el, msg) { /* [ICON1] 安全替换开头 emoji 为手绘 img，正文用 TextNode */
    if (!el) return;
    const s = String(msg == null ? '' : msg);
    if (typeof ICON1_ON !== 'undefined' && !ICON1_ON) { el.textContent = s; return; }
    const map = [
      ['🏆', 'ui_trophy'], ['🌾', 'ui_wheat'], ['⚡', 'ui_bolt'], ['🔎', 'ui_magnifier'],
      ['📣', 'item_megaphone'], ['⚠', 'ui_warn'], ['🍀', 'item_clover'], ['🔒', 'ui_lock'],
      ['📅', 'ui_calendar'], ['📖', 'ui_book'], ['📍', 'ui_pin'], ['👑', 'ui_crown']
    ];
    let hit = null, rest = s;
    for (const [em, key] of map) {
      if (s.startsWith(em)) { hit = key; rest = s.slice(em.length).replace(/^\uFE0F?\s*/, ' '); break; }
    }
    if (!hit) { el.textContent = s; return; }
    el.textContent = '';
    const img = document.createElement('img');
    img.className = 'ico-i';
    img.alt = '';
    const fb = (typeof HAND_DRAWN_URLS !== 'undefined' && HAND_DRAWN_URLS.drop_crate) ? HAND_DRAWN_URLS.drop_crate : '';
    img.src = (typeof HAND_DRAWN_URLS !== 'undefined' && HAND_DRAWN_URLS[hit]) ? HAND_DRAWN_URLS[hit] : fb;
    img.onerror = function () { if (!this.dataset.fb) { this.dataset.fb = '1'; this.src = fb; } };
    el.appendChild(img);
    el.appendChild(document.createTextNode(rest));
  }
  const UI_ICONS = {
    calendar: (sz=18) => imgIco('ui_calendar', sz + 2),
    book:     (sz=18) => imgIco('ui_book', sz + 2),
    pin:      (sz=18) => imgIco('ui_pin', sz + 2),
    bolt:     (sz=18) => imgIco('ui_bolt', sz + 2),
    shield:   (sz=16) => imgIco('ui_shield', sz + 2),
    wheat:    (sz=18) => imgIco('ui_wheat', sz + 2),
    warn:     (sz=16) => imgIco('ui_warn', sz + 2),
    magnifier:(sz=18) => imgIco('ui_magnifier', sz + 2),
    crown:    (sz=18) => imgIco('ui_crown', sz + 2),
    star:     (sz=18) => imgIco('ui_star', sz + 2),
    gem:      (sz=18) => imgIco('ui_gem', sz + 2),
    bomb:     (sz=18) => imgIco('ui_bomb', sz + 2),
    bell:     (sz=18) => imgIco('ui_bell', sz + 2),
    clover:   (sz=16) => imgIco('item_clover', sz + 2),"""),

    # 4. showToast 与 sdSetUndo 使用安全 icon1SetText
    ('IC-07 showToast 使用 icon1SetText 渲染手绘图标',
     '    const el = document.getElementById(\'toast\');\n    el.textContent = msg;\n',
     '    const el = document.getElementById(\'toast\');\n    icon1SetText(el, msg); /* [ICON1] */\n'),
    ('IC-08 sdSetUndo 使用 icon1SetText 渲染手绘图标',
     '    el.querySelector(\'.sd-undo-txt\').textContent = label;\n',
     '    icon1SetText(el.querySelector(\'.sd-undo-txt\'), label); /* [ICON1] */\n'),

    # 5. M6 每日挑战弹窗换木牌风格 + 去 📅 emoji
    ('IC-09 openDailyModal 木牌换皮与去 emoji',
     """      ov.innerHTML = `<div style="max-width:440px;width:100%;max-height:86vh;overflow-y:auto;background:#1e1b26;border:3px solid #38bdf8;border-radius:16px;padding:18px;color:#f8fafc;">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
          <strong style="font-size:19px;color:#38bdf8;">📅 每日挑战 · ${spec.date}</strong>
          <button type="button" id="m6DailyClose" style="background:#334155;color:#fff;border:0;border-radius:8px;padding:4px 10px;cursor:pointer;">关闭</button>
        </div>
        <div style="background:#2a2536;border-radius:10px;padding:12px;font-size:13px;line-height:1.7;margin-bottom:12px;">""",
     """      const _icCal = (typeof ICON1_ON === 'undefined' || ICON1_ON) ? UI_ICONS.calendar(20) : '📅';
      ov.innerHTML = `<div class="m6-wood-card" style="max-width:440px;">
        <div class="m6-wood-head">
          <strong class="m6-wood-title">${_icCal} 每日挑战 · ${spec.date}</strong>
          <button type="button" id="m6DailyClose" class="m6-wood-close">关闭</button>
        </div>
        <div class="m6-wood-box">"""),

    # 6. M6 图鉴弹窗换木牌风格 + 怪物/武器/道具全配手绘图 + 去 📖 👑 emoji
    ('IC-10 openCodexModal 木牌换皮与三页签全配手绘图',
     """        if (tab === 'm') {
          rows = MONSTER_LIST.map(x => {
            const cnt = codex.m[x.id] || 0;
            return `<div style="padding:8px;border-radius:8px;background:${cnt ? '#2a2536' : '#181822'};border:1px solid ${cnt ? '#4ade80' : '#334155'};opacity:${cnt ? 1 : 0.55};">
              <div style="font-weight:800;font-size:13px;">${cnt ? x.name : '???'} <span style="font-size:11px;color:#fbbf24;">${x.tag}</span></div>
              <div style="font-size:11px;color:#94a3b8;">${cnt ? ('记录：' + cnt) : '未遭遇'}</div>
            </div>`;
          }).join('');
        } else if (tab === 'w') {
          const list = [];
          if (typeof WEAPONS !== 'undefined') Object.values(WEAPONS).forEach(w => list.push({ id: w.id, name: w.name, tag: '基础' }));
          if (typeof S2 !== 'undefined' && S2.EVOLUTIONS) Object.values(S2.EVOLUTIONS).forEach(e => list.push({ id: 'evo_' + e.evoId, name: e.name, tag: 'T4进化' }));
          rows = list.map(x => {
            const cnt = codex.w[x.id] || 0;
            return `<div style="padding:8px;border-radius:8px;background:${cnt ? '#2a2536' : '#181822'};border:1px solid ${cnt ? '#38bdf8' : '#334155'};opacity:${cnt ? 1 : 0.55};">
              <div style="font-weight:800;font-size:13px;">${cnt ? x.name : '???'} <span style="font-size:11px;color:#38bdf8;">${x.tag}</span></div>
              <div style="font-size:11px;color:#94a3b8;">${cnt ? '已收录' : '未获得'}</div>
            </div>`;
          }).join('');
        } else {
          const list = (typeof ITEMS !== 'undefined') ? ITEMS : [];
          rows = list.map(x => {
            const cnt = codex.i[x.id] || 0;
            return `<div style="padding:8px;border-radius:8px;background:${cnt ? '#2a2536' : '#181822'};border:1px solid ${cnt ? '#c084fc' : '#334155'};opacity:${cnt ? 1 : 0.55};">
              <div style="font-weight:800;font-size:13px;">${cnt ? (x.emoji + ' ' + x.name) : '???'}</div>
              <div style="font-size:11px;color:#94a3b8;">${cnt ? x.desc.slice(0, 22) : '未获得'}</div>
            </div>`;
          }).join('');
        }
        ov.innerHTML = `<div style="max-width:480px;width:100%;max-height:84vh;overflow-y:auto;background:#1e1b26;border:3px solid #a855f7;border-radius:16px;padding:16px;color:#f8fafc;">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
            <strong style="font-size:18px;color:#e9d5ff;">📖 特工图鉴 ${s.hat ? '👑' : ''}</strong>
            <button type="button" id="m6CodexClose" style="background:#334155;color:#fff;border:0;border-radius:8px;padding:4px 10px;cursor:pointer;">关闭</button>
          </div>
          <div style="display:flex;gap:8px;margin-bottom:10px;">
            <button type="button" data-ctab="m" style="flex:1;padding:7px;border-radius:8px;border:2px solid ${tab === 'm' ? '#fbbf24' : '#475569'};background:#2a2536;color:#fff;font-weight:800;cursor:pointer;">怪物 ${s.mGot}/${s.mTot}</button>
            <button type="button" data-ctab="w" style="flex:1;padding:7px;border-radius:8px;border:2px solid ${tab === 'w' ? '#fbbf24' : '#475569'};background:#2a2536;color:#fff;font-weight:800;cursor:pointer;">武器 ${s.wGot}/${s.wTot}</button>
            <button type="button" data-ctab="i" style="flex:1;padding:7px;border-radius:8px;border:2px solid ${tab === 'i' ? '#fbbf24' : '#475569'};background:#2a2536;color:#fff;font-weight:800;cursor:pointer;">道具 ${s.iGot}/${s.iTot}</button>
          </div>
          <div style="font-size:11px;color:#cbd5e1;margin-bottom:10px;">集齐任意一类图鉴即可永久解锁装饰徽章！当前：${s.hat ? '已佩戴徽章' : '待集齐'}</div>
          <div style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;">${rows}</div>
        </div>`;""",
     """        const _icOn = (typeof ICON1_ON === 'undefined' || ICON1_ON);
        const _fb = (typeof HAND_DRAWN_URLS !== 'undefined' && HAND_DRAWN_URLS.drop_crate) || '';
        const _icTag = src => `<div class="codex-row-ico"><img src="${src || _fb}" alt="" onerror="if(!this.dataset.fb){this.dataset.fb=1;this.src='${_fb}';}"></div>`;
        if (tab === 'm') {
          rows = MONSTER_LIST.map(x => {
            const cnt = codex.m[x.id] || 0;
            const mSrc = (typeof HAND_DRAWN_URLS !== 'undefined' && (HAND_DRAWN_URLS['en_' + x.id] || HAND_DRAWN_URLS['en_chaser'])) || _fb;
            return `<div class="codex-row ${cnt ? '' : 'locked'}">
              ${_icOn ? _icTag(mSrc) : ''}
              <div style="min-width:0;flex:1;"><div style="font-weight:800;font-size:13px;color:#fff7e6;">${cnt ? x.name : '???'} <span style="font-size:11px;color:#fbbf24;">${x.tag}</span></div>
              <div style="font-size:11px;color:#cbb99f;">${cnt ? ('记录：' + cnt) : '未遭遇'}</div></div>
            </div>`;
          }).join('');
        } else if (tab === 'w') {
          const list = [];
          if (typeof WEAPONS !== 'undefined') Object.values(WEAPONS).forEach(w => list.push({ id: w.id, baseId: w.id, name: w.name, tag: '基础' }));
          if (typeof S2 !== 'undefined' && S2.EVOLUTIONS) Object.entries(S2.EVOLUTIONS).forEach(([wid, e]) => list.push({ id: 'evo_' + e.evoId, baseId: wid, name: e.name, tag: 'T4进化' }));
          rows = list.map(x => {
            const cnt = codex.w[x.id] || 0;
            const wSrc = (typeof weaponUrl === 'function' ? weaponUrl(x.baseId, x.tag === 'T4进化' ? 3 : 1) : '') || _fb;
            return `<div class="codex-row ${cnt ? '' : 'locked'}">
              ${_icOn ? _icTag(wSrc) : ''}
              <div style="min-width:0;flex:1;"><div style="font-weight:800;font-size:13px;color:#fff7e6;">${cnt ? x.name : '???'} <span style="font-size:11px;color:#60a5fa;">${x.tag}</span></div>
              <div style="font-size:11px;color:#cbb99f;">${cnt ? '已收录' : '未获得'}</div></div>
            </div>`;
          }).join('');
        } else {
          const list = (typeof ITEMS !== 'undefined') ? ITEMS : [];
          rows = list.map(x => {
            const cnt = codex.i[x.id] || 0;
            const iSrc = (typeof HAND_DRAWN_URLS !== 'undefined' && HAND_DRAWN_URLS['item_' + x.id]) || _fb;
            return `<div class="codex-row ${cnt ? '' : 'locked'}">
              ${_icOn ? _icTag(iSrc) : ''}
              <div style="min-width:0;flex:1;"><div style="font-weight:800;font-size:13px;color:#fff7e6;">${cnt ? (_icOn ? x.name : (x.emoji + ' ' + x.name)) : '???'}</div>
              <div style="font-size:11px;color:#cbb99f;">${cnt ? x.desc.slice(0, 22) : '未获得'}</div></div>
            </div>`;
          }).join('');
        }
        const _icBook = _icOn ? UI_ICONS.book(18) : '📖';
        const _icHat = s.hat ? (_icOn ? UI_ICONS[s.hat === 'crown' ? 'crown' : (s.hat === 'star' ? 'star' : 'gem')](18) : '👑') : '';
        ov.innerHTML = `<div class="m6-wood-card">
          <div class="m6-wood-head">
            <strong class="m6-wood-title">${_icBook} 特工图鉴 ${_icHat}</strong>
            <button type="button" id="m6CodexClose" class="m6-wood-close">关闭</button>
          </div>
          <div style="display:flex;gap:8px;margin-bottom:10px;">
            <button type="button" data-ctab="m" class="m6-wood-tab ${tab === 'm' ? 'on' : ''}">怪物 ${s.mGot}/${s.mTot}</button>
            <button type="button" data-ctab="w" class="m6-wood-tab ${tab === 'w' ? 'on' : ''}">武器 ${s.wGot}/${s.wTot}</button>
            <button type="button" data-ctab="i" class="m6-wood-tab ${tab === 'i' ? 'on' : ''}">道具 ${s.iGot}/${s.iTot}</button>
          </div>
          <div style="font-size:11px;color:#d6c8b2;margin-bottom:10px;">集齐任意一类图鉴即可永久解锁装饰徽章！当前：${s.hat ? '已佩戴徽章' : '待集齐'}</div>
          <div style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;">${rows}</div>
        </div>`; /* [ICON1] */"""),

    # 7. 成就列表木牌暖棕化 + 手绘奖杯/锁图标
    ('IC-11 成就列表换木牌暖棕与手绘奖杯/锁图标',
     """          return `<div style="display:flex;justify-content:space-between;align-items:center;padding:8px 10px;margin-bottom:6px;border-radius:8px;background:${ok ? 'rgba(34,197,94,0.16)' : 'rgba(30,41,59,0.75)'};border:1px solid ${ok ? '#4ade80' : '#334155'};">
            <div><div style="font-weight:800;font-size:13px;color:${ok ? '#fef08a' : '#cbd5e1'};">${ok ? '🏆 ' : '🔒 '}${a.name}</div><div style="font-size:11px;color:#94a3b8;">${a.desc}</div></div>
            <span style="font-size:11px;font-weight:800;color:${ok ? '#4ade80' : '#64748b'};">${ok ? '已达成' : '未达成'}</span>
          </div>`;""",
     """          const _icA = (typeof ICON1_ON === 'undefined' || ICON1_ON) ? (ok ? UI_ICONS.trophy(15) : UI_ICONS.lock(15)) + ' ' : (ok ? '🏆 ' : '🔒 ');
          return `<div style="display:flex;justify-content:space-between;align-items:center;padding:8px 10px;margin-bottom:6px;border-radius:10px;background:${ok ? 'linear-gradient(180deg,#3d301d,#2b2116)' : 'linear-gradient(180deg,#2d241d,#221a14)'};border:2px solid #0e0b0a;box-shadow:0 2px 0 #0e0b0a;">
            <div><div style="font-weight:800;font-size:13px;color:${ok ? '#fef08a' : '#d6c8b2'};">${_icA}${a.name}</div><div style="font-size:11px;color:#b8a78f;">${a.desc}</div></div>
            <span style="font-size:11px;font-weight:900;color:${ok ? '#86ef6c' : '#8a7b66'};">${ok ? '已达成' : '未达成'}</span>
          </div>`; /* [ICON1] */"""),

    # 8. 战斗头顶徽章 26px 手绘图（C 类）
    ('IC-12 头顶徽章改为 26px 手绘图（无 emoji 退路）',
     """      // 图鉴集齐装饰徽章（主角头顶）
      if (codex.hat && gObj && gObj.player && state === 'playing' && net.mode !== 'client') {
        const sym = codex.hat === 'crown' ? '👑' : (codex.hat === 'star' ? '⭐' : '💎');
        c.save();
        c.font = '16px sans-serif';
        c.textAlign = 'center';
        c.fillText(sym, gObj.player.x, gObj.player.y - 36 + Math.sin(t * 4) * 2);
        c.restore();
      }""",
     """      // [ICON1] 图鉴集齐装饰徽章（主角头顶，26px 手绘图）
      if (codex.hat && gObj && gObj.player && state === 'playing' && net.mode !== 'client') {
        const py = gObj.player.y - 44 + Math.sin(t * 4) * 2.5;
        if (typeof ICON1_ON !== 'undefined' && !ICON1_ON) {
          const sym = codex.hat === 'crown' ? '👑' : (codex.hat === 'star' ? '⭐' : '💎');
          c.save(); c.font = '16px sans-serif'; c.textAlign = 'center'; c.fillText(sym, gObj.player.x, gObj.player.y - 36 + Math.sin(t * 4) * 2); c.restore();
        } else {
          const hk = codex.hat === 'crown' ? 'ui_crown' : (codex.hat === 'star' ? 'ui_star' : 'ui_gem');
          const him = (typeof HAND_DRAWN_IMGS !== 'undefined') && HAND_DRAWN_IMGS[hk];
          c.save();
          if (him && him.complete && him.naturalWidth > 0) {
            c.drawImage(him, gObj.player.x - 13, py - 13, 26, 26);
          } else {
            c.fillStyle = '#fbbf24'; c.strokeStyle = '#0e0b0a'; c.lineWidth = 2;
            c.beginPath(); c.arc(gObj.player.x, py, 7, 0, Math.PI * 2); c.fill(); c.stroke();
          }
          c.restore();
        }
      }"""),

    # 9. 大厅每日挑战 / 图鉴、暂停图鉴、联机标记按钮（D 类）
    ('IC-13 大厅/暂停/标记按钮换成手绘图标',
     """        db.textContent = '📅 每日挑战';
        db.addEventListener('click', () => openDailyModal());
        acts.appendChild(db);
      }
      if (acts && !document.getElementById('m6CodexBtn')) {
        const cb = document.createElement('button');
        cb.id = 'm6CodexBtn'; cb.type = 'button'; cb.className = 'btn-secondary';
        cb.style.cssText = 'order:6;min-height:46px;';
        cb.textContent = '📖 图鉴';
        cb.addEventListener('click', () => openCodexModal('m'));
        acts.appendChild(cb);
      }
      const pStack = document.querySelector('#pauseOverlay .btn-stack');
      if (pStack && !document.getElementById('pauseCodexBtn')) {
        const pcb = document.createElement('button');
        pcb.id = 'pauseCodexBtn'; pcb.type = 'button'; pcb.className = 'btn-secondary';
        pcb.textContent = '📖 图鉴';
        pcb.addEventListener('click', () => openCodexModal('m'));
        const qBtn = document.getElementById('quitBtn');
        if (qBtn && qBtn.parentElement === pStack) pStack.insertBefore(pcb, qBtn);
        else pStack.appendChild(pcb);
      }
      // 联机手机端紧凑战术标记按钮
      if (!document.getElementById('m6PingBtn')) {
        const pb = document.createElement('button');
        pb.id = 'm6PingBtn'; pb.type = 'button';
        pb.textContent = '📍标记';""",
     """        if (typeof ICON1_ON === 'undefined' || ICON1_ON) db.innerHTML = UI_ICONS.calendar(18) + ' 每日挑战'; else db.textContent = '📅 每日挑战';
        db.addEventListener('click', () => openDailyModal());
        acts.appendChild(db);
      }
      if (acts && !document.getElementById('m6CodexBtn')) {
        const cb = document.createElement('button');
        cb.id = 'm6CodexBtn'; cb.type = 'button'; cb.className = 'btn-secondary';
        cb.style.cssText = 'order:6;min-height:46px;';
        if (typeof ICON1_ON === 'undefined' || ICON1_ON) cb.innerHTML = UI_ICONS.book(18) + ' 图鉴'; else cb.textContent = '📖 图鉴';
        cb.addEventListener('click', () => openCodexModal('m'));
        acts.appendChild(cb);
      }
      const pStack = document.querySelector('#pauseOverlay .btn-stack');
      if (pStack && !document.getElementById('pauseCodexBtn')) {
        const pcb = document.createElement('button');
        pcb.id = 'pauseCodexBtn'; pcb.type = 'button'; pcb.className = 'btn-secondary';
        if (typeof ICON1_ON === 'undefined' || ICON1_ON) pcb.innerHTML = UI_ICONS.book(18) + ' 图鉴'; else pcb.textContent = '📖 图鉴';
        pcb.addEventListener('click', () => openCodexModal('m'));
        const qBtn = document.getElementById('quitBtn');
        if (qBtn && qBtn.parentElement === pStack) pStack.insertBefore(pcb, qBtn);
        else pStack.appendChild(pcb);
      }
      // 联机手机端紧凑战术标记按钮
      if (!document.getElementById('m6PingBtn')) {
        const pb = document.createElement('button');
        pb.id = 'm6PingBtn'; pb.type = 'button';
        if (typeof ICON1_ON === 'undefined' || ICON1_ON) pb.innerHTML = UI_ICONS.pin(15) + ' 标记'; else pb.textContent = '📍标记'; /* [ICON1] */"""),

    # 10. 商店标题鸿运、检视器警告与进化按钮
    ('IC-14 商店标题鸿运换四叶草手绘图',
     """<span class="sd-fortune ${_sdL < 0 ? 'neg' : ''}">🍀鸿运 ${_sdL} · 品质${_sdE >= 0 ? '+' : ''}${_sdE}%</span>""",
     """<span class="sd-fortune ${_sdL < 0 ? 'neg' : ''}">${(typeof ICON1_ON === 'undefined' || ICON1_ON) ? UI_ICONS.clover(14) + ' ' : '🍀'}鸿运 ${_sdL} · 品质${_sdE >= 0 ? '+' : ''}${_sdE}%</span>"""),
    ('IC-15 武器检视器 ⚠ 与 ⚡ 进化换成手绘图标',
     """${_sdLoss.length ? `<br><span class="sd-loss">⚠ ${_sdLoss.join('；')}</span>` : ''}
        </div>
        <div class="insp-btns">
          ${_s2Evo ? `<button id="doEvolveBtn" class="btn-merge" type="button" style="background:linear-gradient(135deg,#f59e0b,#ef4444);color:#fff;">⚡ 进化→${_s2Evo.name} (${_s2Evo.cost})</button>` : ''}""",
     """${_sdLoss.length ? `<br><span class="sd-loss">${(typeof ICON1_ON === 'undefined' || ICON1_ON) ? UI_ICONS.warn(13) : '⚠'} ${_sdLoss.join('；')}</span>` : ''}
        </div>
        <div class="insp-btns">
          ${_s2Evo ? `<button id="doEvolveBtn" class="btn-merge" type="button" style="background:linear-gradient(135deg,#f59e0b,#ef4444);color:#fff;">${(typeof ICON1_ON === 'undefined' || ICON1_ON) ? UI_ICONS.bolt(14) : '⚡'} 进化→${_s2Evo.name} (${_s2Evo.cost})</button>` : ''}"""),

    # 11. 血条护盾：文本去 🛡，改用护盾微徽章（不拖慢 HUD）
    ('IC-16 血条 cb1ShieldTag 改为手绘护盾徽章',
     "  function cb1ShieldTag(slot) { const s = cb1ShieldOfSlot(slot); return s >= 0.5 ? ` 🛡${Math.round(s)}` : ''; }\n",
     """  let _ic1LastSh = -1;
  function cb1ShieldTag(slot) {
    const s = cb1ShieldOfSlot(slot);
    if (typeof ICON1_ON !== 'undefined' && !ICON1_ON) return s >= 0.5 ? ` 🛡${Math.round(s)}` : '';
    if (slot === 0) {
      const n = s >= 0.5 ? Math.round(s) : 0;
      if (n !== _ic1LastSh) {
        _ic1LastSh = n;
        let b = document.getElementById('hpShieldBadge');
        const hpEl = document.getElementById('hpText');
        if (!b && hpEl && hpEl.parentElement) {
          b = document.createElement('span'); b.id = 'hpShieldBadge'; hpEl.parentElement.appendChild(b);
        }
        if (b) { b.classList.toggle('on', n > 0); if (n > 0) b.innerHTML = UI_ICONS.shield(12) + ' ' + n; }
      }
      return '';
    }
    return s >= 0.5 ? ` +盾${Math.round(s)}` : '';
  } /* [ICON1] */
"""),

    # 12. 侦探「🔎 嫌犯!」飘字与绘制（联机发纯文字，老房主发来的也自动转图标）
    ('IC-17 名侦探嫌犯飘字联机发纯文字且本地带图标',
     "addFloatText(pick.x, pick.y - pick.radius - 18, '🔎 嫌犯!', '#fde047', 16);",
     "addFloatText(pick.x, pick.y - pick.radius - 18, (typeof ICON1_ON === 'undefined' || ICON1_ON) ? '嫌犯!' : '🔎 嫌犯!', '#fde047', 16, 'ui_magnifier'); /* [ICON1] */"),
    ('IC-18 addFloatText 支持可选 icon 字段且联机只传纯文字',
     """  function addFloatText(x, y, text, color = '#fff', size = 14) {
    if (game.floatTexts.length > 60) game.floatTexts.shift();
    game.floatTexts.push(FEEL1.initFloat({ x, y, text, color, size, life: 0.65, maxLife: 0.65, vy: -48 })); // [FEEL1]
    if (net.mode === 'host' && net.pendingFloats.length < 14) {
      net.pendingFloats.push([Math.round(x), Math.round(y), text, color, size]);
    }
  }""",
     """  function addFloatText(x, y, text, color = '#fff', size = 14, icon = null) { /* [ICON1] */
    let clean = String(text || '');
    if ((typeof ICON1_ON === 'undefined' || ICON1_ON) && clean.startsWith('🔎')) {
      clean = clean.replace(/^🔎\s*/, '');
      if (!icon) icon = 'ui_magnifier';
    }
    if (game.floatTexts.length > 60) game.floatTexts.shift();
    game.floatTexts.push(FEEL1.initFloat({ x, y, text: clean, color, size, icon, life: 0.65, maxLife: 0.65, vy: -48 }));
    if (net.mode === 'host' && net.pendingFloats.length < 14) {
      net.pendingFloats.push([Math.round(x), Math.round(y), clean, color, size]);
    }
  }"""),
    ('IC-19 drawFloatTextItem 先画手绘图标再画纯文字',
     """  function drawFloatTextItem(ft) {
    const raw = String(ft.text || '');""",
     """  function drawFloatTextItem(ft) {
    let raw = String(ft.text || '');
    let ftIco = ft.icon || null;
    if ((typeof ICON1_ON === 'undefined' || ICON1_ON) && raw.startsWith('🔎')) { raw = raw.replace(/^🔎\s*/, ''); ftIco = 'ui_magnifier'; } /* [ICON1] */"""),
    ('IC-20 drawFloatTextItem 绘制图标节点',
     "    if (VFX2.drawText(ctx, raw, ft.color, sz, isCrit ? 6 : 5, ft.x, ft.y)) return; // [VFX2] 同样的字，预渲染位图 1 次 drawImage\n",
     """    if (ftIco && (typeof ICON1_ON === 'undefined' || ICON1_ON)) {
      const im = HAND_DRAWN_IMGS[ftIco];
      if (im && im.complete && im.naturalWidth > 0) {
        const isz = Math.round(sz * 0.95);
        ctx.drawImage(im, ft.x - isz - sz * 1.15, ft.y - isz * 0.85, isz, isz);
      }
    }
    if (VFX2.drawText(ctx, raw, ft.color, sz, isCrit ? 6 : 5, ft.x, ft.y)) return; // [VFX2] 同样的字，预渲染位图 1 次 drawImage
"""),

    # 13. 应援喇叭光环文字去掉 📣，改画手绘喇叭图标
    ('IC-21 应援喇叭光环改用手绘喇叭图标',
     """      const txt = `📣 攻速+${SD.mega.as}% 移速+${SD.mega.spd}%`;
      ctx.strokeStyle = '#141118'; ctx.lineWidth = 4; ctx.strokeText(txt, p.x, p.y + 50);
      ctx.fillStyle = '#f9a8d4'; ctx.fillText(txt, p.x, p.y + 50);""",
     """      const _icM = (typeof ICON1_ON === 'undefined' || ICON1_ON);
      const txt = (_icM ? '' : '📣 ') + `攻速+${SD.mega.as}% 移速+${SD.mega.spd}%`;
      ctx.strokeStyle = '#141118'; ctx.lineWidth = 4; ctx.strokeText(txt, p.x + (_icM ? 9 : 0), p.y + 50);
      ctx.fillStyle = '#f9a8d4'; ctx.fillText(txt, p.x + (_icM ? 9 : 0), p.y + 50);
      if (_icM && HAND_DRAWN_IMGS.item_megaphone && HAND_DRAWN_IMGS.item_megaphone.complete) {
        const tw = ctx.measureText(txt).width;
        ctx.drawImage(HAND_DRAWN_IMGS.item_megaphone, p.x + 9 - tw / 2 - 20, p.y + 37, 17, 17);
      } /* [ICON1] */"""),
]

for desc, old, new in anchors:
    c = html.count(old)
    if c != 1:
        sys.exit(f'锚点失败：{desc} 命中 {c} 次（期望 1）\n  片段: {old[:140]!r}')
    html = html.replace(old, new, 1)

# 补丁 anim-upgrade.js 自爆怪 💣
ANIM_OLD = "          ctx.strokeText('💣', 0, -en.radius - 8); ctx.fillText('!', 0, -en.radius - 8);\n"
ANIM_NEW = """          var _bImg = (typeof window !== 'undefined' && window.__ICON1_IMG) ? window.__ICON1_IMG('ui_bomb') : null; /* [ICON1] */
          if (_bImg && _bImg.complete && _bImg.naturalWidth > 0) {
            ctx.drawImage(_bImg, -11, -en.radius - 26, 22, 22);
          } else {
            ctx.beginPath(); ctx.arc(0, -en.radius - 14, 9, 0, Math.PI * 2);
            ctx.fillStyle = '#ef4444'; ctx.fill(); ctx.lineWidth = 2.5; ctx.strokeStyle = '#141118'; ctx.stroke();
            ctx.fillStyle = '#fde047'; ctx.fillText('!', 0, -en.radius - 9);
          }
"""
if anim_js.count(ANIM_OLD) != 1:
    sys.exit('锚点失败：anim-upgrade.js 💣 未精确命中 1 次')
anim_js = anim_js.replace(ANIM_OLD, ANIM_NEW, 1)

shutil.copytree(base, out)
icons_out = out / 'icons'
icons_out.mkdir(exist_ok=True)
copied = 0
for wp in sorted(ICONS_SRC.glob('*.webp')):
    shutil.copy2(wp, icons_out / wp.name)
    copied += 1

(out / 'index.html').write_text(html, encoding='utf-8')
(out / 'anim_upgrade' / 'anim-upgrade.js').write_text(anim_js, encoding='utf-8')
out_md5 = hashlib.md5((out / 'index.html').read_bytes()).hexdigest()
print(f'[apply_icon1] OK: {base.name} ({md5[:8]}) -> {out.name} ({out_md5})')
print(f'  锚点 {len(anchors)} + anim-upgrade.js 1 全命中 | {MARK} 标记 {html.count(MARK)} 处 | 拷贝图标 {copied} 个')
