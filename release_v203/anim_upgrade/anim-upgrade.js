/* AnimUpgrade v2 — 土豆特工动画升级（阶段 1+2：六特效、掉落/升级开箱、弹窗、轻度震屏；怪物死亡与前摇、Boss 登场、受击走路、结算亮相）
 * 由 apply_patch.py 挂进游戏。?anim=0 关闭全部增强（用于前后对比）。
 * 震屏开关存在 localStorage.tudou_agent_shake_off_v1（'1' = 关闭）。
 * 不改玩法数值；联机只从已有快照/死亡特效推导，不增加必填字段。
 */
(function (G) {
  'use strict';

  var SHAKE_LS = 'tudou_agent_shake_off_v1';
  var MARK = 'anim_upgrade_v1';

  function qParam(k) {
    try { return new URLSearchParams(location.search).get(k); } catch (e) { return null; }
  }

  function clamp(v, a, b) { return v < a ? a : v > b ? b : v; }
  var TELFIX_ON = qParam('telfix') !== '0'; // [TELFIX]
  function gamePlayer(api) {
    var g = api && api.game ? api.game() : null;
    return g && g.player ? g.player : null;
  }
  function nearestHeroDist(api, en) { // [TELFIX] 单人/联机均取最近存活角色距离
    var g = api && api.game ? api.game() : null;
    if (!g || !en) return Infinity;
    var best = Infinity;
    if (g.player && !(g.player.hp <= 0)) {
      best = Math.hypot(g.player.x - en.x, g.player.y - en.y);
    }
    var als = g.allies || [];
    for (var i = 0; i < als.length; i++) {
      var a = als[i];
      if (!a || a.dead) continue;
      var d = Math.hypot(a.x - en.x, a.y - en.y);
      if (d < best) best = d;
    }
    return best;
  }

  var api = {
    version: 2,
    enabled: qParam('anim') !== '0',
    shakeEnabled: true,
    ctx: null,
    _shakeMag: 0,
    _shakeTime: 0,
    _shakeDur: 0,
    _shakeAng: 0,
    _slSeen: 0,
    _clientSlSeen: 0,
    _prevBulletSig: '',
    _levelBurstT: 0,
    _crateBurstT: 0,
    _demoLabel: '',
    _demoT: 0,
    _demoRunning: false,
    _fadeTimers: {},

    reset: function () { // [AUDITFIX] FLOW-10 跨局/开波彻底复位
      this._shakeMag = 0; this._shakeTime = 0; this._shakeDur = 0; this._shakeAng = 0;
      this._slSeen = 0; this._clientSlSeen = 0; this._prevBulletSig = '';
      this._levelBurstT = 0; this._crateBurstT = 0;
    },
    bind: function (ctx) {
      this.ctx = ctx || {};
      this.syncShakeSetting();
      this.bindShakeButtons();
      var self = this;
      if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', function () { self.bindShakeButtons(); });
      } else {
        setTimeout(function () { self.bindShakeButtons(); }, 0);
      }
      return this;
    },

    game: function () {
      return this.ctx && this.ctx.getGame ? this.ctx.getGame() : (G.__dbg && G.__dbg.game) || G.game;
    },

    syncShakeSetting: function () {
      try { this.shakeEnabled = localStorage.getItem(SHAKE_LS) !== '1'; }
      catch (e) { this.shakeEnabled = true; }
      this.refreshShakeButtons();
    },

    setShakeEnabled: function (on) {
      this.shakeEnabled = !!on;
      try { localStorage.setItem(SHAKE_LS, on ? '0' : '1'); } catch (e) {}
      if (!on) { this._shakeTime = 0; this._shakeMag = 0; }
      this.refreshShakeButtons();
    },

    refreshShakeButtons: function () {
      var label = this.shakeEnabled ? '震屏：已开启' : '震屏：已关闭';
      ['pauseShakeBtn', 'paTShakeBtn'].forEach(function (id) {
        var el = document.getElementById(id);
        if (el) el.textContent = label;
      });
    },

    bindShakeButtons: function () {
      var self = this;
      function hook(id) {
        var el = document.getElementById(id);
        if (!el || el.getAttribute('data-au-bound') === '1') return;
        el.setAttribute('data-au-bound', '1');
        el.addEventListener('click', function () { self.setShakeEnabled(!self.shakeEnabled); });
      }
      hook('pauseShakeBtn');
      hook('paTShakeBtn');
      this.refreshShakeButtons();
    },

    /* ---- 轻度震屏：仅精英/Boss 死亡、Boss 登场；1–2px，≤150ms ---- */
    punch: function (kind) {
      if (!this.enabled || !this.shakeEnabled) return;
      // [FEEL1] 普通命中 / 暴击轻抖：0.7px·50ms / 1.2px·75ms；冷却 0.1s（每秒最多 10 次）；更强的震屏进行中时不覆盖；不叠加
      if (kind === 'hit' || kind === 'crit') {
        var crit = kind === 'crit';
        var m = crit ? 1.2 : 0.7, du = crit ? 0.075 : 0.05;
        if ((this._hitCd || 0) > 0) return;
        if (this._shakeTime > 0) {
          var cur = this._shakeMag * Math.pow(this._shakeTime / Math.max(0.001, this._shakeDur), 2);
          if (cur >= m) return;
        }
        this._hitCd = 0.1;
        this._hitAngSeq = ((this._hitAngSeq || 0) + 2.39996323) % (Math.PI * 2); // 黄金角轮换方向，不用 Math.random
        this._shakeAng = this._hitAngSeq;
        this._shakeMag = m; this._shakeDur = du; this._shakeTime = du;
        this._hitShakes = (this._hitShakes || 0) + 1;
        return;
      }
      var isBoss = kind === 'boss_death' || kind === 'boss_intro';
      var isElite = kind === 'elite_death';
      if (!isBoss && !isElite) return;
      this._shakeAng = Math.random() * Math.PI * 2;
      this._shakeMag = isBoss ? 2 : 1.5;
      this._shakeDur = isBoss ? 0.14 : 0.11;
      this._shakeTime = this._shakeDur;
    },

    shakeOffset: function () {
      if (!this.enabled || !this.shakeEnabled || this._shakeTime <= 0) return { x: 0, y: 0 };
      var k = this._shakeTime / Math.max(0.001, this._shakeDur);
      // 衰减正弦，比每帧随机抖更轻、更稳
      var mag = this._shakeMag * k * k;
      var w = 70;
      var a = this._shakeAng + (this._shakeDur - this._shakeTime) * w;
      return { x: Math.cos(a) * mag, y: Math.sin(a) * mag };
    },



    onBossIntro: function () { this.punch('boss_intro'); },

    isBossWave: function (waveNum) {
      var n = waveNum | 0;
      return n === 10 || n === 15 || n === 20 || (n > 20 && n % 5 === 0);
    },

    /* ---- 掉落磁吸：等时弧线飞向角色 ---- */
    magnetPull: function (d, p, dx, dy, dist, dt) {
      if (!this.enabled) {
        var pullSpeed = 480;
        d.x += (dx / dist) * pullSpeed * dt;
        d.y += (dy / dist) * pullSpeed * dt;
        return;
      }
      if (!d._auFly) {
        var dur = clamp(dist / 480, 0.12, 0.55);
        var nx = -dy / dist, ny = dx / dist;
        var side = (Math.abs(d.x) + Math.abs(d.y)) % 2 === 0 ? 1 : -1;
        var bow = clamp(dist * 0.35, 18, 70) * side;
        d._auFly = {
          sx: d.x, sy: d.y,
          cx: (d.x + p.x) * 0.5 + nx * bow,
          cy: (d.y + p.y) * 0.5 + ny * bow,
          dur: dur, t: 0
        };
      }
      var f = d._auFly;
      f.t = Math.min(1, f.t + dt / f.dur);
      var u = f.t;
      var u1 = 1 - u;
      // 二次贝塞尔
      var nx = u1 * u1 * f.sx + 2 * u1 * u * f.cx + u * u * p.x;
      var ny = u1 * u1 * f.sy + 2 * u1 * u * f.cy + u * u * p.y;
      var ox = d.x, oy = d.y;
      d.x = nx; d.y = ny;
      var vx = d.x - ox, vy = d.y - oy;
      var spd = Math.hypot(vx, vy);
      d._auStretch = clamp(spd * 8, 0, 0.55);
      d._auRot = Math.atan2(vy, vx);
      if (u >= 1) { d._auFly = null; d._auStretch = 0; }
    },

    applyDropTransform: function (ctx, d, t) {
      var hop = Math.abs(Math.sin(t * 4.5 + d.x * 0.08)) * 3.5;
      ctx.translate(d.x, d.y);
      ctx.fillStyle = 'rgba(0,0,0,0.34)';
      ctx.beginPath(); ctx.ellipse(0, 8, 7, 3, 0, 0, Math.PI * 2); ctx.fill();
      if (this.enabled && d._auStretch > 0.02) {
        ctx.rotate(d._auRot || 0);
        ctx.translate(0, -hop * 0.4);
        ctx.scale(1 + d._auStretch, 1 - d._auStretch * 0.45);
      } else {
        ctx.translate(0, -hop);
      }
    },

    /* ---- 弹窗过渡 ---- */
    wrapSetOverlay: function (orig, id) {
      if (!this.enabled) return orig(id);
      var ids = ['titleOverlay', 'guideOverlay', 'lobbyOverlay', 'levelUpOverlay', 'crateOverlay', 'shopOverlay', 'pauseOverlay', 'endOverlay'];
      var self = this;
      ids.forEach(function (oid) {
        var el = document.getElementById(oid);
        if (!el) return;
        var want = oid === id;
        var isOn = el.classList.contains('active');
        if (self._fadeTimers[oid]) {
          clearTimeout(self._fadeTimers[oid]);
          self._fadeTimers[oid] = null;
        }
        if (want && !isOn) {
          el.classList.remove('anim-out');
          el.classList.add('active');
          if (oid === 'levelUpOverlay' || oid === 'crateOverlay') {
            el.classList.remove('au-fx-shine');
            void el.offsetWidth;
            el.classList.add('au-fx-shine');
          }
        } else if (!want && isOn) {
          el.classList.remove('active');
          el.classList.add('anim-out');
          self._fadeTimers[oid] = setTimeout(function () {
            el.classList.remove('anim-out', 'au-fx-shine');
            self._fadeTimers[oid] = null;
          }, 180);
        }
      });
      if (id === 'shopOverlay' || id === 'levelUpOverlay' || id === 'crateOverlay') {
        try { if (typeof hideToast === 'function') hideToast(); } catch (e) {}
        var hide = this.ctx && this.ctx.hideToast;
        if (hide) try { hide(); } catch (e) {}
      }
    },

    onLevelUp: function (game) {
      if (!this.enabled || !game || !game.player) return;
      this._levelBurstT = 0.55;
      this._spawnBurst(game, game.player.x, game.player.y, '#fde047', 'level');
    },

    onCrateOpen: function (game) {
      if (!this.enabled || !game || !game.player) return;
      this._crateBurstT = 0.7;
      this._spawnBurst(game, game.player.x, game.player.y, '#fbbf24', 'crate');
    },

    _spawnBurst: function (game, x, y, color, kind) {
      var pushFx = this.ctx && this.ctx.pushFx;
      var addParticles = this.ctx && this.ctx.addParticles;
      try {
        if (pushFx) {
          pushFx('rings', { x: x, y: y, r: 18, maxR: kind === 'crate' ? 160 : 130, color: color, life: 0.4, maxLife: 0.4 });
          pushFx('rings', { x: x, y: y, r: 8, maxR: kind === 'crate' ? 90 : 70, color: '#fff7c2', life: 0.28, maxLife: 0.28 });
        }
        if (addParticles) addParticles(x, y, color, kind === 'crate' ? 16 : 12, 220);
      } catch (e) {}
      if (G.SkillsGameFX && kind === 'crate') {
        try { G.SkillsGameFX.onShockwave(x, y); } catch (e) {}
      }
    },

    heroPose: function (game) {
      if (!this.enabled || !game) return {};
      var chg = 0, lift = 0;
      if ((game.altarCharge || 0) > 0) {
        chg = clamp(0.35 + 0.65 * (1 - game.altarCharge / 3), 0, 1);
      }
      if ((game.wrathVfxTimer || 0) > 0) {
        lift = clamp(game.wrathVfxTimer / 0.7, 0, 1);
      }
      return { chargeP: chg, ultLift: lift };
    },

    onMuzzle: function (item) {
      if (!this.enabled || !item || !G.SkillsGameFX) return;
      try { G.SkillsGameFX.onShot(item.x, item.y, item.angle || 0); } catch (e) {}
    },

    onSlashItem: function (sl) {
      if (!this.enabled || !sl || !G.SkillsGameFX) return;
      try { G.SkillsGameFX.onSlash(sl.x, sl.y, sl.angle || 0, sl.range || 70, sl.style === 'thrust' ? 1 : 0); } catch (e) {}
    },

    onDash: function (game) {
      if (!this.enabled || !G.SkillsGameFX || !game) return;
      try { G.SkillsGameFX.onDashStart(game); } catch (e) {}
    },

    onUlt: function (game) {
      if (!this.enabled || !game) return;
      if (G.SkillsGameFX) {
        try { G.SkillsGameFX.onUltBurst(game.player.x, game.player.y); } catch (e) {}
      }
      // 大招不算震屏事件（只在精英/Boss 死亡和 Boss 登场时抖）
    },

    clampFeel: function (game) {
      if (!this.enabled || !game) return;
      // 原 shake 一律作废，改走我们自己的轻度系统
      game.shake = 0;
      if (game.hitStop > 0.08) game.hitStop = 0.08;
    },

    preUpdate: function (dt, game) {
      if (this._shakeTime > 0) this._shakeTime = Math.max(0, this._shakeTime - dt);
      if (this._hitCd > 0) this._hitCd = Math.max(0, this._hitCd - dt); // [FEEL1]
      if (this._levelBurstT > 0) this._levelBurstT = Math.max(0, this._levelBurstT - dt);
      if (this._crateBurstT > 0) this._crateBurstT = Math.max(0, this._crateBurstT - dt);
      if (this.deaths && this.deaths.length) {
        for (var di = this.deaths.length - 1; di >= 0; di--) {
          this.deaths[di].t += dt;
          if (this.deaths[di].t >= this.deaths[di].max) this.deaths.splice(di, 1);
        }
      }
      if (this._demoRunning) this._tickDemo(dt, game);
      if (this._p2Running) this._p2tick(dt, game);
    },

    postUpdate: function (dt, game) {
      if (!game) return;
      this.clampFeel(game);
      if (!this.enabled) return;

      if (G.SkillsGameFX && G.SkillsGameFX.update) {
        try { G.SkillsGameFX.update(dt, game); } catch (e) {}
      }

      // 新斩击（含 startWave 重置后的数组）
      var sl = game.slashEffects;
      if (!sl) this._slSeen = 0;
      else {
        if (sl.length < this._slSeen) this._slSeen = 0;
        for (var i = this._slSeen; i < sl.length; i++) this.onSlashItem(sl[i]);
        this._slSeen = sl.length;
      }

      var net = this.ctx && this.ctx.getNet ? this.ctx.getNet() : null;
      if (net && net.clientSlashes) {
        if (net.clientSlashes.length < this._clientSlSeen) this._clientSlSeen = 0;
        for (var j = this._clientSlSeen; j < net.clientSlashes.length; j++) this.onSlashItem(net.clientSlashes[j]);
        this._clientSlSeen = net.clientSlashes.length;
      }

      // 客户端从快照子弹推断枪口火光（不改协议）
      if (net && net.mode === 'client' && net.remoteSnap && net.remoteSnap.b) {
        var sig = net.remoteSnap.b.length + ':' + (net.remoteSnap.b[0] ? net.remoteSnap.b[0][0] : 0) + ',' + (net.remoteSnap.b[0] ? net.remoteSnap.b[0][1] : 0);
        if (sig !== this._prevBulletSig && net.remoteSnap.b.length) {
          var b0 = net.remoteSnap.b[0];
          this.onMuzzle({ x: b0[0], y: b0[1], angle: 0 });
        }
        this._prevBulletSig = sig;
      }

      // 蓄力光点（叶川之怒祭坛）
      if ((game.altarCharge || 0) > 0 && G.SkillsGameFX && Math.random() < dt * 8) {
        var p = game.player;
        var ang = Math.random() * Math.PI * 2;
        try { G.SkillsGameFX.onChargeMote(p.x + Math.cos(ang) * 40, p.y + Math.sin(ang) * 28, ang + Math.PI); } catch (e) {}
      }

      // 飘字轻微重力 + 弹出（[FEEL1] 伤害数字另带横向速度，走斜向上抛物线；客机飘字同样处理）
      var _ftLists = [game.floatTexts];
      if (net && net.mode === 'client' && net.clientFloats) _ftLists.push(net.clientFloats);
      for (var li = 0; li < _ftLists.length; li++) {
        var _ftl = _ftLists[li];
        if (!_ftl) continue;
        for (var k = 0; k < _ftl.length; k++) {
          var ft = _ftl[k];
          if (ft.vx) { ft.x += ft.vx * dt; ft.vx *= Math.max(0, 1 - 1.8 * dt); }
          if (ft._auInit) {
            ft.vy += (ft.g || 120) * dt;
          } else {
            ft._auInit = true;
            if (!ft.g) ft.g = 130;
            ft._auPop = 1;
            if (String(ft.text || '').indexOf('!') !== -1) ft.tilt = (Math.random() * 2 - 1) * 0.25;
          }
        }
      }
    },

    enhanceFloatDraw: function (ctx, ft, origDraw) {
      if (!this.enabled || !ft._auInit) { origDraw(ft); return; }
      var life = ft.life, max = ft.maxLife || 0.65;
      var born = 1 - life / max;
      var pop = born < 0.16 ? (0.7 + born / 0.16 * 0.5) : 1;
      ctx.save();
      ctx.translate(ft.x, ft.y);
      if (ft.tilt) ctx.rotate(ft.tilt * (1 - born * 0.5));
      ctx.scale(pop, pop);
      var x0 = ft.x, y0 = ft.y;
      ft.x = 0; ft.y = 0;
      origDraw(ft);
      ft.x = x0; ft.y = y0;
      ctx.restore();
    },

    drawWorld: function (ctx, game) {
      if (!this.enabled || !ctx) return;
      this.drawDeaths(ctx, 0);
      if (G.SkillsGameFX && G.SkillsGameFX.drawWorld) {
        try { G.SkillsGameFX.drawWorld(ctx, game); } catch (e) {}
      }
      // 升级/开箱额外光柱（短时）
      var burst = Math.max(this._levelBurstT, this._crateBurstT);
      if (burst > 0 && game && game.player) {
        var p = game.player;
        var k = burst / 0.55;
        var crate = this._crateBurstT >= this._levelBurstT;
        ctx.save();
        ctx.translate(p.x, p.y);
        ctx.globalAlpha = 0.55 * k;
        ctx.strokeStyle = crate ? '#fbbf24' : '#fde047';
        ctx.lineWidth = 3;
        ctx.beginPath();
        ctx.moveTo(0, -10);
        ctx.lineTo(0, -80 - (1 - k) * 40);
        ctx.stroke();
        ctx.fillStyle = crate ? 'rgba(251,191,36,0.18)' : 'rgba(253,224,71,0.18)';
        ctx.beginPath();
        ctx.arc(0, 0, 28 + (1 - k) * 36, 0, Math.PI * 2);
        ctx.fill();
        ctx.restore();
      }
    },

    syncDemoCaption: function () {
      var el = document.getElementById('auDemoLabel');
      if (!el) {
        el = document.createElement('div');
        el.id = 'auDemoLabel';
        el.style.cssText = [
          'position:absolute','left:50%','top:124px','transform:translateX(-50%)',
          'z-index:55','pointer-events:none','text-align:center',
          'font:800 17px PotatoSans,\"PingFang SC\",sans-serif','color:#fde047',
          'text-shadow:-2px -2px 0 #141118,2px -2px 0 #141118,-2px 2px 0 #141118,2px 2px 0 #141118',
          'white-space:nowrap','letter-spacing:0.5px','display:none'
        ].join(';');
        var host = document.getElementById('app') || document.body;
        host.appendChild(el);
      }
      if (this._demoLabel) {
        el.textContent = this._demoLabel; el.style.display = 'block';
        var g = this.game();
        el.style.top = (g && g.bossBannerTimer > 0) ? '200px' : '124px';
      } else { el.textContent = ''; el.style.display = 'none'; }
    },
    drawDemoCaption: function (ctx, viewW) { this.syncDemoCaption(); },

    /* ---- 阶段 1 对比演示（由 ?animdemo=1 或 runPhase1Demo 触发） ---- */
    runPhase1Demo: function (dbg) {
      var game = (dbg && dbg.game) || this.game();
      if (!game || !game.player) return false;
      this._demoRunning = true;
      this._demoT = 0;
      this._demoLabel = '';
      this._demoOnce = {};
      this._demoAcc = 0;
      game.spawnTimer = 1e9;
      game.waveTime = 9999;
      if (game.player) { game.player.invuln = 30; game.player.x = 0; game.player.y = 0; }
      try { if (this.ctx && this.ctx.hideToast) this.ctx.hideToast(); } catch (e) {}
      var toast = document.getElementById('toast');
      if (toast) toast.classList.remove('show');
      return true;
    },

    _once: function (name, t, at) {
      if (t < at || this._demoOnce[name]) return false;
      this._demoOnce[name] = true;
      return true;
    },

    _tickDemo: function (dt, game) {
      this._demoT += dt;
      var t = this._demoT;
      var p = game.player;
      var fx = G.SkillsGameFX;
      this._demoAcc = (this._demoAcc || 0) + dt;

      if (t < 2.4) this._demoLabel = '1 射击：枪口火光与弹壳';
      else if (t < 4.6) this._demoLabel = '2 斩击：刀光拖尾';
      else if (t < 7.0) this._demoLabel = '3 蓄力冲击波';
      else if (t < 8.6) this._demoLabel = '4 普通受击（原版会猛震，现在不震）';
      else if (t < 10.4) this._demoLabel = '5 冲刺残影';
      else if (t < 12.6) this._demoLabel = '6 掉落弧线飞入 / 升级光效';
      else if (t < 14.4) this._demoLabel = '7 开箱光效';
      else if (t < 16.6) this._demoLabel = '8 弹窗过渡出现';
      else if (t < 19.0) this._demoLabel = '9 精英击破（轻度震屏）';
      else this._demoLabel = '';
      this.syncDemoCaption();

      // 演示期间关掉自动开火，避免干扰镜头（射击段再手动喷特效）
      if (game.weapons) {
        for (var wi = 0; wi < game.weapons.length; wi++) game.weapons[wi].cd = 9;
      }

      function pulse(every) {
        if (this._demoAcc >= every) { this._demoAcc = 0; return true; }
        return false;
      }
      var pulseFn = pulse.bind(this);

      if (t < 2.4) {
        if (this._once('shot0', t, 0.2) || pulseFn(0.32)) {
          if (fx) fx.onShot(p.x + 26, p.y - 4, 0.05);
        }
      } else if (t < 4.6) {
        if (this._once('slash0', t, 2.45) || pulseFn(0.45)) {
          if (fx) fx.onSlash(p.x, p.y, (t * 3) % 1.2 - 0.4, 86, ((t * 2) | 0) % 2);
        }
      } else if (t < 7.0) {
        if (this._once('charge0', t, 4.65)) {
          game.altarCharge = 2.4;
          if (fx) fx.onShockwave(p.x, p.y);
        }
        game.altarCharge = Math.max(0.05, 2.4 - (t - 4.65));
        if (pulseFn(0.7) && fx) fx.onShockwave(p.x, p.y);
      } else {
        if (this._once('chargeEnd', t, 7.02)) game.altarCharge = 0;
      }

      if (this._once('hurt', t, 7.15)) {
        p.hitFlash = 0.35;
        if (!this.enabled) game.shake = 10;
      }
      if (t >= 7.15 && t < 8.4) p.hitFlash = Math.max(p.hitFlash, 0.12);

      if (t >= 8.7 && t < 10.2) {
        p.dashTime = 0.25;
        if (this._once('dash', t, 8.7)) this.onDash(game);
      } else if (this._once('dashEnd', t, 10.25)) {
        p.dashTime = 0;
      }

      if (this._once('drop', t, 10.5)) {
        game.drops = game.drops || [];
        game.drops.push({
          cid: 90001, x: p.x + 130, y: p.y - 70, kind: 'mat', val: 4, xp: 0, magnet: true
        });
        this.onLevelUp(game);
        if (this.ctx && this.ctx.addFloatText) {
          try { this.ctx.addFloatText(p.x, p.y - 36, '升级 LV.2!', '#fbbf24', 17); } catch (e) {}
        }
      }
      if (t >= 11.2 && t < 12.4 && this._once('level2', t, 11.2)) this.onLevelUp(game);

      if (this._once('crate', t, 12.7)) this.onCrateOpen(game);
      if (t >= 13.4 && t < 14.3 && this._once('crate2', t, 13.4)) this.onCrateOpen(game);

      if (this._once('modal', t, 14.5)) {
        try { if (G.__dbg && G.__dbg.setOverlay) G.__dbg.setOverlay('pauseOverlay'); } catch (e) {}
      }
      if (this._once('modalOff', t, 16.3)) {
        try { if (G.__dbg && G.__dbg.setOverlay) G.__dbg.setOverlay(null); } catch (e) {}
      }

      if (this._once('elite', t, 16.7)) {
        var ex = p.x + 70, ey = p.y - 8;
        if (this.ctx && this.ctx.spawnDeathFx) {
          try { this.ctx.spawnDeathFx(ex, ey, { elite: true, kind: 'bruiser', radius: 22, color: '#7dd3fc' }); } catch (e) {}
        }
        if (this.enabled) this.punch('elite_death');
        else game.shake = Math.max(game.shake, 1.1);
        if (fx) { fx.onHit(ex, ey, '88!', '#ff5a5a'); fx.onShockwave(ex, ey); }
        if (this.ctx && this.ctx.addFloatText) {
          try { this.ctx.addFloatText(ex, ey - 24, '88!', '#ff5a5a', 20); } catch (e) {}
        }
      }

      if (t > 19.6) {
        this._demoRunning = false;
        this._demoLabel = '';
        this.syncDemoCaption();
      }
    },

    /* ========== 阶段 2 ========== */
    deaths: [],
    _endRaf: 0,
    _endT: 0,
    _endWin: false,
    _bossIntroName: '',
    _p2Once: {},
    _p2T: 0,
    _p2Running: false,

    bossBannerText: function (game) {
      var name = this.bossNameOf(game);
      return name ? ('高能警报：' + name + '降临！') : '高能警报：巨型外星母体降临！';
    },

    bossNameOf: function (game) {
      if (!game) return '';
      var list = game.enemies || [];
      for (var i = 0; i < list.length; i++) {
        if (list[i] && list[i].boss && !list[i].dead) return list[i].bossName || this.bossNameForKind(list[i].kind, game.wave);
      }
      return this.bossNameForWave(game.wave);
    },

    bossNameForKind: function (kind, wave) {
      if (kind === 'boss_mid') return '机械屠夫霸主';
      if (kind === 'boss_final') return '虚空混沌母皇';
      if (kind === 'boss') return '外星母体';
      return this.bossNameForWave(wave);
    },

    bossNameForWave: function (w) {
      w = w | 0;
      if (w === 10) return '机械屠夫霸主';
      if (w === 15) return '外星母体';
      if (w === 20 || (w > 20 && w % 5 === 0)) return '虚空混沌母皇';
      return '';
    },

    enemyMotion: function (en, t) {
      var kind = (en && en.kind) || 'chaser';
      var speed = 9.5;
      var hopAmp = en.boss ? 5 : 4.5;
      if (kind === 'spitter') speed = 12;
      else if (kind === 'swarmer') { speed = 14; hopAmp = 5.5; }
      else if (kind === 'sniper') { speed = 7.5; hopAmp = 3.2; }
      else if (kind === 'shielder') { speed = 6.2; hopAmp = 2.4; }
      else if (kind === 'ghost') { speed = 8; hopAmp = 6.5; }
      else if (kind === 'healer') { speed = 8; hopAmp = 3.6; }
      else if (kind === 'bomber') { speed = 11; hopAmp = 5.2; }
      else if (kind === 'charger') { speed = 10; hopAmp = 4.8; }
      else if (kind === 'bruiser' || kind === 'inferno') { speed = 7; hopAmp = 3.6; }
      if (en.aiState === 'windup' || en.aiState === 'fuse') hopAmp *= 0.25;
      var phase = t * speed + (en.x || 0) * 0.03;
      var hop = Math.abs(Math.sin(phase)) * hopAmp;
      if (kind === 'ghost') hop = (0.55 + 0.45 * Math.sin(phase)) * hopAmp;
      var hit = 0;
      if ((en.hitFlash || 0) > 0) {
        var e = Math.min(1, en.hitFlash / 0.22);
        hit = (0.16 + 0.14 * e) * (0.7 + 0.3 * Math.cos(en.hitFlash * 42));
      }
      return { phase: phase, hop: hop, hitSquash: hit };
    },

    telegraphWindow: function (en) {
      if (!en || en.dead) return 0;
      if (TELFIX_ON && (en.s2Freeze || 0) > 0) return 0; // [TELFIX] 冰冻不亮蓄力预警
      if (en.kind === 'charger' && en.aiState === 'windup') return 1;
      if (en.kind === 'bomber' && en.aiState === 'fuse') return 1;
      var t = en.aiTimer;
      if (t == null) return 0;
      if (TELFIX_ON) { // [TELFIX] 射程外不开火不亮假预警 + 返回值强钳 [0, 1]
        var dist = nearestHeroDist(this, en);
        if (en.kind === 'spitter' && dist > 460) return 0;
        if (en.kind === 'sniper' && dist > 580) return 0;
        if (en.kind === 'inferno' && dist > 460) return 0;
        if (en.kind === 'ghost' && (dist < 100 || dist > 440)) return 0;
        var raw = 0;
        if (en.boss && t <= 0.6) raw = (0.6 - t) / 0.6;
        else if (en.kind === 'sniper' && t <= 0.55) raw = (0.55 - t) / 0.55;
        else if (en.kind === 'inferno' && t <= 0.45) raw = (0.45 - t) / 0.45;
        else if (en.kind === 'spitter' && t <= 0.35) raw = (0.35 - t) / 0.35;
        else if (en.kind === 'healer' && t <= 0.5) raw = (0.5 - t) / 0.5;
        else if (en.kind === 'ghost' && t <= 0.35) raw = (0.35 - t) / 0.35;
        if (raw > 1 && G.__telfix) G.__telfix.clamped++;
        return clamp(raw, 0, 1);
      }
      if (en.boss && t <= 0.6) return (0.6 - t) / 0.6;
      if (en.kind === 'sniper' && t <= 0.55) return (0.55 - t) / 0.55;
      if (en.kind === 'inferno' && t <= 0.45) return (0.45 - t) / 0.45;
      if (en.kind === 'spitter' && t <= 0.35) return (0.35 - t) / 0.35;
      if (en.kind === 'healer' && t <= 0.5) return (0.5 - t) / 0.5;
      if (en.kind === 'ghost' && t <= 0.35) return (0.35 - t) / 0.35;
      return 0;
    },

    prepEnemy: function (en, t) {
      if (!en) return;
      en._auTel = this.telegraphWindow(en);
    },

    afterDrawEnemy: function (ctx, en, t) {
      if (!ctx || !en || !this.enabled) return;
      this.drawTelegraph(ctx, en);
    },

    drawTelegraph: function (ctx, en) {
      var w = en._auTel || this.telegraphWindow(en);
      if (w <= 0) return;
      if (TELFIX_ON) { if (w > 1 && G.__telfix) G.__telfix.clamped++; w = clamp(w, 0, 1); } // [TELFIX] 双重封顶防炸屏
      var p = gamePlayer(this);
      ctx.save();
      ctx.translate(en.x, en.y);
      ctx.lineCap = 'round';
      ctx.lineJoin = 'round';
      if (en.kind === 'charger' && en.aiState === 'windup') {
        ctx.strokeStyle = 'rgba(253, 186, 116, 0.85)';
        ctx.fillStyle = 'rgba(249, 115, 22, 0.22)';
        ctx.lineWidth = 3;
        var lx = (en.chargeVx || 0) * 0.5, ly = (en.chargeVy || 0) * 0.5;
        ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(lx, ly); ctx.stroke();
        ctx.fillStyle = '#fde047';
        ctx.font = '900 16px PotatoSans, sans-serif';
        ctx.textAlign = 'center';
        ctx.strokeStyle = '#141118'; ctx.lineWidth = 4;
        var flash = (Math.sin((en.aiTimer || 0) * 28) > 0);
        if (flash) { ctx.strokeText('!', 0, -en.radius - 10); ctx.fillText('!', 0, -en.radius - 10); }
      } else if (en.kind === 'bomber' && en.aiState === 'fuse') {
        var prog = 1 - Math.max(0, Math.min(1, (en.aiTimer || 0) / 0.65));
        ctx.strokeStyle = 'rgba(239,68,68,' + (0.45 + prog * 0.5) + ')';
        ctx.lineWidth = 3;
        ctx.setLineDash([5, 4]);
        ctx.beginPath(); ctx.arc(0, 0, 20 + prog * 70, 0, Math.PI * 2); ctx.stroke();
        ctx.setLineDash([]);
        if (Math.floor((en.aiTimer || 0) * 16) % 2 === 0) {
          ctx.fillStyle = '#fde047'; ctx.font = '900 15px PotatoSans, sans-serif';
          ctx.textAlign = 'center'; ctx.strokeStyle = '#141118'; ctx.lineWidth = 4;
          var _bImg = (typeof window !== 'undefined' && window.__ICON1_IMG) ? window.__ICON1_IMG('ui_bomb') : null; /* [ICON1] */
          if (_bImg && _bImg.complete && _bImg.naturalWidth > 0) {
            ctx.drawImage(_bImg, -11, -en.radius - 26, 22, 22);
          } else {
            ctx.beginPath(); ctx.arc(0, -en.radius - 14, 9, 0, Math.PI * 2);
            ctx.fillStyle = '#ef4444'; ctx.fill(); ctx.lineWidth = 2.5; ctx.strokeStyle = '#141118'; ctx.stroke();
            ctx.fillStyle = '#fde047'; ctx.fillText('!', 0, -en.radius - 9);
          }
        }
      } else if (en.kind === 'sniper' || en.kind === 'spitter' || en.kind === 'inferno' || en.boss) {
        var ang = 0;
        if (p) ang = Math.atan2(p.y - en.y, p.x - en.x);
        var col = en.boss ? '#f43f5e' : (en.kind === 'sniper' ? '#c084fc' : (en.kind === 'inferno' ? '#fb923c' : '#f472b6'));
        ctx.rotate(ang);
        ctx.strokeStyle = col;
        ctx.globalAlpha = 0.35 + 0.5 * w;
        ctx.lineWidth = en.boss ? 4 : 2.4;
        ctx.setLineDash([6, 5]);
        var len = en.boss ? 160 : (en.kind === 'sniper' ? 200 : 120);
        if (en.kind === 'inferno' || (en.boss && en.kind !== 'boss_final')) {
          ctx.beginPath();
          ctx.moveTo(0, 0);
          ctx.lineTo(len, -len * 0.22);
          ctx.lineTo(len, len * 0.22);
          ctx.closePath();
          ctx.fillStyle = col; ctx.globalAlpha = 0.16 + 0.2 * w; ctx.fill();
          ctx.globalAlpha = 0.45 + 0.4 * w; ctx.stroke();
        } else if (en.boss && en.kind === 'boss_final') {
          ctx.setLineDash([]);
          ctx.beginPath(); ctx.arc(0, 0, 28 + w * 50, 0, Math.PI * 2); ctx.stroke();
          for (var k = 0; k < 12; k++) {
            var a = k * Math.PI / 6;
            ctx.beginPath(); ctx.moveTo(Math.cos(a) * 20, Math.sin(a) * 20);
            ctx.lineTo(Math.cos(a) * (40 + w * 36), Math.sin(a) * (40 + w * 36)); ctx.stroke();
          }
        } else {
          ctx.beginPath(); ctx.moveTo(12, 0); ctx.lineTo(len, 0); ctx.stroke();
          ctx.setLineDash([]);
          if (TELFIX_ON) { // [TELFIX] 柔和发光蓄力小珠（半径 4.5..7.3px）
            var bx = 10 + w * 5, br = 4.5 + w * 2.8;
            ctx.fillStyle = col;
            ctx.globalAlpha = 0.22 + 0.16 * w;
            ctx.beginPath(); ctx.arc(bx, 0, br + 3.5, 0, Math.PI * 2); ctx.fill();
            ctx.globalAlpha = 0.72 + 0.22 * w;
            ctx.beginPath(); ctx.arc(bx, 0, br, 0, Math.PI * 2); ctx.fill();
            ctx.fillStyle = '#fff5fa';
            ctx.globalAlpha = 0.85;
            ctx.beginPath(); ctx.arc(bx - 1, -1, br * 0.42, 0, Math.PI * 2); ctx.fill();
          } else {
            ctx.fillStyle = col;
            ctx.beginPath(); ctx.arc(8 + w * 6, 0, 5 + w * 3, 0, Math.PI * 2); ctx.fill();
          }
        }
        ctx.setLineDash([]);
      } else if (en.kind === 'healer') {
        var _r1 = window.__read1 && window.__read1.on; // [PIXI1] G2 治疗圈降噪
        if (!_r1 || window.__read1.allowHealerRing()) {
          ctx.strokeStyle = 'rgba(52,211,153,' + (_r1 ? (0.18 + w * 0.25) : (0.35 + w * 0.5)) + ')';
          ctx.lineWidth = _r1 ? 1.6 : 2.5;
          ctx.beginPath(); ctx.arc(0, 0, 18 + w * 28, 0, Math.PI * 2); ctx.stroke();
          ctx.fillStyle = 'rgba(52,211,153,' + (_r1 ? (0.04 + w * 0.06) : (0.08 + w * 0.12)) + ')';
          ctx.fill();
        }
      } else if (en.kind === 'ghost') {
        ctx.globalAlpha = 0.35 + 0.5 * w;
        ctx.strokeStyle = '#38bdf8'; ctx.lineWidth = 2.5;
        ctx.setLineDash([3, 3]);
        ctx.beginPath(); ctx.arc(0, 0, en.radius * (1.3 + w), 0, Math.PI * 2); ctx.stroke();
        ctx.setLineDash([]);
      }
      ctx.restore();
    },

    onDeathFx: function (opts, x, y) {
      opts = opts || {};
      if (opts.boss) this.punch('boss_death');
      else if (opts.elite) this.punch('elite_death');
      if (!this.enabled) return;
      if (x == null) return;
      var ev = {
        kind: opts.kind || 'chaser',
        x: x, y: y,
        r: opts.radius || 16,
        color: opts.color || '#a855f7',
        elite: !!(opts.elite || opts.boss),
        boss: !!opts.boss,
        t: 0,
        max: opts.boss ? 0.7 : (opts.elite ? 0.55 : 0.42)
      };
      this.deaths.push(ev);
      while (this.deaths.length > 8) this.deaths.shift();
    },

    // keep backward compat with phase-1 hook (opts only)
    // hook will be updated to pass x,y; this wrapper also works if only opts given

    onMaterialize: function (game, s, n0) {
      if (!this.enabled || !game) return;
      var list = game.enemies || [];
      var en = list[list.length - 1];
      if (!en || !s) return;
      if (en.boss) {
        en.spawnAnim = 0.85;
        this._bossIntroName = en.bossName || this.bossNameForKind(en.kind, game.wave);
      }
    },

    drawDeaths: function (ctx, dt) {
      if (!this.enabled || !ctx) return;
      for (var i = this.deaths.length - 1; i >= 0; i--) {
        var d = this.deaths[i];
        var u = d.t / d.max;
        if (u >= 1) { continue; }
        ctx.save();
        ctx.translate(d.x, d.y);
        var a = 1 - u;
        ctx.globalAlpha = a;
        if (d.kind === 'ghost') {
          ctx.globalAlpha = a * 0.7;
          ctx.strokeStyle = '#38bdf8'; ctx.lineWidth = 2;
          ctx.beginPath(); ctx.arc(0, -u * 18, d.r * (1 + u * 0.8), 0, Math.PI * 2); ctx.stroke();
        } else if (d.kind === 'healer') {
          ctx.fillStyle = 'rgba(52,211,153,' + (0.35 * a) + ')';
          ctx.beginPath(); ctx.arc(0, 0, d.r + u * 28, 0, Math.PI * 2); ctx.fill();
        } else if (d.kind === 'shielder') {
          ctx.strokeStyle = '#93c5fd'; ctx.lineWidth = 3;
          for (var s = 0; s < 5; s++) {
            var ang = s * 1.26 + u * 3;
            ctx.beginPath();
            ctx.moveTo(Math.cos(ang) * d.r * 0.3, Math.sin(ang) * d.r * 0.3);
            ctx.lineTo(Math.cos(ang) * (d.r + u * 22), Math.sin(ang) * (d.r + u * 22));
            ctx.stroke();
          }
        } else if (d.kind === 'spitter') {
          ctx.fillStyle = '#f472b6';
          for (var p = 0; p < 6; p++) {
            var pa = p * 1.05;
            ctx.beginPath(); ctx.arc(Math.cos(pa) * u * 22, Math.sin(pa) * u * 16, 3.2 * a, 0, Math.PI * 2); ctx.fill();
          }
        } else if (d.kind === 'bomber') {
          ctx.fillStyle = 'rgba(251,146,60,' + (0.4 * a) + ')';
          ctx.beginPath(); ctx.arc(0, 0, d.r + u * 36, 0, Math.PI * 2); ctx.fill();
        } else if (!d.elite && G.__feel1 && G.__feel1.on) {
          // [FEEL1] 普通怪：交给白烟，不再画有色残影
        } else {
          // 通用：压扁倒下再淡出
          ctx.translate(0, u * 6);
          ctx.scale(1 + u * 0.45, 1 - u * 0.55);
          ctx.fillStyle = d.color;
          ctx.strokeStyle = '#141118'; ctx.lineWidth = 2;
          ctx.beginPath(); ctx.ellipse(0, 0, d.r * 0.9, d.r * 0.7, 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
        }
        if (d.boss) {
          ctx.globalAlpha = 0.5 * a;
          ctx.strokeStyle = '#fde047'; ctx.lineWidth = 3;
          ctx.beginPath(); ctx.arc(0, 0, d.r + u * 50, 0, Math.PI * 2); ctx.stroke();
        }
        ctx.restore();
      }
    },

    drawClientEnemy: function (ctx, kind, x, y, radius, t, drawFn, tint) {
      ctx.save();
      ctx.translate(x, y);
      var fake = { kind: kind, x: x, y: y, radius: radius || 16, boss: kind && String(kind).indexOf('boss') === 0 };
      var mo = this.enemyMotion(fake, t || 0);
      ctx.translate(0, -mo.hop);
      ctx.rotate(Math.sin(mo.phase) * 0.09);
      ctx.scale(1 + Math.cos(mo.phase * 2) * 0.08, 1 - Math.cos(mo.phase * 2) * 0.08);
      var size = (radius || 16) * 2.8;
      if (typeof drawFn === 'function') drawFn('en_' + kind, size, tint || null); // [FEEL1] 受击纯白
      ctx.restore();
    },

    showEndPose: function (victory) {
      var c = document.getElementById('auEndPose');
      if (!c) return;
      if (!this.enabled) { c.style.display = 'none'; return; }
      c.style.display = 'block';
      this._endWin = !!victory;
      this._endT = 0;
      var self = this;
      if (this._endRaf) cancelAnimationFrame(this._endRaf);
      var tick = function () {
        var ov = document.getElementById('endOverlay');
        if (!ov || !(ov.classList.contains('active') || ov.classList.contains('anim-out'))) {
          self._endRaf = 0; return;
        }
        self._endT += 0.016;
        self._drawEndPose(c);
        self._endRaf = requestAnimationFrame(tick);
      };
      this._endRaf = requestAnimationFrame(tick);
    },

    _drawEndPose: function (c) {
      var ctx = c.getContext('2d');
      var w = c.width, h = c.height;
      ctx.clearRect(0, 0, w, h);
      var game = this.game();
      var charId = (game && game.char && game.char.id) || 'balanced';
      var t = this._endT;
      var win = this._endWin;
      ctx.save();
      ctx.translate(w / 2, h * 0.72);
      // 地面影子
      ctx.fillStyle = 'rgba(0,0,0,0.35)';
      ctx.beginPath(); ctx.ellipse(0, 8, 36, 12, 0, 0, Math.PI * 2); ctx.fill();
      var st = {
        facing: 1,
        moving: false,
        walkPhase: 0,
        t: t,
        hitFlash: win ? 0 : 0.16,
        dashTime: 0,
        items: [],
        weapons: [],
        skipWeapons: true,
        skipGear: true,
        animBoost: true,
        chargeP: win ? 0 : 0.45,
        ultLift: win ? 0.85 + 0.15 * Math.sin(t * 3) : 0
      };
      if (win) {
        ctx.translate(0, -8 - Math.sin(t * 3) * 4);
      } else {
        ctx.rotate(-0.08);
        ctx.translate(0, 6);
      }
      var _drewRig = false;
      if (window.PotatoGameRig && PotatoGameRig.draw) {
        try { _drewRig = !!PotatoGameRig.draw(ctx, charId, 0, 0, st, { size: 92 }); } catch (e) {}
      }
      if (!_drewRig) { // [AUDITFIX] REND-12 S3 新增角色结算立绘兜底
        var _hImgs = window.__handDrawnImgs;
        var _im = _hImgs && (_hImgs['hero_' + charId] || _hImgs.hero_balanced);
        if (_im && _im.complete && _im.naturalWidth > 0) {
          ctx.drawImage(_im, -46, -46, 92, 92);
        }
      }
      ctx.restore();
      ctx.font = '800 15px PotatoSans, "PingFang SC", sans-serif';
      ctx.textAlign = 'center';
      ctx.lineWidth = 4; ctx.strokeStyle = '#141118';
      ctx.fillStyle = win ? '#fde047' : '#fda4af';
      var cap = win ? '闪亮登场！' : '下回一定……';
      ctx.strokeText(cap, w / 2, 22);
      ctx.fillText(cap, w / 2, 22);
    },

    runPhase2Demo: function (dbg) {
      var game = (dbg && dbg.game) || this.game();
      if (!game || !game.player) return false;
      this._p2Running = true;
      this._p2T = 0;
      this._p2Once = {};
      this._demoRunning = false;
      this._demoLabel = '';
      game.spawnTimer = 1e9;
      game.waveTime = 9999;
      game.enemies = [];
      if (game.player) { game.player.invuln = 30; game.player.x = 0; game.player.y = 0; game.player.vx = 0; game.player.vy = 0; }
      try { if (this.ctx && this.ctx.hideToast) this.ctx.hideToast(); } catch (e) {}
      var toast = document.getElementById('toast');
      if (toast) toast.classList.remove('show');
      return true;
    },

    _p2tick: function (dt, game) {
      this._p2T += dt;
      var t = this._p2T;
      var p = game.player;
      var dbg = G.__dbg || {};
      var mat = this.ctx && this.ctx.materializeEnemy;
      if (!mat && dbg.materializeEnemy) mat = dbg.materializeEnemy;
      var kill = dbg.killEnemy;
      var self = this;
      function once(name, at) {
        if (t < at || self._p2Once[name]) return false;
        self._p2Once[name] = true; return true;
      }
      function clearEn() { game.enemies = []; }

      if (t < 2.4) this._demoLabel = '走路加强（66px）';
      else if (t < 4.4) this._demoLabel = '受击反应';
      else if (t < 7.0) this._demoLabel = '冲锋怪前摇';
      else if (t < 9.2) this._demoLabel = '自爆怪引线 / 死亡';
      else if (t < 11.6) this._demoLabel = '狙击瞄准前摇';
      else if (t < 14.2) this._demoLabel = 'Boss 登场横幅';
      else if (t < 16.8) this._demoLabel = 'Boss 弹幕前摇与击破';
      else if (t < 20.0) this._demoLabel = '结算亮相';
      else this._demoLabel = '';
      this.syncDemoCaption && this.syncDemoCaption();

      if (game.weapons) for (var i = 0; i < game.weapons.length; i++) game.weapons[i].cd = 9;

      if (t < 2.4) {
        p.vx = 80; p.moving = true;
      } else if (once('walkEnd', 2.4)) { p.vx = 0; }

      if (once('hit', 2.55)) p.hitFlash = 0.4;
      if (t >= 2.55 && t < 4.2) p.hitFlash = Math.max(p.hitFlash, 0.12);

      if (once('charger', 4.5) && mat) {
        clearEn();
        mat({ kind: 'charger', x: 70, y: -8 });
        var ch = game.enemies[game.enemies.length - 1];
        if (ch) { ch.aiState = 'windup'; ch.aiTimer = 1.15; ch.chargeVx = -220; ch.chargeVy = 0; ch.vx = 0; ch.vy = 0; }
      }
      if (once('chargerDie', 6.3)) {
        var ch2 = game.enemies[0];
        if (ch2) {
          this.onDeathFx({ kind: 'charger', radius: ch2.radius, color: ch2.color }, ch2.x, ch2.y);
          if (this.ctx && this.ctx.spawnDeathFx) try { this.ctx.spawnDeathFx(ch2.x, ch2.y, { kind: 'charger', radius: ch2.radius, color: ch2.color }); } catch (e) {}
          game.enemies = [];
        }
      }

      if (once('bomber', 7.15) && mat) {
        clearEn();
        mat({ kind: 'bomber', x: 55, y: 10 });
        var bm = game.enemies[game.enemies.length - 1];
        if (bm) { bm.aiState = 'fuse'; bm.aiTimer = 0.65; }
      }
      if (t >= 7.15 && t < 8.7 && game.enemies[0] && game.enemies[0].kind === 'bomber') {
        game.enemies[0].aiState = 'fuse';
        game.enemies[0].aiTimer = Math.max(0.02, 0.65 - (t - 7.15));
      }
      if (once('bomberDie', 8.75)) {
        var b2 = game.enemies[0];
        if (b2) {
          this.onDeathFx({ kind: 'bomber', radius: b2.radius, color: b2.color }, b2.x, b2.y);
          if (this.ctx && this.ctx.spawnDeathFx) try { this.ctx.spawnDeathFx(b2.x, b2.y, { kind: 'bomber', radius: b2.radius, color: '#ef4444' }); } catch (e) {}
          game.enemies = [];
        }
      }

      if (once('sniper', 9.35) && mat) {
        clearEn();
        mat({ kind: 'sniper', x: 90, y: -20 });
        var sn = game.enemies[game.enemies.length - 1];
        if (sn) { sn.aiTimer = 0.55; sn.vx = 0; sn.vy = 0; }
      }
      if (t >= 9.35 && t < 11.3 && game.enemies[0] && game.enemies[0].kind === 'sniper') {
        game.enemies[0].aiTimer = Math.max(0.05, 0.55 - (t - 9.35) * 0.35);
      }
      if (once('sniperDie', 11.35)) {
        var s2 = game.enemies[0];
        if (s2) {
          this.onDeathFx({ kind: 'sniper', radius: s2.radius, color: s2.color }, s2.x, s2.y);
          if (this.ctx && this.ctx.spawnDeathFx) try { this.ctx.spawnDeathFx(s2.x, s2.y, { kind: 'sniper', radius: s2.radius, color: s2.color }); } catch (e) {}
          game.enemies = [];
        }
      }

      if (once('bossIntro', 11.75) && mat) {
        clearEn();
        game.wave = 10;
        game.bossBannerTimer = 1.65;
        this.onBossIntro();
        mat({ kind: 'boss_mid', x: 0, y: -40 });
        var bo = game.enemies[game.enemies.length - 1];
        if (bo) { bo.spawnAnim = 0.85; bo.aiTimer = 0.8; this._bossIntroName = bo.bossName; }
      }
      if (t >= 14.3 && t < 16.4 && game.enemies[0] && game.enemies[0].boss) {
        game.enemies[0].aiTimer = Math.max(0.08, 0.6 - (t - 14.3) * 0.4);
        game.bossBannerTimer = 0;
      }
      if (once('bossDie', 16.35)) {
        var bo2 = game.enemies[0];
        if (bo2) {
          this.onDeathFx({ kind: bo2.kind, boss: true, elite: true, radius: bo2.radius, color: bo2.color }, bo2.x, bo2.y);
          if (this.ctx && this.ctx.spawnDeathFx) try { this.ctx.spawnDeathFx(bo2.x, bo2.y, { kind: bo2.kind, boss: true, elite: true, radius: bo2.radius, color: bo2.color }); } catch (e) {}
          game.enemies = [];
        }
      }

      if (once('end', 17.0)) {
        try {
          if (dbg.setOverlay) {
            // 不走真实结算，避免改 state 打断演示循环
            var ov = document.getElementById('endOverlay');
            var title = document.getElementById('endTitle');
            var sub = document.getElementById('endSub');
            if (title) title.textContent = '异星突围成功！';
            if (sub) sub.textContent = '结算亮相';
            if (dbg.setOverlay) dbg.setOverlay('endOverlay');
            this.showEndPose(true);
          }
        } catch (e) {}
      }
      if (once('endOff', 20.1)) {
        try { if (dbg.setOverlay) dbg.setOverlay(null); } catch (e) {}
      }
      if (t > 21.2) {
        this._p2Running = false;
        this._demoLabel = '';
        this.syncDemoCaption && this.syncDemoCaption();
      }
    }

  };

  api.MARK = MARK;
  G.AnimUpgrade = api;
})(typeof window !== 'undefined' ? window : this);
