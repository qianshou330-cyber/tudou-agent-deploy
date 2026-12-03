# release_perf1 出品记录（M2）

> 状态：**候选，仅本机完成，未上线、未改动服务器 nginx**。
> 出品时间：2026-12-03 20:55 北京时间。

## 1. 产物与 md5 链

| 步骤 | 命令 | 产物 index.html md5 |
|---|---|---|
| M1 基线 | `release_bugfix1`（见 `docs/bugfix1_build/README.md`） | `6faa2bd2bcd12c646c6485d6816299a2` |
| **M2 perf1** | `python3 tools/apply_perf1.py --base release_bugfix1 --out release_perf1` | **`6756fb104887d099033db51abeeb20a6`** |

- 核心源文件：`tools/perf1_src/perf1_core.js`（md5 `c8eac40dd0aa84ebdb16fe1aaee52e6a`，写死校验）。
- 相对 `release_bugfix1`：仅改动 `index.html`（+16,867 字节），其余所有静态资源逐字节相同。
- 语法检查：`node tools/syntax_check.mjs release_perf1/index.html` → 7 段内联脚本，0 错误。
- 联机版本戳：`BV = 'pf1-20261203'`（与线上及 M1 混玩时触发 F5 刷新提示）。

## 2. 改了什么（28 处锚点，30 处 `[PERF1]` 标记）

| 模块 | 内容 | 开关 |
|---|---|---|
| B1 帧率面板 | 右上角 `#perf1Hud`（默认不创建 DOM，0 开销），每 0.5 秒刷新 FPS / P95 / DPR / 波次 / 敌・弹・粒子数；手机端位于 `top+88px` 避开暂停与材料栏 | `?perfhud=1` |
| B2 动态 DPR | 仅 `state==='playing'` 采样真实 rAF 帧间隔（剔除 >250ms 切后台帧）；连续 3 秒 >26ms 降一档（`2 → 1.5 → 1.25 → 1`），连续 10 秒 ≤18.5ms 升一档，冷却 5 秒；切换只重设画布不重建贴图；特效「低」从 1.25 起步 | `?autodpr=0`、`?dpr=1.5` |
| B3 静态贴花烘焙 + 视口裁剪 | 12 个静态地貌贴花（含阴影）加载完后直接烘焙进地表纹理（`gradeTex` 或 `arenaTex` 副本，零额外透明层 overdraw、不污染场景调色源），并用 9 参数只画视口相交子矩形；同时裁剪屏外纯绘制对象（树、污渍、刷怪叉、非 Boss 敌人、子弹、弹壳、碎块、粒子、飘字） | `?decalcache=0`、`?cull=0` |
| B4 匿名上报 | `GET /__perf?...`（`keepalive: true, credentials: 'omit'`），严格 11 个白名单字段（`v,w,fa,f5,d,ne,c,m,sw,ua,gl`），不含 ID / 房号 / 城市 / IP / Cookie；每局最多 4 条（第 5 / 10 / 15 波结束 + 退局）；「减少动态」不上报；请求失败静默 | `?perfbeacon=0` |
| B5 nginx 片段 | 仓库新增 `server_deploy/nginx-potato-perf.conf`（`log_format potato_perf '$time_iso8601 $args'`，不记 IP 与 UA 原文），**尚未上服务器** | — |
| B6 汇总脚本 | `tools/perf_report.py`：支持 `--file` 本地解析与 `SECRETS=~/.tudou_secrets ... --ssh` 只读拉取汇总（输出 Markdown，不含原始日志与主机地址） | — |
| 总开关 | 一键退回 `release_bugfix1` 行为 | `?perf1=0` |

调试接口：`window.__perf1`（`on/hud/autodpr/cache/cull/beacon`、`cfg`、`st`、`showHud(bool)`）。

## 3. 复测结果（本机，2026-12-03 20:29–20:52 北京时间，共 161 项，0 失败）

| 套件 | 脚本 | 结果 | 要点 |
|---|---|---|---|
| M2 专项 | `tools/m2test/test_perf1.py` | 28/28 | perfhud（默认无 DOM，m390/d1280 正常显示）；12fps 自动降档 2→1.5、恢复后自动回升 1.5→2；`?autodpr=0`、`?dpr=1.25`、低特效起步 1.25；贴花烘焙像素差异 **0.775%**（MAE 0.151/255）；第 15 波视口裁剪 >2000 次；`/__perf` 严格 11 字段、无 Cookie、w=5/10/15+exit 共 4 条、`perf_report.py` 联动解析；`?perfbeacon=0`、减少动态 0 条；`?perf1=0` 全部关闭 |
| 性能对照 | `tools/m2test/bench_perf1.py` | 2/2 | 第 15 波（m390 dpr=2 两轮平均）：`bugfix1` **66.22ms** → `perf1` **33.16ms（提速 49.9%，P95 83.3 → 50.0ms）**；slow15 冷启动 27.1s vs 27.2s（无回退） |
| bugfix1 复现 | `tools/m1test/repro_bugfix1.py f1…f6` | 59/59 | F1(9/9)、F2(17/17)、F3(11/11)、F4(9/9)、F5(8/8)、F6(5/5) 全部无回退 |
| 回归 | `tools/m1test/regress_m1.py --site new` | 52/52 | m390 + d1280 两种视口 **0 pageerror、0 console.error** |
| 联机矩阵 | `tools/m1test/coop_matrix.py` | 20/20 | 新/新、新房主/老客机（线上）、老房主/新客机，两端 0 pageerror |

原始数据：`docs/perf1_build/{m2,perf,repro,regress,coop}/*.json`，截图已转 JPG 存在各自 `shots/`。本机为 SwiftShader 软件渲染，性能只看比例。

## 4. 关键修正与已知限制

- **实测修坑 1（贴花缓存 overdraw）**：初版将 12 个贴花单独绘制到一张透明离屏画布，每帧叠加产生全屏透明像素混合（不降 DPR 时反而慢 21%）。已改为直接烘焙进地表纹理 + 9 参数视口裁剪，消除额外 overdraw。
- **实测修坑 2（60Hz 回升阈值）**：60Hz 屏 rAF 帧间隔下限为 16.67ms，动态 DPR 回升门槛从原案 `<15ms` 调整为 `≤18.5ms`（约 ≥54fps），与 `>26ms`（约 <38.5fps）保持 15.5fps 滞回带，既防抖又能在 60Hz 屏正常回升。
- **实测修坑 3（P1 锚点行注释）**：第一轮定稿测试中 F2 独立复测发现 `P1` 锚点误用行内 `//` 注释截断了同行的 `HOLD_MS` / `STALL_MS`，已修正为整行替换并对定稿 `6756fb10…` 重跑全量复测通过。
- **部署 M2 前注意事项**：上服务器前必须先只读执行 `nginx -T`，核对实机配置（含 `/api/lb`）后再安全加入 `/__perf` 位置，并提前告知牵手（D22）。
