# GODOTFX：用 Godot 重做大特效序列帧（第 1 个：通用爆炸）

2026-12-02（北京时间），**未部署**。没碰线上、自有服务器、Cloudflare 和 secrets。基线是线上的 release_vfx2（59b6401c）。

## 1. 盘点：游戏里的爆炸和技能类特效（以 release_vfx2 代码为准）

| # | 特效 | 触发 | 现在怎么画 | 问题 |
|---|---|---|---|---|
| A | **通用爆炸 `spawnExplosion`**（11.8 层） | 火箭溅射（r 96+）、自爆怪自爆（112）、爆破帽技能和地雷（105）、连锁爆炸（64，每帧最多 6 个）、精英和 Boss 死亡（95/145）、叶川之怒秒杀时每只怪一个（88/160） | 12 帧 Krita 手绘 `exp_f0–11`，220px，画成 r×2.25×(0.95–1.32)，随机转 ±0.35 | 覆盖最广（6 个来源）。220px 在 DPR2 下要放大约 2.5 倍，发糊；火光只到第 6 帧（约前 50%）；所有大小用同一套 |
| B | **叶川之怒**（11.75 层，全屏大招） | 8 块能量石送回祭坛 | 16 帧 256px 旋涡 `wrath_f`，画到 300→1680px，加 lighter 光晕和 2 个程序圆环 | 256px 放大 6.5 倍（DPR2 是 13 倍），最糊；它是全游戏最大的技能演出 |
| C | 精英和 Boss 死亡附加（VFX2） | 精英和 Boss 死亡 | A 的爆炸上再叠程序画的白闪、冲击环、星火和灰烟 | 程序拼的，可以换成一套专门的序列帧 |
| D | 技能冲击环（rings，20 多处） | 爆破冲刺、暴徒震地 90、治疗怪 170、Boss 出场 260、宝箱 110、秒杀 1100 等 | 程序画的单色描边圆 | 太素。做一套可着色的卡通冲击波序列帧，能一次升级 20 多处 |
| E | 近战斩击 / 自爆怪死亡 | 近战武器 / 自爆怪 | 单张 128px `slash_arc` 加描边弧；自爆怪是程序圆环加粒子 | 没有动画帧 |

**推荐顺序（按收益）：A 通用爆炸 → B 叶川之怒 → D 冲击环 → C 精英死亡 → E 斩击。**
这次做的是 A。

## 2. 做法（Godot 4.4.1，xvfb + OpenGL 兼容模式）

- 工程在 `design/vfx_godot_explosion/godot_project/`（工作副本在 `/workspace/share/godot_fx_explosion/`）。
  - 渲染：`godot_tools/render.sh`
  - 出图集：`godot_tools/make_sheets.py`
- 分 5 层，每层一个 SubViewport，平涂加简单阴影：后烟环、冲击环、火球（含火舌和点火爆星）、前烟、火星和碎块。
- 合成时每层套 `outline.gdshader`：对 alpha 做 24 方向膨胀，加深色粗描边（火和烟 9px、环和火星 5px，按 1024 母版算），线宽带一点噪声抖动。
- 每个形状都是时间 t 的解析函数，火星和碎块用"初速 + 指数阻尼 + 伪高度"的解析式粒子，结果逐帧可复现。
- 先渲染 1024² 透明母版，再用 Lanczos 缩成 @2x（512/帧）和 @1x（256/帧）。
- 时间轴（16 帧 / 0.82s）：
  - 0–2 帧：点火爆星和冲击环
  - 2–8 帧：饱满火球（白芯 → 黄 → 橙 → 红边）加火舌
  - 5–12 帧：烟环包住火，火球碎开
  - 12–15 帧：小烟团散掉
- 火光一直持续到第 12 帧，解决了 Blender 版"火光太短"的问题。

## 3. 文件
| 路径 | 说明 |
|---|---|
| `release_godotfx/` | 副本 build（release_vfx2 + 补丁 + `vfx_godot/` 4 张图集） |
| `release_godotfx/index.html` | **md5 e930fb2fd4c3f7538f705ecef0171b14** |
| `tools/apply_godotfx.py` | 补丁脚本，md5 0caec327b162ef9cc244a647c4bd9ea8。只接受 59b6401c；2 个锚点，各命中 1 次 |
| `tools/godotfx_src/gfx1.js` | GFX1 模块，md5 2c1083b0ecf91e3400ccda7a320e8c81 |
| `design/vfx_godot_explosion/sheets/exp_godot_sheet{,@2x}.{webp,png}` + `.json` | 4×4 图集：@1x 1024²（webp 219KB）、@2x 2048²（webp 472KB）。JSON 里有锚点、缩放和每帧包围盒 |
| `design/vfx_godot_explosion/frames/` | 单帧透明 PNG（@1x / @2x 各 16 张） |
| `gaps/godotfx/video/godotfx_compare.mp4` | 修前修后对比，1080×612，29 秒，9.7MB |
| `gaps/godotfx/shots/contact_sheet.png` | 修前 12 帧 vs 修后 16 帧（地面色底和深色底） |
| `gaps/godotfx/shots/before_*.png` / `after_*.png` | 修前和修后截图（单个火箭爆炸特写、火箭打怪） |
| `gaps/godotfx/logs/` | perf_table.md、perf_ab/、coop_*、solo_*、panelfit_*、fallback.json、capture.log |
| `gaps/godotfx/tools/` | 测试工具：由 vfx2 工具改，端口改成 4281 / 4294 / 4295，避免和别人冲突 |

**锚点和缩放**
- 锚点在 @1x 的 (128,133)，就是爆炸原点（伤害圆心）。
- 屏上帧边长 = 半径 r × 2.6 CSS px。火球峰值半径约 0.8r，烟外沿约 1.25r。
- 播放按时间驱动：`frame = min(15, floor(p×16))`。p > 0.88 后整体淡出。
- 旋转沿用原来的 `ex.rot`。

**重放**
- `python3 tools/apply_godotfx.py --check-only`
- `python3 tools/apply_godotfx.py --out /tmp/x`，再 `diff -rq` 对比，结果完全一致。

## 4. 接入（只改绘制）
- 改了两处：在 spawnExplosion 前插入 GFX1 模块；11.8 层每个爆炸先调 `GFX1.draw(ctx, ex)`，画了就 `continue`，否则走原 12 帧。
- 以下都不变：`game.explosions` 的生成、寿命（0.56/0.82s）、上限（FX_CAPS.explosions 高 8 / 低 4）、`Math.random` 消耗（`rand` 仍在 spawnExplosion 里）、快照字段和协议。
- 加载：开页 1.2s 后加载当前档位的图集，webp 失败再试 png。解码后按帧切成只含包围盒的小画布。
  - 无头 SwiftShader 实测：直接从 2048² 大图 drawImage，render 每帧多 20ms；切成小画布后和原版持平。
- 档位跟「特效：高/低」（读 `VFX2.quality`）：
  - 高档且 DPR ≥ 1.5 用 @2x，其余用 @1x。
  - 切档后新图加载好才换，旧图释放。
- 回退：还没加载好、webp 和 png 都失败、`?gfx=0` → 原 12 帧。`?gfxsplit=0` 关掉切小画布（测试用）。

## 5. 自测（本机无头 Chrome + SwiftShader，没在真机和微信上测）
| 尺寸 | 场景 | 版本 | fps（3 次） | 平均 | >20ms 帧 | render ms | 爆炸峰值 | 序列帧 | JS 异常 |
|---|---|---|---|---|---|---|---|---|---|
| desktop | boom4 | gfx | 52.5 / 51.5 / 53.4 | 52.5 | 18% | 1.87 | 8 | 1x | 0 |
| desktop | boom4 | gfxlow | 61.0 / 61.0 / 61.5 | 61.2 | 1% | 1.60 | 4 | 1x | 0 |
| desktop | boom4 | vfx2 | 51.9 / 50.7 / 52.8 | 51.8 | 19% | 1.83 | 8 | — | 0 |
| mobile | boom4 | gfx | 37.3 / 38.6 / 37.1 | 37.7 | 65% | 1.82 | 8 | 2x | 0 |
| mobile | boom4 | gfxlow | 46.5 / 47.8 / 49.2 | 47.8 | 30% | 1.49 | 4 | 1x | 0 |
| mobile | boom4 | vfx2 | 36.7 / 39.2 / 37.6 | 37.8 | 64% | 1.76 | 8 | — | 0 |
| mobile | worst4 | gfx | 33.7 / 32.8 / 33.3 | 33.3 | 85% | 1.60 | 5 | 2x | 0 |
| mobile | worst4 | gfxlow | 34.2 / 34.4 / 35.7 | 34.8 | 79% | 1.38 | 4 | 1x | 0 |
| mobile | worst4 | vfx2 | 31.7 / 33.1 / 32.9 | 32.6 | 85% | 1.64 | 5 | — | 0 |
| mobile_dpr1 | boom4 | gfx | 61.1 / 61.2 / 61.4 | 61.2 | 0% | 1.67 | 8 | 1x | 0 |
| mobile_dpr1 | boom4 | gfxlow | 61.0 / 60.9 / 61.0 | 61.0 | 0% | 1.43 | 4 | 1x | 0 |
| mobile_dpr1 | boom4 | vfx2 | 61.5 / 61.3 / 60.8 | 61.2 | 0% | 1.71 | 8 | — | 0 |

- 场景说明：
  - boom4：4 人每人 6 把 T4 火箭筒，爆炸常年顶满上限（高档 8、低档 4），这是爆炸最重的场景。
  - worst4：程序2 的 4 人全冲锋枪场景。
  - 每组 3 次。mobile 是 390×844 DPR3（游戏内封顶 2）。
- **手机 DPR2 最重场景**：
  - boom4：修前 37.8，修后高档 37.7（−0.1），低档 47.8。
  - worst4：修前 32.6，修后高档 33.3，低档 34.8。
  - 都在 1fps 以内或更好。render 均值 1.76 → 1.82ms。
- **4 人联机**（logs/coop_rel_vfx2.json / coop_rel_gfx.json，DPR1 → @1x）：
  - 3 个客机都在画序列帧：阶段 A 各约 1720 次，B 各约 2840 次，fallback 0。
  - 客机爆炸峰值 5 和 4，和修前一样。
  - 快照 22 个顶层键、各字段结构和修前完全一致。
  - JS 异常 0：每页只有 1 条 /api/lb/profile 404，修前同样有。
- **录像**（logs/capture.log）：所有段 0 JS 异常，fallback 0。
- 后台补测结果（14:55 北京时间整理）：
  - 联机 DPR2（logs/coop_rel_gfx_dpr2.*）：房主 + 3 客机都用 @2x，A/B 两阶段 drawn 1589–3087、fallback 0；快照 22 个顶层键不变；异常只有 /api/lb/profile 404。
  - 单人 20 波（logs/solo_rel_gfx.*，手机 390×844 DPR2）：打通 20 波到胜利结算；3 条 console.error 均为 /api/lb/profile 404（线上接口，本机没有），0 个 JS 异常。
  - 回退检查（logs/fallback.*）：正常 @2x、fallback 0；运行中切低档 → @1x 且旧 @2x 释放，切回 → @2x；?gfx=0 → drawn 0 走原 12 帧；素材全 404 → fails 2、走原 12 帧，0 JS 异常。
  - 五尺寸 panelfit：第一次跑时脚本路径错（gaps/godotfx/tools 下没有 roomcap_common），已改用 tools/panelfit_check.py 在 GODOTFX2 自测链最后补跑，结果见 logs/panelfit_rel_gfx.log。

## 6. 已知问题
1. **客机上看不到火箭溅射和自爆怪的爆炸**：这是线上原有的问题，不是这次改出来的。
   - 客机只在精英/Boss 死亡、爆破帽（cx 字段）时播爆炸。
   - 这次没改协议，所以没修。要修得在快照里加可选字段，可以另开一项。
2. 风格差别：修后的后期烟是深灰色、描粗边的圆团，修前是浅灰色手绘卷烟。如果想要浅一点，改 layer.gd 里的 SM_* 三个颜色重渲染就行，大约 1 分钟。
3. 修后比修前大约大 15%，火球约等于伤害圈的 0.8 倍。如果嫌挡怪，可以把 `GFX1.O.worldMul` 从 2.6 调小，不用重画。
4. 所有大小共用一套 16 帧，Boss 145 和叶川之怒 160 时 @2x 会放大约 1.5 倍，略软。
5. 性能数据来自 SwiftShader 软件渲染，±1–2fps 是噪声。没在真机和微信上测过。
6. 慢放段用的是固定步长录制，0.15 倍时同一帧会重复几次（rAF 间隔），不是卡顿。
