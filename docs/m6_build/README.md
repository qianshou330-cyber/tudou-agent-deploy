# M6 出品记录：`release_m6`（长线留存：每日挑战 + 图鉴 + 30 项成就 + 联机战术标记 + `lbsrv` `/api/lb/daily`）

> 出品时间：2026-12-04 14:19 北京时间
> 状态：**本机出品、136 项全量复测 0 失败；未上线、未触碰生产服务器**。本版为 M1→M6 全量累积候选，已完整集成性能优化、电脑端 60fps、PixiJS v8 WebGL 底座（默认关 `?gl=1` 开）、自动画质与 11 怪物序列帧、新赛季 S2 玩法以及 M6 长线留存闭环。

## 1. 产物与全链路 md5

| 项 | 值 |
|---|---|
| 基线 | `release_s2/index.html`，md5 `646afb3b7598b7b3dff53fdb067bdd60` |
| **产物** | `release_m6/index.html`，md5 **`fe2415186522b68a8b1df5bed60e32e0`**（`BV = 'm6-20261204'`，22 处锚点全命中，23 处 `[M6]` 标记） |
| 核心源码 | `tools/m6_src/m6_core.js`（md5 `981da355069b3d10b453284985526cc9`）+ `tools/apply_m6.py` |
| 后端升级 | `lbsrv_build/server/lb_server.py`（新增独立 `daily_runs` 表与 `GET/POST /api/lb/daily`，零污染 S1/S2 周榜 `runs` 表） |
| 一键关闭开关 | `?m6=0`（完全隐藏每日挑战/图鉴/标记入口、不改随机数、不发 `m6_ping`） |

完整增量构建链（均可从线上基线确定性重建）：
`release_bugfix1` (`6faa2bd2…`, 线上) → `release_perf1` (`6756fb10…`) → `release_perf2` (`e5450a48…`) → `release_pixi1` (`4c5eb69a…`) → `release_gfx2` (`fa34f2e6…`) → `release_s2` (`646afb3b…`) → **`release_m6` (`fe241518…`)**。

重建命令：
```bash
python3 tools/apply_m6.py --base release_s2 --out release_m6
node tools/syntax_check.mjs release_m6/index.html
```

## 2. 核心功能（B5.1–B5.3 & B6）

1. **B5.1 每日挑战与确定性种子（`RNG6` + `tudou_daily_v1` + `/api/lb/daily`）**
   - 大厅主页底部新增「📅 每日挑战」入口（`order: 5`，排在主按钮与任务/设置下方不挤占视觉焦点）。
   - 按北京时间当日日期（支持测试参数 `?dailydate=YYYY-MM-DD`）生成确定性 Mulberry32 种子，锁定当日特工、初始武器、难度与全局词条；实测同日两局所有树木坐标与首波刷怪类型/坐标逐一完全一致。
   - **安全隔离**：`RNG6` 仅在每日挑战局内接管 `Math.random`，结算或返回大厅后立即恢复原生 `Math.random`，绝不影响普通局与联机局。
   - 每日最多 3 次挑战机会（客户端 `tudou_daily_v1` + 服务端 `daily_runs` 双重限制，第 4 次返回 HTTP `429 daily_limit`）；服务端 `/api/lb/daily` 独立核算分数并保留 `kill_cap` 与最短时长防作弊校验，完全不污染周榜 `runs`。
2. **B5.2 特工图鉴与集齐装饰徽章（`tudou_codex_v1`）**
   - 覆盖 15 种怪物（普通/精英/Boss）、19 把武器（11 基础 + 8 把 T4 进化武器）、28 件道具（含 M5 新增 8 件机制道具）；战斗遭遇、击杀、装备、进化、拾取自动收录并持久化。
   - 大厅主页（`#m6CodexBtn`）与局内暂停菜单（`#pauseCodexBtn`）均可随时查阅；集齐任一分类自动解锁永久头顶装饰徽章（`👑` 皇冠 / `⭐` 星章 / `💎` 宝石）并实景渲染在主角头顶。
3. **B5.3 30 项特工成就（`tudou_ach_v1`）**
   - 直接复用并集成于现有「特工任务」弹窗（`#cb1TaskOv`）内，顶部新增「特工任务 / 成就 (X/30)」双页签切换，不增加大厅冗余弹窗。
   - 覆盖击杀里程碑、波次通关、无伤波次、武器进化、精英词缀、Boss 三阶段、无尽模式、每日挑战与联机协作等 30 项成就，达成时弹出顶部金框 Toast 并持久化。
4. **B6 联机战术标记（`m6_ping` 可选协议）**
   - 支持「集合! / 宝箱! / 小心!」三类环形脉冲信标：手机端提供右下角紧凑「📍标记」按钮（`#m6PingBtn`，位于「磁冲」上方、仅联机游玩期间自动显隐），电脑端支持右键点击地图任意世界坐标打点（自动换算 CAM1 缩放）。
   - 主机/客机通过独立可选 WS 消息 `{ type: 'm6_ping', x, y, kind, slot }` 双向实时同步与转发；老版本客户端自动忽略未知消息类型，经 `coop_matrix` 三种混版组合验证 0 报错、0 失步。

## 3. 独立复测汇总（共 136 项，0 失败）

| 套件 | 结果 | 关键验证点 |
|---|---|---|
| `tools/m6test/test_lbsrv_daily.py` | **6/6 PASS** | 前 3 次提交递减剩余次数、第 4 次 `429 daily_limit`、`kill_cap` 防作弊、排行榜按最高分排序、`runs` 零污染 |
| `tools/m5test/test_lbsrv_s2.py` | **6/6 PASS** | 确认新增 `/api/lb/daily` 后 S1/S2 迁移、兼容、隔离与防作弊零回退 |
| `tools/m6test/test_m6.py` | **11/11 PASS** | 同日两局确定性种子逐点一致 + 退出恢复原生随机；3 次上限拦截；图鉴自动收录与皇冠徽章持久化；「特工任务」内嵌 30 项成就页签；主客双向 `#m6PingBtn` 同步；`?m6=0` 全关；0 pageerror |
| `tools/m2test/test_perf1.py` | **28/28 PASS** | 动态 DPR、贴花缓存差异 0.208%、视口裁剪、`/__perf`（`v=m6-20261204`） |
| `tools/m1test/regress_m1.py --site new` | **52/52 PASS** | m390 + d1280 全流程 0 pageerror、0 console.error |
| `tools/m1test/coop_matrix.py` | **20/20 PASS** | `newH_newG`、`newH_oldG`、`oldH_newG` 全通过、0 pageerror |
| `tools/m2test/bench_desktop.py` | **13/13 PASS** | 最终全量累积版对比线上 `bugfix1`：1920×1080 W1 **-49.3%**（19.86ms / P50 16.7ms）、1440×900 DPR=2 W1 **-84.6%**（18.47ms）、W15 **-72.6%**、1920×1080 DPR=2 W1 **-87.1%**，重排降 **96%**，深渊裁剪差异 **0.002%** |

## 4. 实拍截图

- 每日挑战弹窗与大厅新按钮排序：`m6/shots/m6_daily_modal.jpg`
- 特工图鉴（15/15 怪物集齐 + 👑 皇冠徽章）：`m6/shots/m6_codex_modal.jpg`
- 「特工任务」弹窗内嵌「成就 (6/30)」页签：`m6/shots/m6_achievements_tab.jpg`
- 联机客机视角双向战术标记（`P1 集合! / P2 集合!` + 成就解锁 Toast + `📍标记` 按钮）：`m6/shots/m6_coop_ping_guest.jpg`
