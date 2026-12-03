# release_perf2 出品记录（M2 桌面 60fps 增强版）

> 状态：**候选，仅本机完成，未上线、未触碰服务器**。
> 出品时间：北京时间 2026-12-03 23:10。

## 1. 产物与 md5 链

| 步骤 | 命令 | 产物 index.html md5 |
|---|---|---|
| 线上基线（M1） | `release_bugfix1` | `6faa2bd2bcd12c646c6485d6816299a2` |
| M2 初版 | `python3 tools/apply_perf1.py --base release_bugfix1 --out release_perf1` | `6756fb104887d099033db51abeeb20a6` |
| **M2 增强版 perf2** | `python3 tools/apply_perf2.py --base release_perf1 --out release_perf2` | **`e5450a4832c860a7a08537422aa6bdd7`** |

- 核心源文件：`tools/perf2_src/perf2_core.js`（md5 `62043075d3bc1eaf9f87d34789c1fa20`，脚本写死校验）。
- 相对 `release_perf1`：仅改动 `index.html`（+9,054 字节），其余所有静态资源逐字节一致。
- 语法检查：`node tools/syntax_check.mjs release_perf2/index.html` → 7 段内联脚本，0 错误。
- 联机版本戳：`BV = 'pf2-20261203'`，`PERF1.VER = 'pf2-20261203'`。

## 2. 针对「电脑端不足 60 帧」的 4 项修复（17 处锚点，19 处 `[PERF2]` 标记）

| 项 | 原因（实测归因） | 改法 | 开关 |
|---|---|---|---|
| Q1 场外视差外框裁剪 | 电脑宽屏每帧 100% 触发 `HITFX.backdrop`，对 `(viewW+1024)×(viewH+1024)` 连画两层平铺，占 1080p 第 1 波 **53%** 帧耗时 | 仅对露出场外 `[-HALF_ARENA, +HALF_ARENA]` 的最多 4 条屏幕窄边（留 24px 震屏余量）平铺，填充面积降 90%–98.5%；屏幕全在地表内时跳过开头黑底 `fillRect` | `?perf2=0` |
| Q2 消除每帧强制重排 | 每帧 `updateHUD()` 写 10+ DOM + 血条 `transition: width` 连续 8 帧重排 → `loop()` 每帧 `layoutTopBanners()` 与 `draw2()` 读 `getBoundingClientRect` / `clientWidth`，120 帧触发 **122 次 Layout**；`.hud-center` 挂常驻 `backdrop-filter: blur(4px)` | `updateHUD` / `updateDashBtnUI` / `updateTouchHint` 全面脏检查；血条与经验条改用 GPU 合成层 `transform: scaleX()` + `contain: layout style`；`layoutTopBanners()` 移出 60fps 主循环改为事件驱动；`draw2()` 复用 `viewW/viewH/dpr`；联机 `renderCoopHud` 100ms 节流；移除 `.hud-center` 常驻 blur | 同上 |
| Q3 像素预算 DPR 封顶 | 电脑高分屏 DPR=2 撑出 518 万～829 万像素画布（手机的 4～6 倍） | 初始 DPR 按 **220 万像素预算**封顶：手机 390×844 保持完整 **2.0**；1440×900 封顶 **1.30**；1920×1080 封顶 **1.03**；大屏掉帧最低兜底档 0.85；仍可用 `?dpr=2` 强制拉满 | `?dpr=2`、`?perf2=0` |
| Q4 透明通道与大屏轻档 | 主画布默认 `alpha: true` 增加合成器开销；`HITFX` 原 `trimMs=24` 对 60fps 过于迟钝 | 主画布 2D 模式下启用 `{ alpha: false }`（`?gl=1` 时自动保留 `alpha: true`）；大屏（>120 万 CSS 像素）`HITFX.trimTick` 阈值调整为 19ms / 60 帧更快卸掉大云影与光柱 | `?perf2=0` |

## 3. 全量复测结果（本机，2026-12-03 22:49–23:09 北京时间，共 175 项，0 失败）

| 套件 | 脚本 | 结果 | 要点 |
|---|---|---|---|
| 电脑端 60fps 专项 | `tools/m2test/bench_desktop.py` | **13/13** | 像素预算 DPR 准确（m390=2.0、1440=1.30、1920=1.03、`?perf2=0`=2.0）；1920×1080 深渊外框裁剪逐像素差异 **0.007%**；120 帧内强制重排从 122 次降至 **2–3 次（降 97.5%–98.4%）**；帧耗时对比线上 `bugfix1`：**1920×1080 DPR=1 第 1 波 -54.3%（48.6→22.2ms）、第 15 波 -48.5%（67.9→35.0ms）；1440×900 DPR=2 第 1 波 -83.6%（131.1→21.5ms）、第 15 波 -81.3%（208.9→39.0ms）；1920×1080 DPR=2 第 1 波 -87.1%（190.7→24.6ms）**；0 pageerror |
| 手机端性能对照 | `tools/m2test/bench_perf1.py` | **2/2** | m390 第 15 波：`bugfix1` 72.67ms → `perf2` **31.25ms（降 57.0%）**；不降 DPR 对照 72.67 → 69.61ms（降 4.2%，无负优化）；slow15 冷启动 27.1s vs 27.3s 无回退 |
| M2 专项（perf1 全能力） | `tools/m2test/test_perf1.py` | **28/28** | perfhud、动态 DPR 降档与回升、贴花烘焙差异 0.797%、视口裁剪、匿名 `/__perf` 11 白名单字段与 ≤4 条、`perf_report.py` 联动、`?perf1=0` 全部通过 |
| bugfix1 F1–F6 复现 | `tools/m1test/repro_bugfix1.py f1…f6` | **60/60** | F1(10/10)、F2(17/17)、F3(11/11)、F4(9/9)、F5(8/8)、F6(5/5) 零回退 |
| 全量回归 | `tools/m1test/regress_m1.py --site new` | **52/52** | m390 + d1280 两种视口 **0 pageerror、0 console.error** |
| 联机混版矩阵 | `tools/m1test/coop_matrix.py` | **20/20** | 新/新、新房主/老客机（线上）、老房主/新客机，两端 0 pageerror |

原始数据：`docs/perf2_build/{desktop,perf,m2,repro,regress,coop}/*.json`，截图均已转 JPG 存在各自 `shots/`。本机为 SwiftShader 软件渲染，绝对值只看比例。

## 4. 部署前说明（与 M2 `/__perf` 一并上线时）
- 仓库 `server_deploy/nginx-potato.conf` 已同步补齐实机已有的 `/api/lb/`（城市榜反代）。
- 正式部署时按既定安全步骤执行：先放 `/etc/nginx/conf.d/potato-perf.conf` → 备份 `/etc/nginx/sites-available/potato` → 增量插入 `location = /__perf` → `nginx -t` → `deploy.sh release` → 4 点源站 md5 + 同机服务 PID 校验 + 正式域名冒烟。**必须等牵手明确说「上线」后执行。**
