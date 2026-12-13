/* PotatoSfxExtra —— 复活 / 吸血音效第二、三张精灵（音效师 sfx_upgrade：revive_manifest_v2.1 + vamp_manifest）。
 * 复用 PotatoAudio 的 AudioContext、音效总线和设置（静音/音量），不另开上下文。
 * 一次性：PotatoSfxExtra.play(id, {variant, gain})；循环：loop(key, id, {variant, gain, maxSec}) / stop(key, fadeMs)。
 * 精灵在 PotatoAudio 解锁后懒加载（OGG 优先，MP3 兜底）。没有 WebAudio 时静默跳过。 */
(function (G) {
  'use strict';
  var BANKS = {"revive": {"sprite": {"ogg": "revive_v2/revive_sprite.ogg", "mp3": "revive_v2/revive_sprite.mp3", "duration": 17.08278}, "events": {"revive_chip_drop": {"maxVoices": 2, "minIntervalMs": 120, "loop": false, "variants": [{"name": "revive_chip_drop_1", "sprite": [0.06, 0.310406]}, {"name": "revive_chip_drop_2", "sprite": [0.400406, 0.308781]}]}, "revive_chip_pickup": {"maxVoices": 1, "minIntervalMs": 150, "loop": false, "variants": [{"name": "revive_chip_pickup_1", "sprite": [0.739187, 0.439969]}, {"name": "revive_chip_pickup_2", "sprite": [1.209156, 0.439969]}]}, "revive_chant": {"maxVoices": 1, "minIntervalMs": 0, "loop": true, "variants": [{"name": "revive_chant_1", "sprite": [1.729125, 1.504], "loopStart": 1.729125, "loopEnd": 3.233125}, {"name": "revive_chant_2", "sprite": [3.363125, 1.664], "loopStart": 3.363125, "loopEnd": 5.027125}, {"name": "revive_chant_3", "sprite": [5.157125, 1.856], "loopStart": 5.157125, "loopEnd": 7.013125}], "primary": "revive_chant_1"}, "revive_interrupt": {"maxVoices": 1, "minIntervalMs": 300, "loop": false, "variants": [{"name": "revive_interrupt_1", "sprite": [7.093125, 0.785375]}, {"name": "revive_interrupt_2", "sprite": [7.9085, 0.858313]}]}, "revive_pillar": {"maxVoices": 1, "minIntervalMs": 500, "loop": false, "variants": [{"name": "revive_pillar_1", "sprite": [8.796812, 1.3705]}]}, "revive_pillar_loop": {"maxVoices": 1, "minIntervalMs": 0, "loop": true, "variants": [{"name": "revive_pillar_loop_1", "sprite": [10.247312, 1.024], "loopStart": 10.2473125, "loopEnd": 11.2713125}]}, "revive_land_plop": {"maxVoices": 1, "minIntervalMs": 200, "loop": false, "variants": [{"name": "revive_land_plop_1", "sprite": [11.351313, 0.3]}, {"name": "revive_land_plop_2", "sprite": [11.681313, 0.32]}]}, "revive_bounce": {"maxVoices": 1, "minIntervalMs": 200, "loop": false, "variants": [{"name": "revive_bounce_1", "sprite": [12.031313, 0.515312]}]}, "revive_gold_on": {"maxVoices": 1, "minIntervalMs": 500, "loop": false, "variants": [{"name": "revive_gold_on_1", "sprite": [12.576625, 1.13125]}]}, "revive_gold_loop": {"maxVoices": 1, "minIntervalMs": 0, "loop": true, "variants": [{"name": "revive_gold_loop_1", "sprite": [13.787875, 0.512], "loopStart": 13.787875, "loopEnd": 14.299875}]}, "revive_gold_peel": {"maxVoices": 1, "minIntervalMs": 500, "loop": false, "variants": [{"name": "revive_gold_peel_1", "sprite": [14.379875, 1.111312]}]}, "revive_priest_transform": {"maxVoices": 1, "minIntervalMs": 500, "loop": false, "variants": [{"name": "revive_priest_transform_1", "sprite": [15.521187, 0.926438]}]}, "revive_kowtow": {"maxVoices": 2, "minIntervalMs": 150, "loop": false, "variants": [{"name": "revive_kowtow_1", "sprite": [16.477625, 0.171594]}, {"name": "revive_kowtow_2", "sprite": [16.679219, 0.161875]}, {"name": "revive_kowtow_3", "sprite": [16.871094, 0.181688]}]}}}, "vamp": {"sprite": {"ogg": "vamp/vamp_sprite.ogg", "mp3": "vamp/vamp_sprite.mp3", "duration": 5.24269}, "events": {"vamp_drain_start": {"maxVoices": 1, "minIntervalMs": 200, "loop": false, "variants": [{"name": "vamp_drain_start_1", "sprite": [0.06, 0.325969]}, {"name": "vamp_drain_start_2", "sprite": [0.415969, 0.276]}]}, "vamp_slurp_loop": {"maxVoices": 1, "minIntervalMs": 0, "loop": true, "variants": [{"name": "vamp_slurp_loop_1", "sprite": [0.771969, 1.984], "loopStart": 0.77196875, "loopEnd": 2.75596875}]}, "vamp_drain_end": {"maxVoices": 1, "minIntervalMs": 300, "loop": false, "variants": [{"name": "vamp_drain_end_1", "sprite": [2.835969, 0.810562]}, {"name": "vamp_drain_end_2", "sprite": [3.676531, 0.62]}]}, "vamp_drain_cut": {"maxVoices": 1, "minIntervalMs": 300, "loop": false, "variants": [{"name": "vamp_drain_cut_1", "sprite": [4.326531, 0.406156]}]}, "vamp_refuse": {"maxVoices": 1, "minIntervalMs": 250, "loop": false, "variants": [{"name": "vamp_refuse_1", "sprite": [4.762688, 0.21]}, {"name": "vamp_refuse_2", "sprite": [5.002688, 0.21]}]}}}};
  var EV = {};
  Object.keys(BANKS).forEach(function (b) { var ev = BANKS[b].events; Object.keys(ev).forEach(function (k) { ev[k].bank = b; EV[k] = ev[k]; }); });
  var bufs = {}, loading = {}, fails = {}, failed = {}, last = {}, voices = {}, loops = {}, lastVar = {}; // [AUDITFIX]
  function PA() { return G.PotatoAudio; }
  function ready() { var a = PA(); return a && a.mode === 'webaudio' && a.ctx && a.ctx.state === 'running' && a.sfxGain; }
  function muted() { var a = PA(); var s = a && a.settings; return !s || s.muted || s.sfx <= 0 || s.master <= 0; }
  var _cleanupPreload = null;
  function allSettled() {
    var ks = Object.keys(BANKS);
    for (var i = 0; i < ks.length; i++) if (!bufs[ks[i]] && !failed[ks[i]]) return false;
    return true;
  }
  function load(b) {
    if (bufs[b] || loading[b] || failed[b] || !ready()) return;
    var a = PA(), sp = BANKS[b].sprite;
    var order = (a.format === 'mp3') ? ['mp3', 'ogg'] : ['ogg', 'mp3'], i = 0;
    loading[b] = true;
    (function next() {
      var f = order[i++];
      if (!f) {
        loading[b] = false;
        fails[b] = (fails[b] || 0) + 1;
        if (fails[b] >= 3) failed[b] = true; // [AUDITFIX] PERF-06 最多重试 3 次
        if (allSettled() && _cleanupPreload) _cleanupPreload();
        return;
      }
      fetch((a.base || 'audio/') + sp[f]).then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.arrayBuffer(); })
        .then(function (ab) { return new Promise(function (res, rej) { var p = a.ctx.decodeAudioData(ab, res, rej); if (p && p.then) p.then(res, rej); }); })
        .then(function (buf) {
          var extra = buf.duration - sp.duration;
          bufs[b] = { buf: buf, fix: extra > 0.005 ? Math.min(extra, 0.04) : 0 };
          loading[b] = false;
          if (allSettled() && _cleanupPreload) _cleanupPreload();
        }, function () { next(); });
    })();
  }
  function preload() { Object.keys(BANKS).forEach(load); }
  function pick(id, ev, v) {
    var n = ev.variants.length;
    if (v) return ev.variants[Math.max(1, Math.min(n, v)) - 1];
    if (ev.primary) return ev.variants.filter(function (x) { return x.name === ev.primary; })[0] || ev.variants[0];
    if (n === 1) return ev.variants[0];
    var k; do { k = Math.floor(Math.random() * n); } while (k === lastVar[id] && n > 1);
    lastVar[id] = k; return ev.variants[k];
  }
  function node(id, o, isLoop) {
    var ev = EV[id]; if (!ev) return null;
    if (!ready()) { return null; }
    load(ev.bank);
    var B = bufs[ev.bank]; if (!B || muted()) return null;
    var a = PA(), c = a.ctx, ct = c.currentTime, v = pick(id, ev, o.variant);
    var s = c.createBufferSource(), g = c.createGain();
    s.buffer = B.buf; g.gain.value = (o.gain == null ? 1 : o.gain);
    s.connect(g); g.connect(a.sfxGain);
    if (isLoop) {
      s.loop = true; s.loopStart = v.loopStart + B.fix; s.loopEnd = v.loopEnd + B.fix;
      s.start(ct, s.loopStart);
      if (o.maxSec) { try { g.gain.setValueAtTime(g.gain.value, ct + o.maxSec); g.gain.linearRampToValueAtTime(0, ct + o.maxSec + 0.06); s.stop(ct + o.maxSec + 0.1); } catch (e) {} }
    } else {
      s.start(ct, v.sprite[0] + B.fix, v.sprite[1] + 0.03);
    }
    return { s: s, g: g, end: ct + v.sprite[1] + 0.03 };
  }
  var X = {
    stats: { played: {}, skipped: {} },
    has: function (id) { return !!EV[id]; },
    preload: preload,
    play: function (id, o) {
      o = o || {}; var ev = EV[id]; if (!ev) return false;
      var t = performance.now();
      if (!o.force && last[id] && t - last[id] < (ev.minIntervalMs || 0)) { X.stats.skipped[id] = (X.stats.skipped[id] || 0) + 1; return false; }
      var list = voices[id] || (voices[id] = []);
      var ct = ready() ? PA().ctx.currentTime : 0;
      for (var i = list.length - 1; i >= 0; i--) if (list[i].end <= ct) list.splice(i, 1);
      if (list.length >= (ev.maxVoices || 1)) { var old = list.shift(); try { old.g.gain.setTargetAtTime(0, ct, 0.008); old.s.stop(ct + 0.04); } catch (e) {} }
      var n = node(id, o, false); if (!n) return false;
      list.push(n); last[id] = t; X.stats.played[id] = (X.stats.played[id] || 0) + 1;
      return true;
    },
    loop: function (key, id, o) {
      o = o || {};
      if (loops[key]) return true;
      var n = node(id, o, true); if (!n) return false;
      loops[key] = n; X.stats.played[id] = (X.stats.played[id] || 0) + 1;
      n.s.onended = function () { if (loops[key] === n) delete loops[key]; };
      return true;
    },
    looping: function (key) { return !!loops[key]; },
    stop: function (key, fadeMs) {
      var n = loops[key]; if (!n) return; delete loops[key];
      try {
        var c = PA().ctx;
        if (!c || c.state !== 'running' || fadeMs === 0 || (typeof document !== 'undefined' && document.hidden)) { // [AUDITFIX] FLOW-12b 挂起/后台/0ms 立即硬停断连防残音
          try { n.g.gain.cancelScheduledValues(0); n.g.gain.value = 0; } catch (e1) {}
          try { n.s.stop(0); } catch (e2) {}
          try { n.s.disconnect(); n.g.disconnect(); } catch (e3) {}
          return;
        }
        var ct = c.currentTime, f = (fadeMs == null ? 60 : fadeMs) / 1000;
        n.g.gain.cancelScheduledValues(ct); n.g.gain.setValueAtTime(n.g.gain.value, ct); n.g.gain.linearRampToValueAtTime(0, ct + f); n.s.stop(ct + f + 0.02);
      } catch (e) {}
    },
    stopAll: function (fadeMs) { var ms = (fadeMs == null ? 60 : fadeMs); Object.keys(loops).forEach(function (k) { X.stop(k, ms); }); }
  };
  if (typeof document !== 'undefined') {
    var _gestEvs = ['pointerdown', 'touchend', 'keydown'];
    var _onGest = function () { if (allSettled()) { if (_cleanupPreload) _cleanupPreload(); return; } setTimeout(preload, 50); };
    _gestEvs.forEach(function (e) { document.addEventListener(e, _onGest, { passive: true, capture: true }); });
    document.addEventListener('visibilitychange', function () { if (document.hidden) X.stopAll(0); });
    var pv = setInterval(function () { if (allSettled()) { if (_cleanupPreload) _cleanupPreload(); return; } preload(); }, 1000);
    _cleanupPreload = function () { // [AUDITFIX] PERF-06 完成后自动解绑
      if (pv) { clearInterval(pv); pv = 0; }
      _gestEvs.forEach(function (e) { document.removeEventListener(e, _onGest, { capture: true }); });
    };
  }
  G.PotatoSfxExtra = X;
})(typeof window !== 'undefined' ? window : this);
