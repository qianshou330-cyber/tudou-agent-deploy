# animfw4e + titlefx2（修跳过穿透）release_animfw4e_titlefx2

## md5
- release_animfw4e_titlefx2/index.html：`3f05d9cca10267349236b0c2c571cc22`
- tools/apply_titlefx2_on_animfw4e.py：`1c854bff0b3a174e08a445e6f2c795aa`
- tools/titlefx2_src/intro.js：`679eaf5b51cfb4a2fc9909b6fb7dd2b9`（从 titlefx_src 复制后只改了跳过/淡出事件）
- tools/titlefx2_src/wave.js：`6e2854e7e35db372449df0e77d2ae5b9`（与 titlefx_src/wave.js 逐字节相同，未改）
- titlefx 资源目录整体 md5（find|sort|md5sum|md5sum）：`518a5e04751f11322bad0b757d017755`，与 release_titlefx_boss/titlefx 相同
- 未改动的基线：release_animfw4e_titlefx `8e3f387f1ea24cc2efdf98eabfe516d1`；release_animfw4e `bb276bb7881b8968ae45808e1a57fd04`；release_titlefx_boss `089a8d15e4022396fba66ac78f5a5067`；release_bossanim_live `85088e2b0e0934d459bcfe6e2ad58a65`。tools/titlefx_src 与现有 apply 脚本均未改。

## 构建
```
cd /workspace/share/uploaded_game && python3 tools/apply_titlefx2_on_animfw4e.py --base release_animfw4e --out release_animfw4e_titlefx2
```
基线白名单只认 bb276bb7；A1–A4 锚点各命中 1 次；`--help` 不构建；`--out` 已存在拒绝。不写标记文件。

## 修法（选了哪一种）
根因：跳过时 `finish()` 立刻把遮罩 `pointerEvents` 设成 `none`，随后的 `touchend` 和合成 `click` 打到正下方的标题页声音按钮 `#paTitleSoundBtn`。鼠标点 / 点中间 / Esc 不会，因为没有这笔残留的触屏合成 click。

采用「两边都做」的稳妥组合（不只 preventDefault，也不只延迟拆遮罩）：
1. 遮罩上对 pointerdown / pointerup / touchstart / touchend / mousedown / mouseup / click 一律 `preventDefault + stopPropagation`（pointerdown 才触发 skip）。
2. `finish()` **不再立刻** `pointerEvents=none`，淡出期间遮罩继续接收事件。
3. 同时在 document 捕获层再吃一轮 leftover 事件（有的环境事件目标已不在 root 上）。
4. 若淡出结束时手指还按着，等到抬手后再拆遮罩，并多留 50ms 吃合成 click；遮罩移除后立刻卸掉 document 监听，不挡标题页按钮。

ANIMFW 未改。wave.js 未改。

## diff 结论
- 去掉 TITLEFX 段后 index.html 与 bb276bb7 **逐字节一致**。
- 把新 intro.js 换回旧 intro.js 后，index.html 与 8e3f387f **逐字节一致**。
- 与 85088e2b 比目录只差 index.html、anim/、titlefx/。
- 计数：HERO_ANCHORS / rigDrawHero hook / `const ANIMFW =` / `BOSSANIM.onClientSnap(data)` 各 1；[VFX] 51、[BOSSANIM] 11 同线上；[HITFX] 22 vs 线上 21（多出的 1 处是 wave.js 注释里的字样，089a8d15 / 8e3f387f 同样是 22）。
- 源码 diff 见 logs/intro.js.diff：只动 intro.js 的事件监听和 finish()；wave.js 无 diff。

## 波次横幅 / 自然播完
- 波次横幅只画在 `#gameCanvas` 上，没有 DOM 遮罩，不存在「拆遮罩后残留 click」这类穿透。390x844 在横幅期间用 CDP 点横幅区域 (195,230)：命中 `gameCanvas`，未弹出声音设置，未暂停，overlay 为空。
- 自然播完刚开始淡出时（opacity 仍约 0.98、遮罩还在）用 CDP 点跳过按钮位置：不弹声音设置。播完后再点屏幕中间：不弹。然后再点声音按钮：正常弹出。

## 测试（4257，site a4t / a4t2，/tmp/potato_browser.lock；webdriver 用 init 脚本设为 false）
跳过穿透（390x844 DPR2，CDP `Input.dispatchTouchEvent`，每次新页面）：
| 站点 | 点跳过 5 次弹出声音设置 | pageerror |
|---|---|---|
| a4t（8e3f387f 对照） | **5/5 弹出**（测试有效） | 0 |
| a4t2（本修复） | **0/5** | 0 |

跳过后按钮：声音按钮可弹出设置并关掉；开始按钮可进对局。

regress（regress_copy4t2.py，ROOT=a4t2）：**fails=0**，96 项 OK（logs/regress4t2.txt）。

rt4e local w600 ranger_none（默认 webdriver=true，开场按规则不播，这是原行为；可点 0.53s，不是程序2 在 --real-user 下看到的晚 3.6s，未改开场逻辑）：
play 1158 帧，骨骼帧 / rigAtDrawPlaying = 0 / 0，首个序列帧 ranger/stand_2x.png，pageerror 0，selAbort/png abort 0。与 4e / 8e3f387f 同组同为骨骼 0。

第一次跑 regress / rt4e 时 4257 出现过 `net::ERR_EMPTY_RESPONSE`（4258 wrangler 已不在听），用 `lbsrv_build/_server/restart.sh` 恢复 4257/4258 后重跑通过。未碰 4261–4269。

## 截图
均在 `animfw4e_titlefx2_build/shots/skip_touch/`：
- a4t2_skip1_before.png（修复版跳过前）
- a4t2_skip1_after.png（修复版跳过后，标题页，无声音设置）
- a4t_skip1_after.png（对照 8e3f387f 跳过后弹出声音设置）
- a4t2_post_sound_opened.png（跳过后主动点声音按钮，正常弹出）
- a4t2_natural_after_fade_tap.png（自然播完淡出时点跳过位置，未弹出）

## after
after → release_lbsrv；4257 / 4258 的 /after/ 都是 a46b282b。别名 a4t2 留在预览站点目录。未部署，未交程序2。

## 未核实
- 真机 / 微信内置浏览器未测（自测是 headless Chrome + CDP touch）。
- 未跑 40 局平衡，未跑 selftest 全套。
- 联机 29 键 snapshot 未重跑脚本（本修复只动 titlefx 开场事件，不碰快照代码）。
