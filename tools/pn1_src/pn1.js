  /* ===== [PN1] 不停机更新公告弹窗模块（?pn1=0 一键关） ===== */
  const PN1 = (function () {
    const qs = location.search || '';
    const on = !/(?:^|[?&])pn1=0(?:&|$)/.test(qs);
    const SEEN_KEY = 'tudou_pn_seen';
    const SNOOZE_KEY = 'tudou_pn_snooze_until';
    const DATA = __PN1_DATA_JSON__;
    const CUR = (DATA.versions && DATA.versions[0]) || { ver: '2.0.0', date: '2026-12-04', headline: '', new: [], fix: [], opt: [] };
    const SVG_ICONS = {
      new: '<svg width="16" height="16" viewBox="0 0 20 20" aria-hidden="true"><path d="M10 1.5l2.5 5.2 5.7.8-4.1 4 1 5.7L10 14.5 4.9 17.2l1-5.7-4.1-4 5.7-.8z" fill="#4ade80" stroke="#0e0b0a" stroke-width="1.6" stroke-linejoin="round"/></svg>',
      fix: '<svg width="16" height="16" viewBox="0 0 20 20" aria-hidden="true"><path d="M14.5 3a4.2 4.2 0 00-4.9 5.5L3.3 14.8a1.6 1.6 0 002.3 2.3l6.3-6.3a4.2 4.2 0 005.5-4.9l-2.3 2.3-2.2-.7-.7-2.2 2.3-2.3z" fill="#fbbf24" stroke="#0e0b0a" stroke-width="1.5" stroke-linejoin="round"/></svg>',
      opt: '<svg width="16" height="16" viewBox="0 0 20 20" aria-hidden="true"><path d="M11.5 1.5L4 11h5l-1 7.5L16 9h-5l.5-7.5z" fill="#60a5fa" stroke="#0e0b0a" stroke-width="1.5" stroke-linejoin="round"/></svg>',
      bal: '<svg width="16" height="16" viewBox="0 0 20 20" aria-hidden="true"><path d="M6 16V4M6 4L3 7M6 4l3 3M14 4v12M14 16l-3-3M14 16l3-3" fill="none" stroke="#fb923c" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    };
    const SECS = [['new', '新增'], ['fix', '修复'], ['opt', '优化'], ['bal', '平衡调整']];

    let remoteInfo = null;
    let bannerShownFor = '';
    let autoChecked = false;
    let pollTimer = null;

    function verCmp(a, b) {
      const pa = String(a || '0').split('.').map(n => parseInt(n, 10) || 0);
      const pb = String(b || '0').split('.').map(n => parseInt(n, 10) || 0);
      for (let i = 0; i < 3; i++) { if ((pa[i] || 0) !== (pb[i] || 0)) return (pa[i] || 0) - (pb[i] || 0); }
      return 0;
    }
    function fmtDate(d) {
      const m = String(d || '').match(/(\d{4})-(\d{2})-(\d{2})/);
      return m ? `${parseInt(m[2], 10)}月${parseInt(m[3], 10)}日` : String(d || '');
    }
    function hasAnySave() {
      try {
        return ['tudou_agent_best_v1', 'tudou_agent_clears_v1', 'tudou_codex_v1', 'tudou_ach_v1', 'tudou_daily_v1', 'tudou_agent_guide_seen_v1']
          .some(k => localStorage.getItem(k) != null);
      } catch (e) { return false; }
    }
    function getSeen() { try { return localStorage.getItem(SEEN_KEY) || ''; } catch (e) { return ''; } }
    function markSeen(ver) { try { localStorage.setItem(SEEN_KEY, ver || CUR.ver); } catch (e) {} updateSettingsDot(); }
    function isSnoozed() { try { return Date.now() < Number(localStorage.getItem(SNOOZE_KEY) || 0); } catch (e) { return false; } }
    function snooze30m() { try { localStorage.setItem(SNOOZE_KEY, String(Date.now() + 30 * 60 * 1000)); } catch (e) {} updateSettingsDot(); }

    function hasUnread() {
      if (!on) return false;
      const seen = getSeen();
      if (verCmp(seen, CUR.ver) < 0) return true;
      if (remoteInfo && verCmp(remoteInfo.ver, CUR.ver) > 0) return true;
      return false;
    }
    function updateSettingsDot() {
      const btn = document.getElementById('paPnBtn');
      if (!btn) return;
      let dot = btn.querySelector('.pn-reddot');
      const show = hasUnread();
      if (show && !dot) { dot = document.createElement('span'); dot.className = 'pn-reddot'; btn.appendChild(dot); }
      else if (!show && dot) dot.remove();
    }

    function isLobbyIdle() {
      if (typeof state !== 'undefined' && state !== 'title') return false;
      const to = document.getElementById('titleOverlay');
      if (!to || !to.classList.contains('active')) return false;
      if (to.getAttribute('data-view') === 'select') return false;
      if (document.querySelector('.lf-sheet.on, .lf-sheet.active')) return false;
      const blocking = ['guideOverlay', 'lobbyOverlay', 'paSettingsOverlay', 'lbOverlay', 'm6DailyOverlay', 'm6CodexOverlay', 'cb1TasksOverlay'];
      for (const id of blocking) {
        const el = document.getElementById(id);
        if (!el) continue;
        if (el.classList.contains('active') || el.classList.contains('on') || el.style.display === 'flex') return false;
      }
      const tut = document.getElementById('tutLayer');
      if (tut && !tut.hidden && typeof T !== 'undefined' && T.on) return false;
      return true;
    }

    function renderVersionBody(v, expanded) {
      let html = '';
      for (const [key, label] of SECS) {
        const arr = v[key] || [];
        if (!arr.length) continue;
        const limit = expanded[key] ? arr.length : 3;
        const shown = arr.slice(0, limit);
        html += `<div class="pn-sec s-${key}">
          <div class="pn-sec-hd">${SVG_ICONS[key]}<span>${label}</span><span class="pn-cnt">${arr.length} 项</span></div>
          ${shown.map(([t, d]) => `<div class="pn-item"><span class="pn-dot"></span><div><div class="pn-it-t">${t}</div><div class="pn-it-d">${d}</div></div></div>`).join('')}
          ${arr.length > limit ? `<button type="button" class="pn-more" data-pn-exp="${key}">还有 ${arr.length - limit} 条 ▾</button>` : ''}
        </div>`;
      }
      return html;
    }

    function openModal(verIdx) {
      if (!on) return;
      closeModal();
      let idx = typeof verIdx === 'number' ? verIdx : 0;
      const expanded = {};
      const ov = document.createElement('div');
      ov.id = 'pnOverlay';
      ov.setAttribute('role', 'dialog');
      ov.setAttribute('aria-modal', 'true');
      ov.setAttribute('aria-label', '更新简报');

      const paint = () => {
        const v = DATA.versions[idx] || CUR;
        const bellSrc = (typeof HAND_DRAWN_URLS !== 'undefined' && HAND_DRAWN_URLS.ui_bell) ? HAND_DRAWN_URLS.ui_bell : '';
        const hasPast = DATA.versions.length > 1;
        ov.innerHTML = `<div class="pn-card">
          <div class="pn-head">
            ${bellSrc ? `<img class="pn-badge" src="${bellSrc}" alt="">` : ''}
            <button type="button" class="pn-close" id="pnCloseBtn" aria-label="关闭">✕</button>
            <div class="pn-plaque">特工总部 · 更新简报</div>
            <div class="pn-sub"><b>v${v.ver}</b> · ${fmtDate(v.date)} · 已自动生效，无需重装</div>
          </div>
          <div class="pn-hl">${v.headline}</div>
          <div class="pn-body">${renderVersionBody(v, expanded)}</div>
          <div class="pn-foot">
            <button type="button" class="pn-cta" id="pnOkBtn">知道了，出发！</button>
            ${hasPast ? `<button type="button" class="pn-hist-btn" id="pnHistBtn">${idx === 0 ? '查看往期公告 ›' : '‹ 返回最新公告'}</button>` : ''}
          </div>
        </div>`;
        const done = () => { markSeen(CUR.ver); closeModal(); };
        ov.querySelector('#pnCloseBtn').onclick = done;
        ov.querySelector('#pnOkBtn').onclick = done;
        const hb = ov.querySelector('#pnHistBtn');
        if (hb) hb.onclick = () => { idx = idx === 0 ? Math.min(1, DATA.versions.length - 1) : 0; paint(); };
        ov.querySelectorAll('[data-pn-exp]').forEach(b => {
          b.onclick = () => { expanded[b.dataset.pnExp] = true; paint(); };
        });
        const okb = ov.querySelector('#pnOkBtn');
        if (okb) okb.focus({ preventScroll: true });
      };
      ov.addEventListener('click', ev => { if (ev.target === ov) { markSeen(CUR.ver); closeModal(); } });
      document.body.appendChild(ov);
      paint();
    }

    function closeModal() {
      const el = document.getElementById('pnOverlay');
      if (el) el.remove();
    }

    // 形态二：波次间隙横幅（4 秒，不暂停、不刷新）
    function showWaveBanner() {
      if (!on || !remoteInfo || verCmp(remoteInfo.ver, CUR.ver) <= 0) return;
      if (bannerShownFor === remoteInfo.ver) return;
      bannerShownFor = remoteInfo.ver;
      const old = document.getElementById('pnBanner'); if (old) old.remove();
      const b = document.createElement('div');
      b.id = 'pnBanner';
      b.setAttribute('role', 'status');
      const bell = (typeof UI_ICONS !== 'undefined' && UI_ICONS.bell) ? UI_ICONS.bell(16) : '';
      b.innerHTML = `${bell}<span>新版本 <b>v${remoteInfo.ver}</b> 已就绪，打完本局返回大厅即可更新</span>`;
      document.body.appendChild(b);
      setTimeout(() => { if (b.parentNode) b.remove(); }, 4000);
    }

    // 形态三：大厅 / 结算页小卡
    function showMiniCard() {
      if (!on || !remoteInfo || verCmp(remoteInfo.ver, CUR.ver) <= 0) return;
      if (document.getElementById('pnMini')) return;
      const must = !!(remoteInfo.minVer && verCmp(CUR.ver, remoteInfo.minVer) < 0);
      if (!must && isSnoozed()) return;
      if (typeof state !== 'undefined' && state === 'playing') return;
      const card = document.createElement('div');
      card.id = 'pnMini';
      card.setAttribute('role', 'dialog');
      card.setAttribute('aria-label', '发现新版本');
      const bell = (typeof UI_ICONS !== 'undefined' && UI_ICONS.bell) ? UI_ICONS.bell(16) : '';
      const inRoom = (typeof net !== 'undefined' && net.mode !== 'solo');
      card.innerHTML = `
        <div class="pn-mini-top">${bell}<span>发现新版本 v${remoteInfo.ver}</span></div>
        <div class="pn-mini-msg">${remoteInfo.headline || '体验全面升级，刷新即刻生效'}${inRoom ? '（立即更新将离开当前联机房间）' : ''}</div>
        <div class="pn-mini-btns">
          <button type="button" class="pn-mini-go" id="pnMiniGo">立即更新</button>
          ${must ? '' : '<button type="button" class="pn-mini-later" id="pnMiniLater">稍后</button>'}
        </div>`;
      card.querySelector('#pnMiniGo').onclick = () => {
        if (typeof net !== 'undefined' && net.mode !== 'solo') {
          if (!card.dataset.warned) {
            card.dataset.warned = '1';
            card.querySelector('.pn-mini-msg').textContent = '确认离开当前联机房间并立即更新？再次点击确认。';
            return;
          }
        }
        location.reload();
      };
      const later = card.querySelector('#pnMiniLater');
      if (later) later.onclick = () => { snooze30m(); card.remove(); };
      document.body.appendChild(card);
    }

    async function checkRemote() {
      if (!on) return null;
      try {
        const r = await fetch('version.json?t=' + Date.now(), { cache: 'no-store' });
        if (!r.ok) return null;
        const vj = await r.json();
        if (!vj || !vj.ver) return null;
        remoteInfo = vj;
        try { if (window.__theme1 && window.__theme1.applyRemote) window.__theme1.applyRemote(vj.theme); } catch (e) {}
        updateSettingsDot();
        if (verCmp(vj.ver, CUR.ver) > 0) {
          if (typeof state === 'undefined' || state === 'title' || state === 'gameover') showMiniCard();
        }
        return vj;
      } catch (e) { return null; }
    }

    function maybeAutoOpen() {
      if (!on || autoChecked) return;
      const seen = getSeen();
      // 新玩家（无存档）静默记已读，不弹修复记录
      if (!seen && !hasAnySave()) {
        markSeen(CUR.ver);
        autoChecked = true;
        return;
      }
      if (verCmp(seen, CUR.ver) >= 0) {
        autoChecked = true;
        return;
      }
      if (isLobbyIdle()) {
        autoChecked = true;
        openModal(0);
      }
    }

    function onWaveGap() {
      if (!on) return;
      if (remoteInfo && verCmp(remoteInfo.ver, CUR.ver) > 0) showWaveBanner();
    }
    function onLobbyOrEnd() {
      if (!on) return;
      if (remoteInfo && verCmp(remoteInfo.ver, CUR.ver) > 0) showMiniCard();
      maybeAutoOpen();
    }

    function init() {
      if (!on) return;
      const btn = document.getElementById('paPnBtn');
      if (btn) {
        if (typeof UI_ICONS !== 'undefined' && UI_ICONS.bell) btn.innerHTML = UI_ICONS.bell(16) + ' 更新公告';
        btn.addEventListener('click', () => {
          const ps = document.getElementById('paSettingsOverlay');
          if (ps) ps.classList.remove('active');
          openModal(0);
        });
      }
      updateSettingsDot();
      document.addEventListener('keydown', ev => {
        if (ev.key === 'Escape' && document.getElementById('pnOverlay')) {
          markSeen(CUR.ver); closeModal();
        }
      });
      // 等待大厅开场与教学结束后自动检查
      const waitIt = setInterval(() => {
        if (autoChecked) { clearInterval(waitIt); return; }
        maybeAutoOpen();
      }, 600);
      setTimeout(() => clearInterval(waitIt), 30000);
      // 30 秒后首次检查 version.json，之后每 10 分钟 + 切回前台检查
      setTimeout(() => checkRemote(), 30000);
      pollTimer = setInterval(() => checkRemote(), 10 * 60 * 1000);
      document.addEventListener('visibilitychange', () => { if (!document.hidden) checkRemote(); });
    }

    window.addEventListener('DOMContentLoaded', () => setTimeout(init, 200));
    const api = {
      on, version: CUR.ver, open: openModal, close: closeModal, checkNow: checkRemote,
      onWaveGap, onLobbyOrEnd, hasUnread,
      get remote() { return remoteInfo; }
    };
    window.__pn1 = api;
    return api;
  })();
  /* ===== end [PN1] ===== */
