  /* ===== [EARLY_EASE][PACE][SHOP_READ] M7a 手感、节奏与商店反馈模块 ===== */
  const M7A = (function () {
    const q = location.search || '';
    const easeOn = !/(?:^|[?&])noease=1(?:&|$)/.test(q);
    const paceOn = !/(?:^|[?&])nopace=1(?:&|$)/.test(q);
    const shopReadOn = !/(?:^|[?&])noshopread=1(?:&|$)/.test(q);

    const SPD_KEY = 'tudou_m7a_spd';
    let speed = 1;
    try { if (localStorage.getItem(SPD_KEY) === '2') speed = 2; } catch (e) {}

    // --- G1 [EARLY_EASE] ---
    function shopFirstReroll(w) {
      w = Math.max(1, w | 0);
      if (!easeOn) return Math.max(4, Math.round(3 + w * 1.5));
      return Math.max(1, Math.floor(0.75 * w) + Math.floor(0.4 * w));
    }
    function nextShopReroll(cur, w) {
      w = Math.max(1, w | 0);
      if (!easeOn) return Math.round(cur * 1.35 + 2);
      return cur + Math.max(1, Math.floor(0.5 * w));
    }
    function levelFirstReroll(w) {
      w = Math.max(1, w | 0);
      if (easeOn && w <= 5) return 2;
      return Math.max(3, Math.round(3 + w * 1.2));
    }
    function nextLevelReroll(cur, w) {
      w = Math.max(1, w | 0);
      if (easeOn && w <= 5) return cur + 1;
      return Math.round(cur * 1.45 + 1);
    }
    function earlyEnemyMult(w, dCfg) {
      if (!easeOn || w > 6) return 1;
      const hm = (dCfg && dCfg.hpMult) ? dCfg.hpMult : 1.0;
      let base = 0.78;
      if (hm < 0.9) base = 0.66;
      else if (hm <= 1.08) base = 0.70;
      else if (hm <= 1.20) base = 0.72;
      else if (hm <= 1.32) base = 0.74;
      else if (hm <= 1.46) base = 0.76;
      else base = 0.78;
      return base + (1 - base) * ((w - 1) / 6);
    }
    function wave1MatBonus(mat, w) {
      if (!easeOn || w !== 1 || mat <= 0) return mat;
      const v = mat * 1.2;
      const fl = Math.floor(v);
      return fl + (gRnd() < (v - fl) ? 1 : 0);
    }
    function ensureEarlyShelf(out, w) {
      if (!easeOn || w > 2) return;
      const maxSlots = (typeof M8 !== 'undefined' && M8 && M8.maxWeaponSlots) ? M8.maxWeaponSlots() : 6;
      if (maxSlots <= 0) return; // 不能拿武器的角色（如铁头/和平）不强塞武器
      const { L } = sdStatsWave();
      const unlocked = [];
      for (let i = 0; i < out.length; i++) if (out[i] && !out[i].locked && !out[i].sold) unlocked.push(i);
      if (unlocked.length < 2) return;
      const cntW = () => out.filter(o => o && o.kind === 'weapon').length;
      const cntI = () => out.filter(o => o && o.kind === 'item').length;
      // 尽量保证 2 把武器 + 2 件道具
      for (const idx of unlocked) {
        if (cntW() >= 2) break;
        if (out[idx].kind === 'item' && cntI() > 2) {
          const tier = sdRollTier('weapon', w, L);
          const others = out.filter((o, j) => j !== idx && o);
          const id = sdPickFamily(tier, others, true) || sdPickFamily(tier, others, false);
          if (id) out[idx] = { kind: 'weapon', id, tier, price: sdWeaponPrice(id, tier, w), locked: false, sold: false, matching: sdIsMatching(id, tier) };
        }
      }
      for (const idx of unlocked) {
        if (cntI() >= 2) break;
        if (out[idx].kind === 'weapon' && cntW() > 2) {
          const it = sdRollItem(w, L, game.items);
          if (it) out[idx] = { kind: 'item', id: it.id, tier: it.tier, price: sdItemPrice(it, w), locked: false, sold: false };
        }
      }
      // 确保至少 1 把武器与当前持有武器同标签
      const hasMatch = out.some(o => o && !o.sold && o.kind === 'weapon' && sdIsMatching(o.id, o.tier));
      if (!hasMatch) {
        const wIdx = unlocked.find(i => out[i] && out[i].kind === 'weapon');
        if (wIdx != null) {
          const tier = sdRollTier('weapon', w, L);
          const others = out.filter((o, j) => j !== wIdx && o);
          const id = sdPickFamily(tier, others, true);
          if (id) out[wIdx] = { kind: 'weapon', id, tier, price: sdWeaponPrice(id, tier, w), locked: false, sold: false, matching: true };
        }
      }
    }

    // --- G6 [PACE] ---
    function waveDuration(w) {
      w = Math.max(1, w | 0);
      if (!paceOn) return Math.min(55, 20 + w * 3);
      return w === 20 ? 90 : Math.min(60, 15 + 5 * w);
    }
    function effectiveSpeed() {
      if (!paceOn) return 1;
      try { if (typeof isCoopMode === 'function' && isCoopMode()) return 1; } catch (e) {}
      return speed === 2 ? 2 : 1;
    }
    function syncSpeedUI() {
      const btn = document.getElementById('m7aSpeedBtn');
      const pill = document.getElementById('m7aSpdPill');
      const coop = (typeof isCoopMode === 'function') ? isCoopMode() : false;
      if (btn) {
        btn.style.display = (!paceOn || coop) ? 'none' : '';
        btn.textContent = `游戏倍速：${speed === 2 ? '2× 加速' : '1× 正常'}`;
      }
      if (pill) {
        const show = paceOn && !coop && speed === 2 && state === 'playing';
        pill.classList.toggle('show', show);
        pill.textContent = '2× 加速';
      }
    }
    function setSpeed(v) {
      speed = (v === 2) ? 2 : 1;
      try { localStorage.setItem(SPD_KEY, String(speed)); } catch (e) {}
      syncSpeedUI();
    }
    function toggleSpeed() {
      if (!paceOn) return;
      if (typeof isCoopMode === 'function' && isCoopMode()) { showToast('联机模式不支持倍速'); return; }
      setSpeed(speed === 2 ? 1 : 2);
      showToast(speed === 2 ? '已开启单人 2× 加速（正常计入排行榜）' : '已切回 1× 正常速度');
    }
    function initSpeedControls() {
      if (!paceOn) return;
      const pStack = document.querySelector('#pauseOverlay .btn-stack');
      if (pStack && !document.getElementById('m7aSpeedBtn')) {
        const b = document.createElement('button');
        b.id = 'm7aSpeedBtn';
        b.type = 'button';
        b.className = 'btn-secondary';
        b.textContent = `游戏倍速：${speed === 2 ? '2× 加速' : '1× 正常'}`;
        b.addEventListener('click', toggleSpeed);
        const quit = document.getElementById('quitBtn');
        if (quit && quit.parentNode === pStack) pStack.insertBefore(b, quit);
        else pStack.appendChild(b);
      }
      if (!document.getElementById('m7aSpdPill')) {
        const p = document.createElement('button');
        p.id = 'm7aSpdPill';
        p.type = 'button';
        p.title = '点击切换 1× / 2× 游戏速度';
        p.addEventListener('click', toggleSpeed);
        document.body.appendChild(p);
      }
      syncSpeedUI();
    }

    // --- G7 [SHOP_READ] ---
    const STAT_NAMES = {
      maxHp: '最大生命', hpRegen: '生命再生', lifeSteal: '生命窃取', dmgPct: '伤害',
      meleeDmg: '近战伤害', rangedDmg: '远程伤害', attackSpeed: '攻速', crit: '暴击',
      armor: '护甲', dodge: '闪避', speedPct: '移速', range: '射程',
      pickupRange: '拾取范围', harvesting: '收获', fortune: '鸿运', extraTurrets: '炮台'
    };
    const PCT_STATS = new Set(['lifeSteal', 'dmgPct', 'attackSpeed', 'crit', 'dodge', 'speedPct']);
    function calcWeaponDps(wInst, eff) {
      if (!wInst || !WEAPONS[wInst.id]) return 0;
      const ws = cb1WeaponStats(wInst, eff || getEffectiveStats(), null);
      const def = ws.def;
      const pellets = (def.pellets || 1) + (def.id === 'shotgun' && (wInst.tier || 1) >= 3 ? 1 : 0);
      const critFactor = 1 + (clamp(ws.crit, 0, 100) / 100) * ((ws.critMult || 1.5) - 1);
      return (ws.dmg * pellets * critFactor) / Math.max(0.08, ws.cd);
    }
    function calcTotalDps(weapons, eff) {
      let tot = 0;
      for (const w of (weapons || [])) tot += calcWeaponDps(w, eff);
      return tot;
    }
    let tipEl = null;
    function ensureTip() {
      if (!tipEl) {
        tipEl = document.getElementById('m7aShopTip');
        if (!tipEl) {
          tipEl = document.createElement('div');
          tipEl.id = 'm7aShopTip';
          document.body.appendChild(tipEl);
        }
      }
      return tipEl;
    }
    function hideTip() { if (tipEl) tipEl.classList.remove('show'); }
    function buildOfferTipHtml(offer) {
      const eff = getEffectiveStats();
      if (offer.kind === 'weapon') {
        const wDef = WEAPONS[offer.id];
        if (!wDef) return '';
        const cand = { id: offer.id, tier: offer.tier, q: 0 };
        const candDps = calcWeaponDps(cand, eff);
        const curDpsList = (game.weapons || []).map(w => calcWeaponDps(w, eff));
        let cmpHtml = '';
        if (curDpsList.length > 0) {
          const minDps = Math.min(...curDpsList);
          const diff = candDps - minDps;
          const pct = minDps > 0 ? Math.round((diff / minDps) * 100) : 0;
          const cls = diff >= 0 ? 'm7a-up' : 'm7a-dn';
          const sgn = diff >= 0 ? '+' : '';
          cmpHtml = `<div class="m7a-tip-row"><span>对比最弱槽位</span><span class="${cls}">${sgn}${diff.toFixed(1)} (${sgn}${pct}%)</span></div>`;
        }
        // 套装预览
        const curSyns = {};
        for (const sy of getActiveSynergies()) curSyns[sy.tag] = sy;
        const synLines = [];
        for (const tg of (wDef.tags || [])) {
          const prev = curSyns[tg] ? curSyns[tg].count : 0;
          const nxt = prev + 1;
          const nextReq = nxt <= 2 ? 2 : (nxt <= 4 ? 4 : 6);
          if (nxt === 2 || nxt === 4 || nxt === 6) {
            synLines.push(`<div class="m7a-syn">买下即凑齐 ${tg} ${nxt}/${nxt}</div>`);
          } else {
            synLines.push(`<div class="m7a-tip-row"><span>套装推进</span><span class="m7a-up">${tg} ${nxt}/${nextReq}</span></div>`);
          }
        }
        return `<div class="m7a-tip-title">${wDef.name} · 战力预览</div>`
          + `<div class="m7a-tip-row"><span>预计单把秒伤</span><span class="m7a-up">${candDps.toFixed(1)}</span></div>`
          + cmpHtml + synLines.join('');
      } else {
        const it = ITEMS.find(x => x.id === offer.id);
        if (!it) return '';
        const eff2 = { ...eff };
        const rows = [];
        Object.entries(it.effects || {}).forEach(([k, v]) => {
          if (!v) return;
          eff2[k] = (eff2[k] || 0) + v;
          const nm = STAT_NAMES[k] || k;
          const unit = PCT_STATS.has(k) ? '%' : '';
          const cls = v > 0 ? 'm7a-up' : 'm7a-dn';
          rows.push(`<div class="m7a-tip-row"><span>${nm}</span><span class="${cls}">${v > 0 ? '+' : ''}${v}${unit}</span></div>`);
        });
        const d0 = calcTotalDps(game.weapons, eff);
        const d1 = calcTotalDps(game.weapons, eff2);
        let dpsRow = '';
        if (d0 > 0 && Math.abs(d1 - d0) > 0.05) {
          const diff = d1 - d0;
          const pct = Math.round((diff / d0) * 100);
          const cls = diff >= 0 ? 'm7a-up' : 'm7a-dn';
          const sgn = diff >= 0 ? '+' : '';
          dpsRow = `<div class="m7a-tip-row"><span>预计总秒伤</span><span class="${cls}">${sgn}${diff.toFixed(1)} (${sgn}${pct}%)</span></div>`;
        }
        if (!rows.length && !dpsRow) rows.push(`<div>触发型特殊机制，无直接面板改动</div>`);
        return `<div class="m7a-tip-title">${it.name} · 属性变化</div>` + rows.join('') + dpsRow;
      }
    }
    function showTipForCard(card, offer) {
      if (!shopReadOn || !offer || offer.sold) { hideTip(); return; }
      const html = buildOfferTipHtml(offer);
      if (!html) return;
      const el = ensureTip();
      el.innerHTML = html;
      el.classList.add('show');
      const r = card.getBoundingClientRect();
      const tw = el.offsetWidth || 220;
      const th = el.offsetHeight || 88;
      let left = r.left + (r.width - tw) / 2;
      left = Math.max(8, Math.min(window.innerWidth - tw - 8, left));
      let top = r.top - th - 8;
      if (top < 8) top = Math.min(window.innerHeight - th - 8, r.bottom + 8);
      el.style.left = Math.round(left) + 'px';
      el.style.top = Math.round(top) + 'px';
    }
    function attachShopPreviews() {
      hideTip();
      if (!shopReadOn) return;
      const grid = document.getElementById('shopGrid');
      if (!grid || !game || !game.shopOffers) return;
      const cards = grid.querySelectorAll('.shop-item');
      cards.forEach((card, idx) => {
        const offer = game.shopOffers[idx];
        if (!offer || offer.sold) return;
        card.addEventListener('mouseenter', () => showTipForCard(card, offer));
        card.addEventListener('mouseleave', hideTip);
        card.addEventListener('click', (ev) => {
          if (ev.target && ev.target.closest('button')) return;
          if (tipEl && tipEl.classList.contains('show') && tipEl.dataset.idx === String(idx)) {
            hideTip();
          } else {
            showTipForCard(card, offer);
            if (tipEl) tipEl.dataset.idx = String(idx);
          }
        });
      });
    }
    function snapshotSynergies() {
      const m = {};
      try { for (const s of getActiveSynergies()) m[s.tag] = s.lv; } catch (e) {}
      return m;
    }
    function checkSynergyUp(prevMap) {
      if (!shopReadOn || !prevMap) return;
      try {
        for (const s of getActiveSynergies()) {
          if (s.lv > (prevMap[s.tag] || 0)) {
            SFX.merge();
            const d = (s.def && s.def.desc && s.def.desc[s.lv - 1]) ? s.def.desc[s.lv - 1] : '';
            showToast(`套装激活：${s.tag} ${s.count}/${s.def ? s.def.tiers[s.lv - 1] : 6}（${d}）`);
            break;
          }
        }
      } catch (e) {}
    }
    function onCritKill(enemy, dmg) {
      if (!shopReadOn || !enemy) return;
      try {
        game.rings.push({ x: enemy.x, y: enemy.y, r: 10, maxR: 54, color: '#fde047', life: 0.24, maxLife: 0.24 });
        SFX.pickup(1.38);
      } catch (e) {}
    }

    document.addEventListener('pointerdown', ev => {
      if (tipEl && tipEl.classList.contains('show') && (!ev.target || !ev.target.closest('.shop-item'))) hideTip();
    }, { passive: true });
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', initSpeedControls);
    else setTimeout(initSpeedControls, 0);

    const api = {
      easeOn, paceOn, shopReadOn,
      get speed() { return speed; },
      shopFirstReroll, nextShopReroll, levelFirstReroll, nextLevelReroll,
      earlyEnemyMult, wave1MatBonus, ensureEarlyShelf,
      waveDuration, effectiveSpeed, setSpeed, toggleSpeed, syncSpeedUI,
      calcWeaponDps, calcTotalDps, attachShopPreviews, hideTip, snapshotSynergies, checkSynergyUp, onCritKill
    };
    window.__m7a = api;
    return api;
  })();
  /* ===== end [EARLY_EASE][PACE][SHOP_READ] ===== */
