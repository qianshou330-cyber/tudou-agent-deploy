# animfw4e（release_animfw4e）— 自测记录

未部署、未 SSH、未读 secrets、未 git push。未叠 titlefx。sfx/bgm/vfx_smoke、蛮牛冲撞、VFX/BOSSANIM/HITFX 未改。rule 5（页面加载期间排其余角色站立 1x）保持 4d 行为，未推迟到 load 之后。

## 产物与构建
- 构建：`python3 tools/apply_animfw4e.py --base release_bossanim_live --out release_animfw4e --assets release_charanim2/anim`
- 模块源生成：`python3 animfw4e_build/tools/mk_animfw4e.py`（从 4d 源 8257c5a9 逐处替换，每处恰好 1 次；输出已存在则拒绝）
- md5：`release_animfw4e/index.html` **bb276bb7881b8968ae45808e1a57fd04**；`tools/animfw4e_src/animfw.js` **2e269f4ef0c31b7ac6728939bf9e7aad**；`tools/apply_animfw4e.py` **f8239b127d311d983d0b4761704c6659**；`anim/index.json` 100591cbeb1d8ada6b6e53a86b3d9f5e（与 4d 同）；mk_animfw4e.py 70d15b12；rt4e.py 2b31059f
- 基线只认 85088e2b；`--help` 不构建；已有 `--out` 拒绝；用 4d（11790f7d）当基线被拒；临时目录重放与正式产物 `diff -r` 一致。
- diff vs 85088e2b：只有 `index.html` + `anim/`（11 项）。去掉 ANIMFW 模块段后 live 与 4e 的 index.html 逐字节相同（快照代码未动）。
- 锚点（live / 4e）：`[VFX` 51/51，`[BOSSANIM]` 11/11，`[HITFX` 21/21，`BOSSANIM.onClientSnap(data)` 1/1，`HERO_ANCHORS` 1/1，rigDrawHero hook 1/1，`const ANIMFW =` 1/1。ANIMFW js 里 `.abort(` 0 处（html 里唯一的 `.abort(` 在 18300 行，是游戏自己 8s 超时的 AbortController，不在 ANIMFW）。
- 4d 未动：release_animfw4d 11790f7d，src 8257c5a9，apply_animfw4d d145bf02。
- 素材：apply 复制 `--assets` 时不再带纯测试文件 `anim/index_fallback_test.json` 和 `anim/placeholder/`（正式 index.json 不引用；4d 和 charanim2 里有，只被 `?animfw=1&animfwm=index_fallback_test.json` 测试用）。
- 旧版：第一版 4e（index ca0c1157 / js 336b327a / apply 74ddfa88）及其日志在 `animfw4e_build/old_ca0c1157/`。

## 本版（bb276bb7）相对旧 4e（ca0c1157）
1. `gameWarm`（src 412 行）：hat4 JSON 还没到时不再 `return`，先排基础站立 / walk 1x（规则 4），只是不排基础 2x。
2. 局内兜底顺序（src 731 行）改为 站立 → walk → idle → hit → death（1x/2x 都算，已 usable 才用），受击红照常叠。
3. 素材不带测试文件（见上）。
其余（api.on 提前、protSet、rAF 心跳 gc、lastU、hide）与旧 4e 相同。

## 各项代码原因与修法（4d 源行号；4e 源行号）
**修 1（1.5M 真实开屏对局画骨骼）**
- 主因：4d `gc()`（4d src 394–397）只看 `keep` 和 `hold && titleOn`。点开始后 titleOn=false、hold 失效，选中角色在选角页就下好的站立 / walk 1x（以及 2x）到期就被释放。偏偏 load 之前游戏根本不画世界（见下「neither」），ANIMFW.draw 不被调用，也就没有续命。load 时游戏开始画 → `rigDrawHero` → `ANIMFW.draw` 找不到图集 → `return false`（4d src 694）→ 原版骨骼，同时重下图集。证据：程序2 的 4d `B_slow15_w300_ranger_none` net 里 ranger/stand.png、walk.png 都下了两次（第二次在 load 附近）；`B_slow15_w300_balanced_none` 的 idle.png/walk.png 也是两次。
- 次因：清单没到时 `api.on=false`（4d src 77 行才置 true）→ hook 直接画骨骼；JSON 没到 `rec.status!=='ready'` → return false（4d src 631）。
- 修法：对局中 `protSet`（4e src 405）保护选中角色当前造型的站立 / walk（2x 已 ok 才只留 2x，否则留 1x）和每个角色最后画过的单位（lastU，src 767）；`gameWarm`（412）每 250ms 在对局中排选中角色站立 / walk 1x（不等主角第一次被画）；api.on 在清单请求发出时就为 true（69），清单失败 / 空才关；对局中清单 / JSON / 图集没到一律返回 true 不画（664、667、742），只有 JSON 失败或站立 1x 下载失败才退原版。
- 结果：所有 playing 帧 rigMain=0；load 时进局时的 1x 仍在内存，画布一开始画就画 1x 或已到的 2x（见表「进局时选中1x」「画布开始画主角page ms」=「首精灵page ms」）。

**修 2（序列帧之后回骨骼，受击红）**
- 主因：4d drawIn 的 hit 兜底（4d src 685–693）只试 standOf(R) 和 idle，hat4 ranger 的 standOf=idle.png，walk 已到也不用；变体缺 hit 时 R 退回基础 rec，基础图集没下 → 全部失败 → `return false`（694）→ 原版骨骼 + 受击红 tint。加上修 1 的 gc 释放，切状态时目标图集常不在。
- 修法：对局中最后兜底（4e src 731）按 hat4 → 基础，站立/walk/idle/hit/death 任一已 usable 都画（walk 在受击/走路时继续播），仍没有才不画（742）。

**修 3（rAF 停 >10s 后回骨骼）**
- 主因：`setInterval(gc,1000)` 按墙钟，rAF 停时 keep 照样到期，KEEP_GAME=10s 后释放；恢复后 draw 找不到 → return false。
- 修法：模块自己的 rAF 心跳（4e src 399 `startHb`）；gc 在心跳超过 1s 未跳时直接返回（430，stats.gcSkip）；恢复时把所有单位 keep 顺延停摆时长；再加上 protSet / 兜底。

**轻微（C_mid12_asap 对局第 0 帧画了 balanced）**
- 追查：rt4d 在 rAF 里 `setTimeout(samp,0)` 收帧。第 0 帧的绘制发生在点击之前那次 rAF（state 仍是 title，画的是选角面板下面的标题世界默认英雄 balanced），点击（playwright evaluate）插在 rAF 和 samp 之间，samp 读到 state=playing，于是把这帧算成对局第 0 帧。rt4e 增加「绘制当时 state」列：这些帧 sprAtDrawPlaying=0、rigAtDrawPlaying=0；对局里绘制当时为 playing 的帧没有一帧画过别的角色。旧 4e 的 C_slow15/RS15_local 第 0 帧同样是这个采样时序（截图 `old_ca0c1157/logs/shots/C_slow15_w300_ranger_none/f03137_play0.jpg` 是无 HUD 的标题世界；同一时刻页面截图 `play_00000ms.png` 已是 ranger）。本版这几组第 0 帧已是 ranger。没有改模块去隐藏标题世界英雄（那会让标题页退原版骨骼）。

## 「neither」与可点时间（如实）
- load 之前游戏不画世界和主角：游戏主循环 `rafId = requestAnimationFrame(loop)` 和 `resizeCanvas()` 只在 `window.onload`（index 17716–17728）里启动。load 前点开始，state 变 playing、HUD 出现，但地图 / 敌人 / 主角画布不画，波次倒计时不走（`logs/shots/B_slow15_w300_ranger_none/play_10000ms.png`：HUD 有、地图黑、倒计时仍 23；采样帧截图是 300×150 黑画布）。这段 ANIMFW.draw 根本不被调用（dDraws=0、dHide=0、rig 0）。基座 85088e2b 同样如此（程序2 BASE_B：load 后才开始画）。本轮没有改开屏 9 秒逻辑，也没有改游戏 load 逻辑。
- 开始没有等到序列帧才开放：没有拦开始键。
- 1.5M B 组（rt4e `--splash`：`#splash` 不在且 `startBtn` 在才算可点）可点约 17.3–17.4s，与 DCL 同时（ranger w15000 一组 28.01s）。play_t0 约 29.4–32.9s（选角 + 等待后点开始）。地图 / 主角在 load 59–65s 才开始画，此时进局时已下好的 1x 还在内存，就画 1x（或已到的 2x）。
- 与程序2 的差异：他的 25.7s 是他测到的可点 / 点开始时刻，我们测到 17.3s。两边口径相同（可点≈DCL；开屏 9s 兜底比 DCL 早，所以由 DCL 决定）。我们的 4257 经 4258 wrangler 给 index.html 发 gzip/br（3.80MB → 2.39/2.35MB，在 187500 B/s 下约少 7–8s），差值与此相符；程序2 用的 4261 服务是否压缩**未核实**（规定不碰 4261–4269）。
- 12M（A mid12 asap）：可点约 2.4–2.5s，load 6.5–7.7s；进局时 units_at_play 里 1x 多为 loading 或尚无，首精灵在 load 附近已是 2x，neither 约 220–240 帧（同样是游戏 load 前不画）。

## B_slow15_w15000_ranger_fixture：进局时 hat4/idle 1x 为何还是 loading
net 列是「相对第一个 anim 请求的秒」，不是页面秒。用产品 stats.arrive（页面 ms）对齐：hat4/idle.png 1x 到达页面 39420ms，play_t0=32903ms，即进局后 +6.5s 才到；hat4 JSON（ranger/hat4/ranger.json）本组用了 13.6s（与 index.html 下载同时），所以 hat 1x 开始得晚。不是重下（net 里每个图集只出现一次），也不是切图没完。load 时 hat4/idle 1x+2x 都已 ok，首帧 idle_2x。

## 卡死的两次运行（已作废、已重跑）
- `logs/stalled_B_w300_balanced_none/`：load 一直没触发，wall 571s，对局只采到 608 帧（25s）；页面在约 39.6s 起 rAF 有 15s 空档，之后 evaluate 被阻塞几分钟。orchard/stand.png 开始后一直没结束。旧 4e 的 `X_slow15_w300_balanced_none_run1_stall` 和程序2 4d 的 `X_slow15_w300_balanced_none_run1_stall` 现象相同（4d 也出现过）。原因**未核实**（不是 JS 死循环：页面最终能响应 evaluate；同一时段 4257/4258 预览服务曾被别处重启于 02:33:38，且本轮多次掉线需要重启）。重跑：`B_slow15_w300_balanced_none` 通过。
- `logs/stalled_RS15_local_balanced_fixture/`：同样卡死，rAF 停摆测试没执行（bg 为空），作废；重跑通过（stop 11573 → release 26583）。

## 全表（rt4e = 程序2 rt4d.py 副本：端口 4257、--site a4e、多记绘制当时 state 和产品计数；修正了 rt4d 产品计数差分恒 0 的 bug，骨骼 / 序列帧判定不变）
1x/2x 起止：相对 play_t0 的秒，由 CDP 网络时间 + stats.arrive 对齐。「4d同名组」为程序2 复测的 对局骨/精灵后回骨。DP20 = anim png 请求人为推迟 20s（本地），专测“图集没到不画、不回骨”；4d 同条件 1152 帧骨骼（检测器有效）。

| 组 | 模式 | 可点s | dcl s | load s | play_t0 ms | 对局帧 | 对局骨 | 绘制时playing骨 | 精灵后回骨 | neither帧 | 首精灵距进局ms | 首精灵page ms | 画布开始画主角page ms | 首精灵 | hide/lastFb | 进局时选中1x | 站立1x 起→止(相对play_t0 s) | 站立2x | walk1x | walk2x | selAbort | png中断 | pageerror | 4d同名组骨/回骨 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| B_slow15_w15000_balanced_fixture | B真实开屏 | 17.4 | 17.4 | 65.25 | 32828 | 3574 | 0 | 0 | 0 | 1920 | 32579 | 65407 | 65407 | balanced/hat4/idle.png | 0/0 | hat4/idle.png@1=ok,hat4/walk.png@1=ok | -14.7→-3.4 | +19.9→+40.0 | -14.7→-7.9 | +19.9→+28.9 | 0 | 0 | 0 | 0/0 |
| B_slow15_w15000_balanced_none | B真实开屏 | 17.36 | 17.41 | 59.76 | 32913 | 3565 | 0 | 0 | 0 | 1584 | 26907 | 59820 | 59820 | balanced/idle.png | 0/0 | idle.png@1=ok,walk.png@1=ok | -15.2→-4.8 | +15.8→+36.2 | -15.2→-11.3 | +15.8→+26.7 | 0 | 0 | 0 | 43/0 |
| B_slow15_w15000_ranger_fixture | B真实开屏 | 17.36 | 17.36 | 64.74 | 32903 | 3527 | 0 | 0 | 0 | 1859 | 32111 | 65014 | 65014 | ranger/hat4/idle_2x.png | 0/0 | walk.png@1=loading,idle.png@1=queued,hat4/idle.png@1=loading,hat4/walk.png@1=loading | -1.8→+6.5 | +6.5→+30.7 | -1.8→+3.4 | +11.4→+19.2 | 0 | 0 | 0 | 102/0 |
| B_slow15_w15000_ranger_none | B真实开屏 | 17.38 | 17.42 | 62.05 | 32808 | 3047 | 0 | 0 | 0 | 1736 | 29283 | 62091 | 62091 | ranger/stand.png | 0/0 | stand.png@1=ok,walk.png@1=ok | -14.9→-8.1 | +12.1→+29.7 | -14.9→-12.3 | +12.1→+18.8 | 0 | 0 | 0 | 59/0 |
| B_slow15_w300_balanced_fixture | B真实开屏 | 17.39 | 17.46 | 59.2 | 30634 | 3573 | 0 | 0 | 0 | 1686 | 28621 | 59255 | 59255 | balanced/hat4/idle_2x.png | 0/0 | idle.png@1=ok,walk.png@1=ok,hat4/idle.png@1=loading,hat4/walk.png@1=ok | -12.3→+0.1 | +0.1→+27.2 | -12.3→-4.8 | +8.0→+16.5 | 0 | 0 | 0 | 0/0 |
| B_slow15_w300_balanced_none | B真实开屏 | 17.4 | 17.4 | 59.79 | 29842 | 3567 | 0 | 0 | 0 | 1771 | 29990 | 59832 | 59832 | balanced/idle.png | 0/0 | idle.png@1=ok,walk.png@1=ok | -12.1→-1.7 | +19.0→+39.2 | -12.1→-8.2 | +19.0→+29.8 | 0 | 0 | 0 | 133/0 |
| B_slow15_w300_ranger_fixture | B真实开屏 | 17.35 | 17.35 | 59.36 | 29894 | 3591 | 0 | 0 | 0 | 1747 | 29515 | 59409 | 59409 | ranger/hat4/idle.png | 0/0 | idle.png@1=queued,hat4/idle.png@1=ok,hat4/walk.png@1=ok | -11.1→-0.5 | +22.7→+38.4 | -11.1→-4.6 | +22.7→+29.6 | 0 | 0 | 0 | 110/0 |
| B_slow15_w300_ranger_none | B真实开屏 | 17.38 | 17.38 | 62.23 | 30813 | 3575 | 0 | 0 | 0 | 1860 | 31458 | 62271 | 62271 | ranger/stand.png | 0/0 | stand.png@1=ok,walk.png@1=ok | -12.4→-5.5 | +14.1→+31.5 | -12.4→-8.3 | +14.1→+20.5 | 0 | 0 | 0 | 8/0 |
| C_mid12_asap_ranger_none | C load后 | 2.4 | 2.4 | 7.74 | 7883 | 1485 | 0 | 0 | 0 | 0 | 0 | 7883 | 7883 | ranger/stand.png | 0/0 | stand.png@1=ok,walk.png@1=loading | -4.6→-3.9 | -0.0→+2.0 | -0.0→+0.3 | +0.3→+1.8 | 0 | 0 | 0 | 0/0 |
| C_slow15_w300_ranger_none | C load后 | 17.36 | 17.41 | 54.67 | 55679 | 3596 | 0 | 0 | 0 | 0 | 0 | 55679 | 55679 | ranger/stand.png | 0/0 | stand.png@1=ok,walk.png@1=loading | -30.0→-23.5 | +1.7→+18.9 | -0.7→+1.7 | +15.9→+19.3 | 0 | 0 | 0 | 5/5 |
| DP20_local_ranger_fixture | A nosplash | 0.63 | 0.64 | 1.0 | 817 | 1776 | 0 | 0 | 0 | 1776 | None | None | None | None | 1780/0 | — | — | — | — | — | 0 | 0 | 0 |  |
| DP20_local_ranger_none | A nosplash | 0.72 | 0.73 | 1.11 | 884 | 1757 | 0 | 0 | 0 | 1156 | 20057 | 20941 | 20941 | ranger/stand.png | 1147/0 | stand.png@1=loading,walk.png@1=loading | +20.0→+20.0 | — | +20.0→+20.0 | — | 0 | 0 | 0 |  |
| DP20_local_ranger_none_SITE4d | A nosplash | 0.56 | 0.57 | 0.94 | 751 | 1756 | 1152 | 1152 | 0 | 8 | 20250 | 21001 | 21001 | ranger/stand.png | 0/0 | — | — | — | — | — | 0 | 0 | 0 |  |
| R2_B_slow15_w300_ranger_fixture | B真实开屏 | 17.32 | 17.36 | 61.67 | 29992 | 3568 | 0 | 0 | 0 | 1875 | 31730 | 61722 | 61722 | ranger/hat4/idle.png | 0/0 | walk.png@1=ok,idle.png@1=queued,hat4/idle.png@1=ok,hat4/walk.png@1=ok | -11.6→-0.5 | +22.6→+39.5 | -11.6→-5.1 | +22.6→+31.4 | 0 | 0 | 0 | 119/17 |
| RS15_local_balanced_fixture | A nosplash | 0.58 | 0.59 | 1.19 | 1756 | 911 | 0 | 0 | 0 | 1 | 0 | 1756 | 1756 | balanced/hat4/idle_2x.png | 0/0 | hat4/idle.png@1=ok,hat4/walk.png@1=ok | -1.1→-1.0 | -0.7→-0.7 | -1.1→-1.0 | -0.7→-0.7 | 0 | 0 | 0 | 6/6 |
| RS15_local_ranger_none | A nosplash | 0.53 | 0.53 | 0.57 | 1613 | 932 | 0 | 0 | 0 | 0 | 0 | 1613 | 1613 | ranger/stand_2x.png | 0/0 | stand.png@1=ok,walk.png@1=ok | -0.9→-0.9 | -0.6→-0.5 | -0.9→-0.9 | -0.6→-0.5 | 0 | 0 | 0 | 6/6 |
| RS15_mid12_ranger_none | A nosplash | 4.85 | 4.91 | 11.06 | 7078 | 1172 | 0 | 0 | 0 | 210 | 4013 | 11091 | 11091 | ranger/stand_2x.png | 0/0 | stand.png@1=ok,walk.png@1=ok | -1.9→-0.9 | +1.1→+2.5 | -1.9→-1.2 | +1.1→+1.5 | 0 | 0 | 0 | 9/9 |
| RS5_local_ranger_none | A nosplash | 0.56 | 0.57 | 0.61 | 1680 | 929 | 0 | 0 | 0 | 0 | 0 | 1680 | 1680 | ranger/stand_2x.png | 0/0 | stand.png@1=ok,walk.png@1=ok | -1.0→-0.9 | -0.7→-0.4 | -1.0→-0.9 | -0.7→-0.6 | 0 | 0 | 0 | 0/0 |
| mid12_asap_balanced_fixture | A nosplash | 2.39 | 2.42 | 6.72 | 2560 | 1476 | 0 | 0 | 0 | 240 | 4177 | 6737 | 6737 | balanced/hat4/idle_2x.png | 0/0 | — | +0.1→+1.3 | +1.3→+2.5 | +0.1→+0.7 | +1.3→+1.9 | 0 | 0 | 0 | 8/0 |
| mid12_asap_balanced_none | A nosplash | 3.18 | 3.18 | 8.2 | 3432 | 1393 | 0 | 0 | 0 | 223 | 4866 | 8298 | 8298 | balanced/idle_2x.png | 0/0 | idle.png@1=loading,walk.png@1=loading | -0.2→+1.1 | +1.1→+2.4 | -0.2→+0.3 | +1.1→+1.7 | 0 | 0 | 0 | 12/0 |
| mid12_asap_ranger_fixture | A nosplash | 2.35 | 2.38 | 6.76 | 2521 | 1488 | 0 | 0 | 0 | 243 | 4259 | 6780 | 6780 | ranger/hat4/idle_2x.png | 0/0 | — | +0.4→+1.5 | +1.5→+2.6 | +0.4→+1.3 | +1.5→+2.0 | 0 | 0 | 0 | 15/0 |
| mid12_asap_ranger_none | A nosplash | 2.39 | 2.39 | 6.59 | 2524 | 1486 | 0 | 0 | 0 | 233 | 4101 | 6625 | 6625 | ranger/stand_2x.png | 0/0 | — | +0.1→+1.0 | +1.0→+1.9 | +0.1→+0.7 | +1.0→+1.5 | 0 | 0 | 0 | 9/0 |
| slow15_w300_balanced_none | A nosplash | 17.41 | 17.41 | 59.82 | 29888 | 3587 | 0 | 0 | 0 | 1774 | 29968 | 59856 | 59856 | balanced/idle.png | 0/0 | idle.png@1=ok,walk.png@1=ok | -12.2→-1.8 | +18.8→+39.2 | -12.2→-8.3 | +18.8→+29.7 | 0 | 0 | 0 | 236/105 |
| slow15_w300_ranger_fixture | A nosplash | 17.4 | 17.39 | 61.67 | 29986 | 3591 | 0 | 0 | 0 | 1882 | 31728 | 61714 | 61714 | ranger/hat4/idle.png | 0/0 | walk.png@1=ok,idle.png@1=queued,hat4/idle.png@1=ok,hat4/walk.png@1=ok | -11.6→-0.5 | +22.6→+39.6 | -11.6→-5.0 | +22.6→+31.4 | 0 | 0 | 0 | 134/25 |

结论：所有组 playing 骨 0、绘制时 playing 骨 0、精灵后回骨 0，含 RS15（local ×2、mid12）恢复后；selAbort 0、png 中断 0、pageerror 0。

## 内存
mem_sel（选角页，方法同 mem_sel4d，`logs/mem_sel.txt`/`mem_sel.json`）：

| 场景 | 4d live/peak MB | 4e live/peak MB |
|---|---|---|
| 默认 | 37.0 / 47.2 | 37.0 / 47.1 |
| ranger | 38.4 / 48.2 | 38.4 / 47.6 |
| engineer | 39.2 / 50.5 | 39.2 / 50.5 |
| 全帽 ranger | 34.6 / 47.4 | 34.6 / 47.2 |
| fixture shopkeeper | 37.4 / 52.3 | 37.4 / 52.3 |

对局结束时（本轮 rt4e vs 程序2 4d 复测同名组；live 多数相同，个别 +0.8–3.8MB，峰值多数 +0–4MB；RS 组 local 峰值是选角页的 ~50MB）：
```
组 | 4e 结束时 live MB / peak MB | 4d(程序2复测) live / peak
B_slow15_w15000_balanced_fixture | 6.1 / 10.4 | 6.1 / 12.2
B_slow15_w15000_balanced_none | 6.7 / 13.2 | 5.7 / 10.9
B_slow15_w15000_ranger_fixture | 5.5 / 12.5 | 5.5 / 9.9
B_slow15_w15000_ranger_none | 4.8 / 12.4 | 4.8 / 11.9
B_slow15_w300_balanced_fixture | 6.1 / 14.0 | 6.1 / 12.2
B_slow15_w300_balanced_none | 6.7 / 13.2 | 6.7 / 11.4
B_slow15_w300_ranger_fixture | 5.5 / 10.8 | 5.5 / 9.9
B_slow15_w300_ranger_none | 4.8 / 12.4 | 4.8 / 11.9
C_mid12_asap_ranger_none | 5.8 / 22.0 | 4.8 / 20.0
C_slow15_w300_ranger_none | 5.8 / 15.8 | 5.0 / 11.8
DP20_local_ranger_fixture | 0.0 / 3.5 | —
DP20_local_ranger_none | 0.9 / 2.9 | —
DP20_local_ranger_none_SITE4d | 0.9 / 2.9 | —
R2_B_slow15_w300_ranger_fixture | 5.5 / 9.9 | 5.5 / 9.9
RS15_local_balanced_fixture | 6.1 / 47.2 | 7.3 / 48.4
RS15_local_ranger_none | 8.5 / 50.0 | 5.7 / 50.0
RS15_mid12_ranger_none | 4.8 / 16.0 | 4.8 / 13.2
RS5_local_ranger_none | 8.5 / 50.0 | 4.8 / 50.0
mid12_asap_balanced_fixture | 6.1 / 10.7 | 6.1 / 10.7
mid12_asap_balanced_none | 6.7 / 11.4 | 6.7 / 11.8
mid12_asap_ranger_fixture | 5.5 / 10.8 | 5.5 / 9.9
mid12_asap_ranger_none | 4.8 / 8.9 | 4.8 / 8.9
slow15_w300_balanced_none | 6.7 / 13.2 | 2.9 / 11.5
slow15_w300_ranger_fixture | 5.5 / 9.9 | 5.5 / 10.0
```

## 其它自测
- regress 13 组（ROOT http://127.0.0.1:4257/a4e，`logs/regress4e.txt`）：95 OK，1 FAIL = vfx1_smoke（等 500ms 后烟已散）。单项 A/B 各 5 次（`logs/vfx1_ab4e.txt`）：a4e 失败 2/5，a4d 2/5，bossbase 1/5 → 是已知时序 flake（titlefx_build/PROGRESS.md、animfw3 README3 有同样记录），4e 与 4d 相同；未改 vfx。
- selftest4e（`logs/selftest4e.txt`、`selftest4e_part2.txt`、`selftest4e_*.json`）：各组 pageerror 0、console.error 0；coop 快照 29 键，keys/types/prow_sigs 与基座一致；sizes 5 档 errs 0；fps 与基座同（≈60）。memcoop/titlefps 第一次因预览服务掉线中断，重启后重跑完成。
- 尸体 / 灵魂：本矩阵都是单机，未出现；联机里灵魂（REV 内非尸体调用）仍走原版骨骼、发生在 playing 中，本轮未改（4d 同），**需要定夺**。结算页尸体不在 playing，未改。

## 未核实
- 真机 / 微信。
- 程序2 4261 服务是否压缩 index.html。
- 两次卡死的根因。
