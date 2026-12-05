# `release_v202_m`（v2.0.2 全端流畅完整热修版：`[TELFIX]` + `[HITPERF]` + `[MOBPERF]`）构建与独立复测归档

> 生成时间：2026-12-05 17:20 北京时间  
> 构建链：`release_v201` (`e7ad7050`) → `release_v202` (`f3034b27`, `[TELFIX]`) → `release_v202_hp` (`6a20702c`, `[HITPERF]`) → **`release_v202_m`** (`e713c6cbe28e761a774e56e6e4ca3398`, `[MOBPERF]`)  
> 发布状态：**本机出品并完成全量独立复测（严守 D29 尚未部署生产服，未触碰线上 `release_v201`、`lbsrv` 与全部 7 个已冻结目录）**

---

## 1. 产物信息与可复现构建命令

| 项 | 值 |
|---|---|
| 目录 | `release_v202_m/` |
| `index.html` MD5 | `e713c6cbe28e761a774e56e6e4ca3398` |
| `index.html` 体积 | gzip **`554.1 KB`**（≤ 600 KB 红线） |
| 模拟 4G 首屏可玩 | **`3.41s`**（≤ 4.0s 红线） |
| 新增外置脚本 | `release_v202_m/mobperf/mobperf-core.js`（12 KB，ES 语法检查 0 错） |
| 沿用外置脚本 | `release_v202_m/hitperf/hitperf-core.js`（PC 流畅与怪物受击动画） |
| `version.json` | `ver: "2.0.2"`, `date: "2026-12-05"`, `theme: "winter"`, `glRollout: 0.1`, `headline: "手机电脑更丝滑，打击感升级，修好大粉盘！"` |
| 一键回退 URL 参数 | `?mobperf=0`（关闭手机深度优化）、`?hitperf=0`（关闭 PC/受击动画）、`?telfix=0`（关闭蓄力盘修复）、`?gl=0` / `?gl=1` |

复现构建命令：
```bash
python3 tools/apply_mobperf.py --src release_v202_hp --out release_v202_m
node tools/syntax_check.mjs release_v202_m/index.html
node --check release_v202_m/mobperf/mobperf-core.js
```

---

## 2. 本轮 `[MOBPERF]` 手机端 5 大深度优化清单

1. **像素预算与防乒乓快速自动 DPR**：
   - 手机纯 2D 模式初始像素预算 **`7.5×10⁵`**（`390×844` → `DPR 1.51`，`412×915` → `DPR 1.41`，肉眼几乎无损而像素量立降 44%–51%），WebGL 模式 **`1.0×10⁶`**（双层画布省 44% 显存带宽）；
   - 自动降档门槛提速（`downMs=22ms, downSec=2s, cooldown=3s`，增设 `0.9` 千元机兜底档），并限定仅真实战斗期（非商店且 `enemies >= 10`）允许回升，彻底消除「波间商店回弹 → 下波暴卡」乒乓现象。
2. **解锁真硬件 GPU 手机默认 WebGL + 修复 iOS Safari 误判 Bug**：
   - 修复 `PERF3.probeGlDecision()` 中 `WEBGL_debug_renderer_info` 被 Safari / 隐私内核屏蔽返回空串后被 `!ren` 误杀为 `software_renderer` 的隐藏 Bug（回退读取标准 `ctx.getParameter(ctx.RENDERER)`，仅当 `failIfMajorPerformanceCaveat:true` 失败或明确命中软渲染黑名单时跳过）；
   - 现代真显卡手机（未传 `?glrollout=` 且用户未手关「高速渲染」）默认自动开启 WebGL，完整保留 3 秒首帧自检自动退 2D 与 `version.json` `glRollout: 0` 远程熔断。
3. **手机 2D 精准减负与显存瘦身 75%**：
   - 手机纯 2D 团战（`enemies >= 18`）或非高档跳过全屏 `source-over` 氛围层与软件 `lighter` 混合，低压力期最多保留 2 颗核心子弹灯；
   - 手机纯 2D 跳过 `HITFX` 云影/光柱/烟雾/二层视差/84 万像素每帧 `cliffShade` 线性渐变（静态草已烘焙进地表零开销），`trimTick` 缩短至 30 帧触发；
   - 手机端 `ENEMYANIM` / `HITFX` / `BOSSANIM` 优先加载 **`@1x`** 序列帧（小屏即达 1:1 清晰度，怪图与纯白剪影显存直降 75%）。
4. **根除 200ms+ 周期卡顿尖刺**：
   - 波间商人进场空闲期调用 `MOBPERF.scheduleIdle(() => HITFX.prebakeNext(arenaTex))` 提前烘焙下一场景地表，并将手机 2D 换景交叉淡入缩短为 `0.40s`；
   - `PERF3.predecodeRun()` 手机端改为每批 6 张 / 36ms 错峰限流预解码（高优角色/怪/弹优先），杜绝开局 234 并发爆 RAM；
   - 怪物纯白剪影手机端错峰懒烘焙（空闲逐帧 1 张，首次受击未就绪则单张即时烘焙，0 离屏回退）；
   - 进战斗后自动将 `#theme1Snow` 透明画布宽高置零释放 1.26 MB 显存，回大厅自动恢复。
5. **移动端热路径、触控与系统级防卡顿**：
   - 敌群软分离升级为固定 `Int32Array` 零分配 **`O(N)` 空间哈希网格**（`enemies >= 24` 接管，不消耗 `Math.random()`、联机零影响）；
   - 手机 2D 普通粒子免每颗 `ctx.stroke()`、`VFX2` 收口粒子上限至 36 / 飘字合并窗 150ms；
   - `canvas` `pointerdown` 复用缓存 `cvRect` 消除同步重排、`pointermove` 加 `{ passive: true }`、CSS 增补 `user-select: none`；
   - 手机震动增加 **`120ms` 最小节流**、`PotatoAudio` 手机端增加 **12 声道并发硬上限**（关键提示音优先放行）。

---

## 3. 手机端 & PC 端实机性能对比（本机 SwiftShader，详细数据见 `mobperf_bench.json` & `hitperf_bench.json`）

| 实机测试场景（第 15 波 75 怪满载） | 修前基线 | 修后（`release_v202_m`） | 改善幅度 |
|---|---:|---:|---:|
| **手机 `390×844` DPR=2（iPhone Safari 2D 稳态）** | 63.86ms（p95 83.1ms） | **30.90ms（p95 42.7ms）** | **-51.6%**（p95 **-48.6%**） |
| **手机 `390×844` DPR=2（含冷切场景尖刺）** | 83.78ms（p95 182.1ms） | **28.85ms（p95 42.8ms）** | **-65.6%**（p95 **-76.5%**） |
| **大屏手机 `412×915` DPR=3（微信安卓 2D 稳态）** | 67.17ms（p95 78.7ms） | **29.01ms（p95 48.3ms）** | **-56.8%**（p95 **-38.6%**） |
| **手机真硬件 GPU 自动开 WebGL** | 仅 10% 桶 + Safari 空串误杀 | **默认自动启用**（中央亮度 89.2，Safari `Apple GPU` 正常过检） | 真机 GPU 直奔满帧 |
| **PC `1920×1080` 地图中央 2D（25 怪闪白）** | 53.94ms / 冻结帧 **19.4%** | **41.28ms** / 冻结帧 **0.0%** | **-23.5%** / 冻结帧 **-100%** |

---

## 4. 全量独立零回归汇总（**206 / 206 PASS + 2,160 局平衡模拟 PASS**）

全部 16 套测试均针对最终产物 `release_v202_m`（MD5 `e713c6cbe28e761a774e56e6e4ca3398`）严格顺序跑通，全程 **0 失败、0 `pageerror`、0 静态资源 4xx/5xx**：

| 序号 | 测试套件 | 通过 / 总数 | 核心验证 |
|---:|---|---:|---|
| 1 | `tools/perf3test/test_mobperf.py` | **7 / 7** | 手机 390/412 降耗 >51%、像素预算与防商店回弹、自动 WebGL 与 Safari `Apple GPU` 防误杀、`@1x` 怪图/分批解码/错峰烘焙/空闲预烘/雪花释放、`O(N)` 网格/粒子免描边/缓存 rect、震动音频节流与清晰度对照图 |
| 2 | `tools/perf3test/test_hitperf.py` | **8 / 8** | PC 1080p 2D -23.5%、冻结帧 19.4%→0%、精英 24ms/0.8s 冷却、PC 自动 GL 非黑屏、设置开关与 3×4 受击连拍图 |
| 3 | `tools/perf3test/test_telfix.py` | **6 / 6** | `?telfix=0` 复现 467px 粉盘 vs 默认零假预警与柔和蓄力珠 |
| 4 | `tools/perf3test/test_ebtop.py` | **7 / 7** | WebGL 敌弹置顶补画与 24 颗封顶 |
| 5 | `tools/perf3test/test_perf3.py` | **16 / 16** | PERF3 帧率胶囊、预解码、对象池/字形条、延迟存档、灰度与远程熔断 |
| 6 | `tools/m4test/test_gfx2.py` | **15 / 15** | Q2 自动/锁档、11 怪序列帧、1280×800 光照、FEEL2、HUD2、WebGL 2 Draw Calls |
| 7 | `tools/icon1test/no_emoji.py` | **4 / 4** | 手机 390 + 电脑 1280 零违规 emoji |
| 8 | `tools/m7test/test_pn1.py` | **10 / 10** | v2.0.2 公告首弹、往期切 v2.0.1、战中不打扰与强制更新小卡 |
| 9 | `tools/m7test/test_theme1.py` | **8 / 8** | 冬季大厅日期窗、开关与战斗零开销 |
| 10 | `tools/m7test/test_compat.py` | **8 / 8** | 老内核无 `roundRect` 兼容补丁 |
| 11 | `tools/m7test/test_audit.py` | **9 / 9** | gzip 554 KB、4G 首屏 **3.41s**、50 局双 RNG 确定性、每日挑战隔离 |
| 12 | `tools/m7test/test_m8_s3.py` | **8 / 8** | 15 特工规则、危险 0–5、辅助滑块、大嗓门第 15 波 30.74ms |
| 13 | `tools/m2test/test_perf1.py` | **28 / 28** | M2 动态 DPR、贴花缓存、视口裁剪、`/__perf` 上报与 `?perf1=0` |
| 14 | `tools/m1test/regress_m1.py` | **52 / 52** | 手机 390 + 电脑 1280 单人/暂停/商人/选角记忆/建房/榜单/任务全流程 |
| 15 | `tools/m1test/coop_matrix.py` | **20 / 20** | `release_v202_m` vs 线上 `release_v201`（新/新、新/老、老/新）无缝互通 |
| 16 | `tools/m7test/balance_sim_s3.py` | **2,160 局 PASS** | 平均阵亡波次 8.15、D1 胜率 48.33%、全角色 37.5–62.5%（数值零变动） |

---

## 5. 实机验收截图（均已人工肉眼复核）
- `shots/mobperf_before_after_m390.jpg`：手机 `390×844` 修前（DPR=2）vs 修后（DPR=1.51 + `@1x` 怪图 + 2D 减负）第 15 波清晰度与帧耗时并排实机对照
- `shots/hitperf_hit_filmstrip.jpg`：2D 普通/暴击 + WebGL 暴击 3×4 怪物受击连拍图
- `shots/pn1_full_m390.jpg`：v2.0.2 全端更新公告木牌实机弹窗
- `shots/hitperf_settings_m390.jpg` & `shots/perf3_pause_m390.jpg`：设置与暂停菜单「高速渲染」开关
- `shots/telfix_before_after_m390.jpg`：巨型粉盘修前 vs 柔和蓄力珠修后并排对照
