/*!
 * [CNY1] 2027 丁未羊年新春程序化音频模块（cny/cny1-audio.js）
 * 授权说明（D41）：全部由本模块通过 WebAudio API 实时合成（原创五声音阶新春旋律 + 锣鼓点 + 兑换烟花/铜钱音效），
 * 零第三方版权风险、零额外音频下载体积；严格遵循 PotatoAudio.settings（静音 / 背景音乐开关 / 音乐音量 / 音效音量），
 * 进入战斗自动停止大厅新春旋律。
 */
(function (global) {
  'use strict';

  // D 调中国五声音阶（D5 E5 F#5 A5 B5 D6 E6）+ 低音伴奏（D3 A3）
  const MELODY = [
    [587.33, 0.25], [659.25, 0.25], [739.99, 0.25], [880.00, 0.25],
    [987.77, 0.50], [880.00, 0.25], [739.99, 0.25],
    [659.25, 0.25], [739.99, 0.25], [880.00, 0.50],
    [587.33, 0.50], [0,      0.25], [880.00, 0.25],
    [1174.66,0.50], [987.77, 0.25], [880.00, 0.25],
    [739.99, 0.50], [659.25, 0.25], [739.99, 0.25],
    [880.00, 0.25], [659.25, 0.25], [587.33, 0.75], [0, 0.25]
  ];
  const BASS = [293.66, 220.00, 293.66, 329.63];

  let timer = 0, step = 0, playing = false;

  function getCtx() {
    const PA = global.PotatoAudio;
    if (!PA || !PA.ctx) return null;
    if (PA.ctx.state === 'suspended') { try { PA.ctx.resume(); } catch (e) {} }
    return PA.ctx.state === 'running' ? PA.ctx : null;
  }

  function settings() {
    const PA = global.PotatoAudio;
    return (PA && PA.settings) || { muted: false, musicOn: true, master: 0.8, music: 0.7, sfx: 0.9 };
  }

  function musicGain() {
    const s = settings();
    if (s.muted || !s.musicOn) return 0;
    return Math.max(0, Math.min(1, (s.master || 0.8) * (s.music || 0.7))) * 0.14;
  }

  function sfxGain() {
    const s = settings();
    if (s.muted) return 0;
    return Math.max(0, Math.min(1, (s.master || 0.8) * (s.sfx || 0.9))) * 0.28;
  }

  function pluck(ctx, freq, dur, vol, type, at) {
    if (!freq || vol <= 0.001) return;
    const osc = ctx.createOscillator();
    const g = ctx.createGain();
    osc.type = type || 'triangle';
    osc.frequency.setValueAtTime(freq, at);
    g.gain.setValueAtTime(0.0001, at);
    g.gain.linearRampToValueAtTime(vol, at + 0.015);
    g.gain.exponentialRampToValueAtTime(0.0001, at + dur * 0.95);
    osc.connect(g);
    g.connect(ctx.destination);
    osc.start(at);
    osc.stop(at + dur);
  }

  function woodblock(ctx, vol, at) {
    if (vol <= 0.001) return;
    const osc = ctx.createOscillator();
    const g = ctx.createGain();
    osc.type = 'sine';
    osc.frequency.setValueAtTime(920, at);
    osc.frequency.exponentialRampToValueAtTime(520, at + 0.055);
    g.gain.setValueAtTime(vol * 0.45, at);
    g.gain.exponentialRampToValueAtTime(0.0001, at + 0.06);
    osc.connect(g);
    g.connect(ctx.destination);
    osc.start(at);
    osc.stop(at + 0.065);
  }

  function tickNote() {
    if (!playing) return;
    const ctx = getCtx();
    const mg = musicGain();
    const [freq, beats] = MELODY[step % MELODY.length];
    const sec = beats * 0.46;
    if (ctx && mg > 0.001) {
      const now = ctx.currentTime + 0.01;
      if (freq > 0) {
        pluck(ctx, freq, sec, mg, 'triangle', now);
        pluck(ctx, freq * 2, sec * 0.5, mg * 0.25, 'sine', now);
      }
      if (step % 4 === 0) {
        pluck(ctx, BASS[(step >> 2) % BASS.length], sec * 1.6, mg * 0.55, 'sine', now);
      }
      if (step % 2 === 1) woodblock(ctx, mg, now);
    }
    step = (step + 1) % MELODY.length;
    timer = setTimeout(tickNote, Math.round(sec * 1000));
  }

  function startLobbyBgm() {
    if (playing) return;
    playing = true;
    step = 0;
    tickNote();
  }

  function stopLobbyBgm() {
    playing = false;
    if (timer) { clearTimeout(timer); timer = 0; }
  }

  // 兑换/烟花喜庆音效（烟花爆裂 + 铜钱清脆和弦 + 轻锣）
  function playRedeemFx() {
    const ctx = getCtx();
    const vg = sfxGain();
    if (!ctx || vg <= 0.001) return;
    const now = ctx.currentTime + 0.01;
    // 上升呼啸 + 五声和弦
    [587.33, 739.99, 880.00, 1174.66].forEach((f, idx) => {
      pluck(ctx, f, 0.36, vg * 0.72, 'triangle', now + idx * 0.055);
    });
    // 烟花礼花脆响（短滤波白噪）
    try {
      const len = Math.floor(ctx.sampleRate * 0.22);
      const buf = ctx.createBuffer(1, len, ctx.sampleRate);
      const data = buf.getChannelData(0);
      for (let i = 0; i < len; i++) data[i] = (Math.random() * 2 - 1) * Math.exp(-i / (len * 0.28));
      const src = ctx.createBufferSource();
      src.buffer = buf;
      const filt = ctx.createBiquadFilter();
      filt.type = 'bandpass'; filt.frequency.value = 1800; filt.Q.value = 1.2;
      const g = ctx.createGain();
      g.gain.setValueAtTime(vg * 0.55, now + 0.14);
      g.gain.exponentialRampToValueAtTime(0.0001, now + 0.36);
      src.connect(filt); filt.connect(g); g.connect(ctx.destination);
      src.start(now + 0.14);
    } catch (e) {}
  }

  function playCoinChime() {
    const ctx = getCtx();
    const vg = sfxGain();
    if (!ctx || vg <= 0.001) return;
    const now = ctx.currentTime + 0.01;
    pluck(ctx, 987.77, 0.16, vg * 0.65, 'sine', now);
    pluck(ctx, 1318.5, 0.24, vg * 0.55, 'triangle', now + 0.06);
  }

  global.CNY1Audio = {
    VER: 'cny1-audio-20261204',
    LICENSE: 'Original procedural WebAudio synthesis (CC0 / project-owned)',
    get playing() { return playing; },
    startLobbyBgm,
    stopLobbyBgm,
    playRedeemFx,
    playCoinChime
  };
})(typeof window !== 'undefined' ? window : globalThis);
