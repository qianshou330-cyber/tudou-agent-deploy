# animfw4e + titlefx 合并版（release_animfw4e_titlefx）

## md5
- release_animfw4e_titlefx/index.html：`8e3f387f1ea24cc2efdf98eabfe516d1`
- tools/apply_titlefx_on_animfw4e.py：`239166995e805fb84dd9316fb5849971`
- 复用（只读，未改）：tools/titlefx_src/intro.js `c872ae06…`、wave.js `6e2854e7…`；tools/apply_titlefx.py `d68bfcf4…` 未动
- titlefx 资源：26 个文件，目录整体 md5（find|sort|md5sum|md5sum）`518a5e04751f11322bad0b757d017755`，与 release_titlefx_boss/titlefx 完全相同；titlefx.json `8fa959ae0eea4592118d679fc70c632c`
- anim/index.json：`100591cbeb1d8ada6b6e53a86b3d9f5e`（= release_animfw4e 的）
- 基线：release_animfw4e `bb276bb7881b8968ae45808e1a57fd04`；release_titlefx_boss `089a8d15e4022396fba66ac78f5a5067`；线上 release_bossanim_live `85088e2b0e0934d459bcfe6e2ad58a65`（三者均未改动）

## 构建
`cd /workspace/share/uploaded_game && python3 tools/apply_titlefx_on_animfw4e.py --base release_animfw4e --out release_animfw4e_titlefx`
基线白名单只有 bb276bb7；4 个锚点（与 apply_titlefx.py 的 A1–A4 相同）各命中 1 次；--help 不构建；--out 已存在拒绝；基线是 85088e2b 也拒绝（已试）。不写 .titlefx_build 标记（否则与线上多一个文件）。

## diff 结果（logs/diff_checks.txt）
1. 去掉 TITLEFX 段（逆向 A1–A4）后 index.html 与 bb276bb7 **逐字节一致**。
2. 去掉 ANIMFW 段后：把合并版里的 animfw4e 模块（tools/animfw4e_src/animfw.js，恰出现 1 次）换回 v1 模块（tools/animfw_src/animfw.js）后与 089a8d15 **逐字节一致**；另直接剔除两边的 `const ANIMFW` 模块段，剩余文本也逐字节一致。
3. 与 85088e2b 比目录差异：index.html、anim/（4e 的序列帧与 index.json）、titlefx/，没有别的；与 release_animfw4e 比只多 titlefx/ 和 index.html。
4. 计数：HERO_ANCHORS 1、rigDrawHero hook(`ANIMFW.on && ANIMFW.draw`) 1、`const ANIMFW =` 1、BOSSANIM.onClientSnap(data)（客机预测）1；[VFX] 51=线上、[BOSSANIM] 11=线上；[HITFX] 22 vs 线上 21：多出的 1 处是 titlefx wave.js 第 38 行注释里的 "[HITFX]" 字样，089a8d15 也是 22，不是代码改动。联机 snapshot 键：未改任何联机/快照代码（两段拼接都不碰），未单独重跑 29 键脚本（见未核实）。

## 测试（全部 4257，site a4t，/tmp/potato_browser.lock）
regress（regress_copy4t.py = regress_copy4e 仅改 ROOT）：**fails=0**，96 项 OK（logs/regress4t.txt）。4e 当时 vfx1_smoke 的已知 flake 这次没出现。

rt4e（rt4t.py=rt4e 副本只加 a4t；frames.json 同目录）：
| 组 | 可点 s | load s | play 帧 | 骨骼帧 / rigAtDrawPlaying | 首个序列帧 ms | pageerror | selAbort/png abort |
|---|---|---|---|---|---|---|---|
| a4t local w600 ranger_none | 0.66 | 1.4 | 1167 | 0 / 0 | 0 (ranger/stand_2x.png) | 0 | 0/0 |
| 4e 对照 local w600 ranger_none | 0.56 | 1.16 | 1176 | 0 / 0 | 0 (ranger/stand_2x.png) | 0 | 0/0 |
| a4t B slow15 w300 ranger_none | 17.41 | 62.35 | 3583 | 0 / 0 | 31286 (ranger/stand.png) | 0 | 0/0 |
| a4t B slow15 w300 ranger_fixture | 17.46 | 59.78 | 3425 | 0 / 0 | 29840 (ranger/hat4/idle.png) | 0 | 0/0 |

- 4e 同组（animfw4e_build/logs/m）：B_w300_ranger_none 可点 17.38/load 62.23/首帧 31458；ranger_fixture 17.35/59.36/29515；骨骼 0，pageerror 0。合并版 17.41/62.35/31286 与 17.46/59.78/29840，差别在噪声内。可点时间只是本机压缩服务数字，不作为口径。
- ranger_fixture 这一轮 wall 292s、play 阶段中间有一次 13.4s 的 rAF 停顿（87.6s 处），但 load_event 正常、首帧正常、停顿前后骨骼都是 0，不属于 load_event_s=0 的 stalled，未重跑；如要严格再跑可重跑。
- 标题页 titlefx 画 bgHero/rig 与 playing 无关，只按 state==playing 计。

标题页/波次转场冒烟（intro5_t.py、wave_probe_t.py，390x844 等 6 个尺寸）：
- 开场动画 6 尺寸全 ok：fail 0，播完后标题页元素位置与线上 85088e2b 完全一致，点击跳过正常且停在标题页，errors 空（logs/intro5_t.json）。
- 波次转场 390x844：第 1/3/10 波 shown 1/3/5，fails 0，err null，res 2x，console.error+pageerror 为空（logs/wave_390.txt）。

## 截图
- shots/intro5/intro_390x844_2.6.png（标题页开场 titlefx）、after_intro_390x844.png（播完后的标题页）
- shots/wave_390x844/w1_0.6.png（第 1 波转场横幅 + 开局 Godot 主角）、w2_0.3.png（第 3 波转场）、w10_0.3.png（Boss 波）

## after 复位
after → release_lbsrv，4257/4258 的 /after/ 都是 a46b282b。a4t 别名保留在 lbsrv_build/_server/site/a4t（仅 4257/4258 预览，未部署）。

## 未核实
- 联机 29 键 snapshot 未重跑脚本，仅靠“代码未动 + 两条逐字节比对”推断。
- 未跑 selftest 全套、未跑 40 局平衡、未测真机；实际 splash 流程只在 B 组里走过（开场动画会让 splash 最多多等 1.2s 的 __TFX_HOLD，未单独量化对可点时间的影响，B 组数字与 4e 同量级）。
- fixture 组中的 13s 停顿原因未查。
