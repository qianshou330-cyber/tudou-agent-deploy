# release_pixi1 出品记录（M3 · PixiJS v8 渐进式 WebGL + 统一视野镜头 + 可读性降噪）

> 状态：**候选，仅本机完成，未上线、未触碰服务器**。
> 出品时间：北京时间 2026-12-04 13:17。

## 1. 产物与 md5 链

| 步骤 | 命令 | 产物 index.html md5 |
|---|---|---|
| M2 主候选 | `release_perf2` | `e5450a4832c860a7a08537422aa6bdd7` |
| **M3 引擎底座** | `python3 tools/apply_pixi1.py --base release_perf2 --out release_pixi1` | **`4c5eb69a44a9d4e8a98c195e4b5d72c4`** |

- 核心源文件：`tools/pixi1_src/pixi1_core.js`（md5 `e4bdb51e2581b69c0235547332bc1dab`，脚本写死校验）。
- 本地厂商库：`vendor/pixi-8.23.0.min.js`（MIT，892KB / gzip 256KB，sha256 `a2c8ff6d25df…`，无外部 CDN 请求）+ `vendor/LICENSE-pixi.txt`。
- 世界图集：`tools/pixi_atlas/pack_atlas.py` 打包生成 `atlas/m3_world.json` + `m3_world_0.webp`（313KB，2048×704，89 帧含 12 种怪与纯白受击剪影、25 帧子弹美术、12 帧爆炸、树/掉落/炮台/焦坑等）+ PNG 兜底。
- 语法检查：`node tools/syntax_check.mjs release_pixi1/index.html` → 7 段内联脚本，0 错误；`node --check release_pixi1/anim_upgrade/anim-upgrade.js` → 0 错误。
- 联机版本戳：`BV = 'px1-20261204'`，`PERF1.VER = 'px1-20261204'`。

## 2. 核心改动（46 + 1 处锚点，56 处 `[PIXI1]` 标记）

| 模块 | 内容 | 开关 |
|---|---|---|
| **PixiJS v8 双层 WebGL 渲染层（D10/D23）** | **默认关闭**（0 个 pixi/atlas 请求），加 `?gl=1` 启用；下层 `#glCanvas`（z-index 0）批量渲染地表、树、污渍、刷怪叉、掉落、非 Boss 敌人、子弹、弹壳、爆炸与粒子，单图集有界对象池（上限 960）；上层透明 `#gameCanvas` 保留主角、队友、Boss/BOSSANIM、NPC、血条、飘字、UI。内置 5 重兜底（含 `webglcontextlost` 自动切回 2D 并弹提示、5 秒性能熔断）。`/__perf` 新增 `gl` 字段（`0`=关闭、`1`=GL 运行、`2`=已回退）。预留 `PIXI1.ext` 钩子给 M4 序列帧与发光层 | `?gl=1`、`?gl=0`、`?glforce=1`、`?pixi1=0` |
| **统一视野镜头 CAM1（D14）** | 按屏幕短边自适应缩放 `clamp(min(vw,vh)/760, 0.58, 1.15)`（手机 390 约 0.58 扩大视野，桌面 1280 约 1.05），同步修正鼠标/触屏世界坐标反算（含点击宝箱）与 `PERF2` 外框裁剪。暂停菜单增加 `#pauseViewBtn`（切换「统一（推荐）/ 经典 1:1」并持久化至 `tudou_agent_view_v1`） | `?cam1=0`、`?zoom=N`、`?pixi1=0` |
| **满屏可读性降噪 READ1（G1/G2）** | G1：主角脚下新增柔和定位环（冲刺就绪呼吸脉冲），2D 模式下被 ≥2 只怪围住时绘防遮挡描边剪影；G2：普通怪血条仅受伤后 2 秒内显示，精英血条仅掉血后显示且最多展示最近 4 条，减速圈与治疗圈降噪（治疗圈上限 6 个） | `?read1=0`、`?pixi1=0` |

## 3. 全量复测结果（本机，2026-12-04 13:02–13:17 北京时间，共 142 项，0 失败）

| 套件 | 脚本 | 结果 | 要点 |
|---|---|---|---|
| M3 专项 | `tools/m3test/test_pixi1.py` | **29/29** | D23 默认关闭 0 请求；`?gl=1` 本地加载 PixiJS 8.23.0 + 89 帧图集，m390 与 d1280 第 15 波均仅 **1 Draw Call**（目标 ≤20），连续切 5 波对象池稳定 150 精灵无泄漏；GL vs 2D 画面感知差异 **2.022% / MAE 1.311**；`WEBGL_lose_context` 自动切回 2D、弹「兼容模式」提示且 `/__perf` `gl=1 → gl=2`；CAM1 m390 `0.58` / d1280 `1.053`、缩放后点击宝箱命中、`#pauseViewBtn` 刷新持久化；READ1 精英血条上限 4、定位环与 2D 剪影生效；`?pixi1=0` 全关；0 pageerror |
| M2 专项 | `tools/m2test/test_perf1.py` | **28/28** | perfhud、动态 DPR、贴花烘焙差异 0.236%、视口裁剪 1505 次、匿名上报 11 字段、`?perf1=0` 零回退 |
| 全量回归 | `tools/m1test/regress_m1.py --site new` | **52/52** | m390 + d1280 **0 pageerror、0 console.error** |
| 联机混版矩阵 | `tools/m1test/coop_matrix.py` | **20/20** | 新/新、新房主/老客机（线上）、老房主/新客机，两端 0 pageerror |
| 电脑端 60fps 专项 | `tools/m2test/bench_desktop.py` | **13/13** | 1920×1080 外框裁剪差异 **0.005%**；120 帧重排降 97%+；1920 DPR=1 第 1 波 **-51.0%**、1440 DPR=2 第 1/15 波 **-85.1%/-75.4%**、1920 DPR=2 第 1 波 **-88.0%** |

原始数据：`docs/pixi1_build/{m3,m2,regress,coop,desktop}/*.json`，截图均已转 JPG 存在各自 `shots/`。
