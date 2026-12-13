# 《土豆特工》项目长期记忆（MEMORY.md）

> 新会话或上下文被压缩后，**先 `git pull`，再完整读完本文件和 [AGENTS.md](AGENTS.md)**，然后再动手。
> 有新结论、踩到新坑、出了新版本、上线或回滚之后，**马上更新本文件**，提交并推送到 main。
> 本文件公开：**不写**服务器地址、域名、密码、私钥、token、LB 密钥，也不写同机其他服务的名称。
> 最后更新：2026-12-13 23:20 北京时间

## 1. 项目一句话
- **是什么**：ALLIN 科技的 H5 生存射击游戏，手机竖屏为主，电脑也能玩。
- **结构**：主入口 `index.html`（经首屏拆分后约 1.63–1.73MB，原 3.9MB；大资源外置至 `assets_ext/`），外加 `version.json`、手绘图标 `icons/`、数值字库 `fonts/ta-num.woff2`、冬季主题 `theme/`、RIG2 9 层部件 `rig2/`、2027 新春模块 `cny/`、PC 流畅与命中动画模块 `hitperf/`、手机深度流畅模块 `mobperf/`、联机与全端深度审计修复模块 `auditfix/`、动画、音效、特效等静态资源。
- **联机**：最多 4 人。**房主浏览器做权威模拟，服务器只转发 WebSocket**（Node 中继 `potato-relay`，nginx 反代 `/ws`、`/region`；线上实机运行含 `[ROOMCAP]` 排队版且已支持无 `to` 单包广播；仓库模板 `server_deploy/relay-node/server.js` 另已加固 64KB 上限、300/s 频控、快路径防 Unicode 注入，后续须基于实机 `[ROOMCAP]` 增量合入）。
- **排行榜**：城市榜后端 `lbsrv_build/server/lb_server.py`（`tudou-lbsrv`，SQLite，默认 `CURRENT_SEASON=3`，按 `season` + `danger` + `week_id` 分榜，另有独立 `daily_runs` 每日挑战表；本地仓库已预备并发幂等、防伪日期、16KB 上限、城市榜 TTL 缓存及 D38 头像框/称号白名单列迁移，线上暂保持 S3 未更新）。
- **用户**：牵手。只有牵手能批准上线、确定范围和文案。

## 2. 版本现状

| 项 | 值 |
|---|---|
| ★ 线上 | **`release_v203`**（**v2.0.3 联机与全端深度审计修复版**：`release_v202_m` + `[AUDITFIX]`，覆盖联机同步/单包广播/迁移防冻结/准备锁/预警同步 + 战斗物理 CCD/独立查询缓冲/队友隔离 + 独臂 1 槽/无尽 W25 防重入/单人商人/多层 Esc/教学修复 + 对象池与横竖屏适配），md5 **`397a459bd8997f8d1e0677fba5bd2f1e`**（服务器上 `current` → `releases/20261213-151307`，`index.html` gzip **573 KB**，4G 首屏 **3.61s**，`theme=winter`）；线上 `potato-relay`（`[ROOMCAP]`）与 `lbsrv`（`season: 3`）均保持稳定零触碰 |
| 候选待批（新春线） | **`release_v210`**（**v2.1.0 新春候选**：`release_cny1` + `[TELFIX]`，含 RIG2 9 层贴身部件 15 特工+商人+16 道具穿戴+P1-①/②/③ + 2027 羊年两段新春主题+纯免费新春商店+D38 头像框/称号+纯视觉武器外观+P1-④ 配色守卫+远程怪蓄力修复；待同步叠加 `[HITPERF]` + `[MOBPERF]` + `[AUDITFIX]`），md5 **`854af5111e66b64fd448b39d6af0fb54`**（`index.html` gzip **554.8 KB**，`theme=cny`）。本机新鲜实测 **178/178（累计 254/254 + 21/21 部件质检 + 2,160 局平衡模拟）全绿**，**严守 D29 未部署、未动线上 `lbsrv`** |
| 回滚目标 | **`release_v202_m`**（v2.0.2 全端流畅完整热修版），md5 `e713c6cbe28e761a774e56e6e4ca3398`（服务器上 `previous` → `releases/20261205-105549`，可一键回滚） |
| 最近一次上线验证 | 2026-12-13 23:18 北京时间（牵手亲口批准「上线」，低峰 `rooms=0`）：仅平滑切换前端静态包 `release_v203`（零触碰线上 `[ROOMCAP]` 中继与 `lbsrv`）；4 点 MD5 与公开正式域名全逐字节一致（本地 / 服务器 `current/index.html` / `.md5` / 直连 `<HOST>` HTTP / 直连 `<HOST>` HTTPS / 公开正式域名均为 `397a459b…`）；`/version.json` 返回 `ver: "2.0.3", theme: "winter", glRollout: 0.1`；`/auditfix/auditfix-core.js` 返回 200（`23,967 B`，MD5 `dc34d4a5…`）；`/mobperf/mobperf-core.js` 与 `/hitperf/hitperf-core.js` 返回 200；`/__perf` 返回 `204`；`/api/lb/health` 返回 `ok: true, season: 3`；全部 26 个运行中服务（含 `nginx`、`potato-relay`、`tudou-lbsrv` 及同机业务服务）MainPID 部署前后 diff 为 0 且同机业务服务 HTTP 200；`healthz ok rooms=0`；`previous` 指向 `release_v202_m`（`e713c6cb…`）；正式域名 Playwright 实机冒烟 **8/8 全绿**（手机 390 iPhone UA 自动弹 v2.0.3 更新简报、Esc 关闭进冬季大厅、开战 DPR 1.51 且 `priestMorph=0`；电脑 1280 大厅/正式服 `/ws` 联机建房连通并退房/战斗正常；0 `pageerror`、0 `console.error`、静态与接口 0 个 4xx/5xx） |

**主要归档与基线版本**：

| 版本 | md5 | 状态 |
|---|---|---|
| ★ **release_v203**（**v2.0.3 联机与全端深度审计修复版** = `release_v202_m` + `[AUDITFIX]`，同步仓库加固 `relay-node/server.js` 与 `lb_server.py`，冬季主题） | `397a459bd8997f8d1e0677fba5bd2f1e` | **线上运行中**（2026-12-13 23:13 上线，冻结）。4 位独立子 Agent **4/4 `VERDICT: PASS`**，本机全量复测 **313/313 + 2,160 局平衡模拟全绿**，正式域名 Playwright 实机冒烟 **8/8 全绿**、0 `pageerror`、0 `console.error`（见 `docs/v203_build/README.md`） |
| **release_v202_m**（**v2.0.2 全端流畅完整热修版** = `release_v202_hp` + `[MOBPERF]` 手机端像素预算/防乒乓 DPR/真显卡手机默认 WebGL & Safari 修复/2D 光影氛围减负/`@1x` 怪图/空闲预烘与分批解码/`O(N)` 空间哈希软分离/触控音频震动精修，冬季主题） | `e713c6cbe28e761a774e56e6e4ca3398` | **线上回滚点**（`previous`，2026-12-05 18:56 上线，冻结，206/206 + 2,160 局 PASS，见 `docs/v202_m_build/README.md`） |
| **release_v202_hp**（v2.0.2 `[HITPERF]` 前置基线 = `release_v202` + PC 流畅度与怪物受击动画重塑，冬季主题） | `6a20702c8f9fec4d6669bbcd3668a7a7` | 已由 `release_v202_m` 增量覆盖（保留作为 `apply_mobperf.py` 基线，冻结，199/199 + 2,160 局 PASS，见 `docs/v202_hp_build/README.md`） |
| **release_v210**（**v2.1.0 新春候选** = `release_cny1` + `[TELFIX]` 远程怪蓄力预警根因修复） | `854af5111e66b64fd448b39d6af0fb54` | **本机出品待批（D29 未部署）**。本机新鲜实测 **178/178（累计 254/254 + 21/21 部件质检 + 2,160 局平衡模拟）全绿**、对比线上 `release_v201` 双向联机 20/20 全绿、0 pageerror（见 `docs/v21_build/README.md`） |
| **release_v202**（v2.0.2 `[TELFIX]` 前置基线 = `release_v201` + 远程怪蓄力预警修复，冬季主题） | `f3034b27aa759b59a38ec1a01b972446` | 已由 `release_v202_hp` 增量覆盖（保留作为 `apply_hitperf.py` 基线，冻结，130/130 PASS，见 `docs/v202_build/README.md`） |
| **release_cny1**（v2.1.0 前置基线 = `release_rig2` + `[CNY1]`） | `fba147de4e681e4398bcf9862783d8b6` | 已由 `release_v210` 增量覆盖（保留作为 `apply_telfix.py` 基线，冻结） |
| **release_v201**（v2.0.1 流畅版 + WebGL 敌弹置顶 = `release_perf3` + `[EBTOP]` 顶层 2D 敌弹补画与 `eb.ek` 字段修复） | `e7ad7050f1f057a65b4f0cf21e95d698` | 历史归档（2026-12-04 23:01 上线，冻结，见 `docs/v201_build/README.md`） |
| **release_perf3**（v2.0.1 PERF3 中间基线 = `release_v2_s3` + 自动 WebGL 10% 灰度放量/3s 自检/远程熔断 + p99/长帧遥测 + 实时帧率显示与 60/跟随屏幕开关 + 预解码 + 合并多余 rAF + swapPop/对象池/TANum 13 字形条/低血缓存/战中零写盘） | `860e04feb05658082c0306a3d96c2ac5` | 已由 `release_v201` 增量覆盖（保留作为 `apply_ebtop.py` 基线） |
| **release_v2_s3**（v2.0.0 = m6 + hotfix1 + 体检修复 + 零 emoji 手绘图标 + 不停机更新公告 + 冬季动态大厅 + 艺术字体系 + 商店改版 + 前期上手/节奏 + 6 件羁绊/20 原创道具 + 6 新原创规则角色/危险 0–5/辅助滑块/S3 榜） | `3b5fb0ef24cedd15d6485f719fb49f93` | 历史归档（2026-12-04 17:16 上线，见 `docs/v2_build/README.md`） |
| **release_hotfix1**（bugfix1 + 老内核 `roundRect` 补丁 + 渲染异常保护 + nginx `/__perf`） | `ccff99557e92e2fccd1f1438c3deaf03` | 历史归档 |
| m6（M1–M6 累积基线） | `fe2415186522b68a8b1df5bed60e32e0` | 已由 `release_v2_s3` 增量覆盖（保留作为 v2 补丁链基线） |
| s2 / gfx2 / pixi1 / perf2 / perf1 | 见下表 | 已全部整合进 `release_v2_s3` 上线 |

可复现补丁链（中间目录不进仓库，见 `.gitignore` 与 `docs/v2_build/README.md`）：
- M1 链：`titlefx2 (3f05d9cc…)` → `merged_v1 (d47c4c5f…)` → `bugfix1 (6faa2bd2…)` → `hotfix1 (ccff9955…)`。
- v2/S3/v2.0.2/v2.0.3/v2.1 链：`m6 (fe241518…)` → … → `release_v2_s3 (3b5fb0ef…)` → `release_perf3 (860e04fe…)` → `release_v201 (e7ad7050…)`:
  - 主线热修与审计分支：`release_v201` → `release_v202 (f3034b27…)` → `release_v202_hp (6a20702c…)` → `release_v202_m (e713c6cb…)`（回滚点） → **`release_v203 (397a459b…)`**（**线上运行中**，v2.0.3）；
  - 新春分支：`release_v201` → `release_rig2 (593d1f8f…)`（ignored）→ `release_cny1 (fba147de…)` → **`release_v210 (854af511…)`**（v2.1.0 待批）。

美术资源：子弹和弹壳切图在 `art_bullets_shells/final/`（整组 md5 `4813d505c17ccc8cf06fe18fb8c58a8f`）；手绘界面/道具/角色切图 54 枚（108 张 `@1x/@2x .webp`）在 `release_v2_s3/icons/` 与 `art/`；**RIG2 9 层部件全量 21 组资产**（15 特工 + 商人 + 共享身体 + 16 道具装备 + 羊年皮肤 + 新春大厅装饰，21/21 贴合自动质检 0 errors）在 `art_src/rig2/out/`；原创程序化新春音频许可声明见 `docs/cny1_audio_licenses.md`。

## 3. 总路线（2026-12-03 – 2026-12-04 牵手批准）

| 里程碑 | 内容 | 产出 | 状态 |
|---|---|---|---|
| M0 | 记忆 Skill + 本文件 + AGENTS.md + nginx 域名占位符 + `tools/privacy_scan.py` | 文档 | ✅ 2026-12-03 |
| M1 | 合并候选（lobbyflow A→B→C、bulletart→2）+ bugfix1（F1–F6） | `release_bugfix1` | ✅ 2026-12-03 21:08 已上线 |
| M2 | 匿名帧率统计（nginx `/__perf` 204）+ 免引擎快赢 + 电脑端 60fps 专项修复 | `release_perf2` | ✅ 2026-12-04 随 v2.0.0 全量上线（`/__perf` 已于 15:47 生效） |
| M3 | PixiJS v8 渐进式 WebGL 渲染层（默认关闭、`?gl=1` 启用、`?gl=0` 回退）+ 镜头统一视野 + 可读性 | `release_pixi1` | ✅ 2026-12-04 随 v2.0.0 全量上线 |
| M4 | GL 画质自动档位 + 11 怪物序列帧 + 4 场景地表/光源 + 打击感二期 + HUD2 | `release_gfx2` | ✅ 2026-12-04 随 v2.0.0 全量上线 |
| M5 | 新赛季战斗机制：5 编队/8 事件/包抄 AI、6 精英词缀、8 把 T4 进化、Boss 三阶段、无尽词条 | `release_s2` | ✅ 2026-12-04 随 v2.0.0 全量上线 |
| M6 | 留存系统：每日挑战、特工图鉴、30 项成就、联机战术标记、lbsrv `/api/lb/daily` | `release_m6` | ✅ 2026-12-04 随 v2.0.0 全量上线 |
| **V2/S3（7 专项）** | ① 全面体检修复（`roundRect` 兼容、每日计分对齐、双 RNG 流、首屏拆分 -79.5% gzip）；② 木牌三态不停机更新公告；③ 冬季动态大厅；④ 零占位 emoji + 54 枚手绘图标；⑤ 艺术字 L1–L5 + 6.5KB `ta-num.woff2`；⑥ 商店改版（单层稀有边框/顶挂凑齐/手机常驻三行属性/880px 桌面）；⑦ S3 核心玩法（前 6 波缓坡、单人 2×、8 标签 6 件质变、20 原创道具、15 特工规则化 + 6 新原创角色、危险 0–5 + 旧星迁移、50–100% 辅助滑块、S3/S2/S1 榜） | `release_hotfix1` + **`release_v2_s3`** | ✅ **2026-12-04 17:16 全量上线**（`releases/20261204-091615`，外网冒烟 7/7） |

### bugfix1 内容（M1）
- **F1 低帧率慢动作**：`loop()` 里 `dt` 封顶 0.05，导致低于 20fps 时游戏变慢。改成帧间隔切片：每片 ≤0.05 秒、总共 ≤0.2 秒。开关 `?dtfix=0`。
- **F2 联机暂停**：
  - 现状：房主暂停或切到后台会冻住全房；客机的暂停菜单会被快照里的 `st===1` 立刻关掉。
  - 改法：联机时只开菜单、不暂停；客机超过 1.5 秒没收到快照就显示提示横幅。
- **F3 客机看不到火箭溅射和自爆爆炸**：在这两处补上 `cb1NetFx`（复用已有的 `cx` 字段，老客机也能看到）。
- **F4 预加载卡住**：bulletart2 的 `startHeld` 在建房、加入、点锁定角色时一直挂着。改为只在单人且已解锁、或点联机开始时才挂起，8 秒后安全释放。
- **F5 新老版本混玩**：分不清的子弹画回旧版圆点；加可选版本戳 `bv`，不一致时提示刷新。
- **F6 联机灵魂画法**：灵魂改用新美术站立帧 + 半透明蓝色 + 漂浮。

## 4. 已定决策（D1–D24，2026-12-03）
- **D1 顺序**：记忆 → 修 BUG 和合并 → PixiJS 底座 → 画质/玩法。
- **D2–D4 文档和凭据**：
  - 文档直接推 main，推之前必须跑隐私扫描；
  - 凭据每个新会话由牵手重新上传，本文件只写「在哪、怎么用」；
  - nginx 配置用 `__SERVER_NAME__` 占位符；保留 `AGENT_README.md` 作为快照。
- **D5–D7 合并**：
  - 先合并，再打 bugfix1；
  - lobbyflow C 本版一起做；
  - 大厅 PLAN.md §10 的 Q1–Q12 全部按推荐（Q12：单人中途返回不弹确认）。
- **D8–D9 联机**：联机暂停只开菜单；灵魂用新美术站立帧。
- **D10–D12 引擎与底线**：
  - PixiJS v8，Godot 只做离线出图；
  - 玩家入口不明，先加匿名统计；
  - 性能底线：千元安卓 + 微信，第 15 波 ≥30fps；中端机 ≥50fps。
- **D13（已被 D19/D23 替代）**：原定隐藏路径 `/lab/`，现改为不用 `/lab/`。
- **D14–D17 画质和玩法**：
  - 镜头两端统一视野，保留「经典视野」开关；
  - 数值改动直接走新赛季；
  - 怪物美术：AI 草稿 + 美术精修；
  - 画质按帧率自动选档，可以手动锁定。
- **D18 服务器安全加固**：暂不动（不改 sshd、不改密码）。
- **D19–D24（2026-12-03 19:50 拍板）**：
  - **D19**：M1 不放 `/lab/`，看截图后直接走上线决策；
  - **D20**：上线时段选低峰（23:00 后或明早）；
  - **D21**：上线时若 `rooms>0`，每 2 分钟查一次最多等 30 分钟，等不到也照常部署；
  - **D22**：同意 M2 给 nginx 加 `/__perf`（返回 204，不记 IP）；部署 M2 时一起上，改前先告知牵手且先只读 `nginx -T` 核对实机配置；
  - **D23**：后续都不用 `/lab/`，大改动（如 PixiJS）上正式服默认关闭，用 `?gl=1` 试过再转默认；
  - **D24**：等 M1 上线期间在本机并行开发 M2。
- **还没回答**（M4/M5 前再问）：
  - 新赛季叫什么？要不要保留 S1 荣誉榜？
  - 美术精修由谁做、怎么交接？
- **D25–D42（2026-12-04 19:04 牵手逐题确认，v2.1 方案）**：
  - **D25** 线上 nginx 帧率日志格式已修复（见 §8）。
  - **D26/D27** WebGL 改为**按设备自动开启**（替代 D23 默认关闭）；`version.json` 远程开关 10% → 50% → 100%，由 AI 按数据推进（GL 组平均帧率 ≥ 2D 组、退回率 <5%、无新增报错，每 24 小时升一档，推进/回退都附数据告知牵手）。
  - **D28** 分三次发版：v2.0.1 流畅版（PERF3）→ v2.1.0（12 月下旬：RIG2 新特工 + 商人 + 「瑞雪迎春」+ 新春商店）→ v2.2.0（1/15 腊八前：怪物与 Boss 新画风 + 「红火新春」）。
  - **D29** 上线授权：v2.0.1 测试全绿即低峰（23:00 后）自动部署；v2.1.0 / v2.2.0 须先发截图与测试结果，牵手亲口同意。
  - **D30/D31** 角色参考图由牵手稍后提供，到图后再开画；美术关卡样张 = 全能土豆 + 独臂土豆 + 1 种小怪，先做部件系统（占位块调动作）。
  - **D32** 重绘范围：15 特工 + 商人 + 11 种怪物与 Boss；画风为原创 Q 版大头矮胖、粗黑描边、扁平赛璐璐、9 层部件（Back / Hair_Back / Body / Feet / Clothes / Face / Face_Acc / Head_Acc / Hands）。
  - **D33** 每把武器一只浮动小手球（1–2 把左右各一，3–6 把环绕），各自 360° 瞄准；独臂土豆只显示 1 只手。
  - **D34** 道具外观默认优先于皮肤，设置可切「优先显示皮肤」。
  - **D35** 2027 新春：v2.1 上线起「瑞雪迎春」，1/15 腊八切「红火新春」，2/20 元宵结束，兑换延至 2/27（除夕 2/5、春节 2/6）。
  - **D36/D37** 福气铜钱纯免费、不接真钱、只存本机；皮肤全员通用；每天 3 局约 1 周 1 件、2–3 周 1 套；老玩家成就一次性补发；货品含皮肤部件、特效、「金羊」肤色、头像框/称号、新春武器外观（只改样子不改数值）。
  - **D38** 头像框/称号在联机房间和排行榜显示：lbsrv 加可选装饰字段（先备份 SQLite，不影响分数）；联机外观/武器外观一律走可选字段。
  - **D39/D40** 所有设备跟随屏幕刷新率（高刷跑 120）；保不住先降画质，最低档仍不稳则自动锁 60；验收机型 = 中端安卓 + 微信、1080p 电脑 + 真机统计。
  - **D41** 新春 BGM/音效用网上可免费商用素材（优先 CC0），来源记录进仓库。
  - **D42** 「年兽来袭」放第二期（1 月中旬出方案，除夕前上线）。

## 5. 关键代码位置（线上 titlefx2 的 index.html 行号）
- **数据表**：`CHARACTERS` L4071、`WEAPONS` L4184、`ITEMS` L5998、`UPGRADE_POOL` L6022、`DIFFS` L6581。
- **画布与地图**：`resizeCanvas` L6624（DPR 上限 2）、`ARENA_SIZE` 1360。
- **主循环与暂停**：`update` L10487、`loop` L15659、`togglePause` L12115、`visibilitychange` L7062。
- **波次**：`startWave` L10055、`WAVE_ROSTERS` L10220、软分离 L11065。
- **绘制**：`render` L13162、`drawEnemy` L14347、`drawHandSprite` L12370、`spawnExplosion` L8804、`spawnDeathFx` L9383。
- **联机快照**：
  - 房主：`broadcastGameSnapshot` L17714（在 `update` 里每 0.04 秒发一次，房主暂停就停发）；
  - 客机：`handleClientSnapshot` L16594；
  - `cb1SnapFields` 和 `cx` L4936 / L4953。
- **其他**：灵魂和尸体绘制 `drawIn` 约 L15108；调试接口 `window.__dbg` L18195。

## 6. 性能事实（本机 SwiftShader，只能看比例）
- **第 1 波**：手机 390 视口平均 24ms/帧。
- **第 15 波**（76 只怪）：50ms/帧。
- **CPU 剖析（第 15 波）**：JS 约占主线程 3.5%（update 0.6%、render 2.4%），**原生绘制和光栅化约 96%** → 瓶颈在 Canvas2D 绘制，这是选 PixiJS 的依据。
- 剖析和探测脚本在会话 scratch 里（`probe_game.py`、`profile_game.py`）。M1 会整合进 `tools/`。

## 7. 部署（不含秘密）
- **凭据**：新会话由牵手上传凭据文件，放到 `~/.tudou_secrets/`（目录 700、文件 600）：
  - `deploy_server.env`（`SRV_HOST` / `SRV_PORT` / `SRV_PASS` / `SRV_DOMAIN`）；
  - `deploy_server_key`、`known_hosts`；
  - `forbidden_patterns.txt`（隐私扫描用的本机禁词）。
- **命令**：
  - `SECRETS=~/.tudou_secrets SRC=../release_XXX server_deploy/deploy.sh release`
  - 回滚：`deploy.sh rollback`
- **安装 nginx 配置时**，`deploy.sh install` 会用 `SRV_DOMAIN` 替换 `__SERVER_NAME__`（2026-12-03 验证：渲染结果和原配置逐字节一致）。
- **服务器布局**：`/srv/potato/releases/<时间戳>/`，`current` 和 `previous` 是软链。
- **同机还有其他业务服务**（名称和端口见本机禁词文件和私有资料）：**部署前后必须记录它的 MainPID 和 is-active，保证不变；绝对不能动它。**
- **上线后**：核对 4 点 md5（服务器文件、`.md5`、外网 HTTP、外网 HTTPS）。输出里的主机地址一律打码成 `<HOST>`。

## 8. 踩坑记录
- 补丁 bulletart / bulletart2 的基线是 titlefx2，叠到 lobbyflow 上要重新定位锚点（已由 `apply_merge_ba2_lfc.py` 解决）。
- lobbyflow B 复用 `#startBtn` 当「创建/加入房间」，点完 `state` 仍是 `'title'` → 会影响所有监听 `#startBtn` 的模块（F4 已据此修）。
- 本机 Playwright 测试要用 `webdriver=false`，否则标题开场按规则不播。
- 公开仓库的 git 历史里，初始提交 `5bcb430` 含有域名，**不重写历史**（重写有破坏性；域名本身是公开信息）。新提交一律用占位符。
- **波间商店是「走到商人处」（ShopNPC）**：波次结束后 `state` 仍是 `'playing'`，走进商人范围会**自动打开**升级 / 宝箱 / 商店界面；测试要看 `window.__shopNpc.active`，点 `#snpReady` 开下一波（`?oldshop=1` 回退旧全屏商店）。
- 无头 Chrome 里 CDP `Page.setWebLifecycleState frozen` **冻不住**房主快照；模拟「房主卡住」改用主线程忙等 3.5 秒。
- Playwright 同步版 `page.route` 处理函数里 sleep 会卡死调度；模拟慢加载改用 init script 延迟 `img.src`。
- 「96 项 regress」脚本不在本仓库（在旧工作区）；M1 起用 `tools/m1test/regress_m1.py` 等替代。
- 本机只有 2 核 7GB：浏览器测试套件必须**顺序**跑。
- 测试截图默认 PNG，进仓库前转 JPG（M1 的 37MB → 6.8MB，M2 转后 5.5MB）。
- **静态贴花层勿单独叠全屏透明画布**：Canvas2D 软渲染下会引入每帧整屏透明混合 overdraw（不降 DPR 时反而慢 21%）；应直接烘焙进地表纹理（`gradeTex` / `arenaTex` 副本）+ 9 参数视口子矩形绘制。
- **60Hz 屏 rAF 下限 16.67ms**：动态 DPR 回升门槛不能设 `<15ms`，否则 60Hz 屏永远无法回升；应设 `≤18.5ms`（约 ≥54fps）。
- **补丁锚点绝不能在行中间加 `//` 注释**：会把同一行后面的代码全部注释掉（M2 `P1` 差点注释掉 `HOLD_MS` / `STALL_MS`，被 F2 独立复测拦下）；务必整行匹配或用 `/* ... */`。
- **实机 nginx 只读核对已摸清**：`/etc/nginx/sites-available/potato` 与同机业务服务分属两个独立站点文件；`/etc/nginx/nginx.conf` 先 `include conf.d/*.conf` 后 `sites-enabled/*`；实机 `potato` 的 80/443 块比原仓库多了 `location /api/lb/`（反代 `127.0.0.1:4258`），仓库 `nginx-potato.conf` 已同步补齐。部署 M2 加 `/__perf` 时须先备份并增量插入，绝不整文件覆盖。
- **正式域名经 Cloudflare 代理**：CF 会在 `</body>` 前自动注入 1 行 `static.cloudflareinsights.com/beacon.min.js`（367B）；核对 4 点 md5 以源站文件 / `.md5` / 直连 `<HOST>` HTTP / 直连 `<HOST>` HTTPS 为准，同时对域名响应 diff 确认除该行外逐字节一致。
- **电脑端帧率不足 60 帧四大元凶（已由 `perf2` 解决）**：① `HITFX.backdrop` 在宽屏每帧 100% 触发且画两层 `(viewW+1024)×(viewH+1024)`（吃掉 1080p 第 1 波 53% 帧耗时），改为仅画露出场外 4 条窄边；② 电脑 DPR=2 撑出 500–830 万像素巨画布，改为 220 万像素预算封顶初始 DPR；③ 每帧 `updateHUD` + 血条 `transition: width` → `layoutTopBanners()` + `draw2()` 读 `getBoundingClientRect`/`clientWidth` 引发 120 帧 = 122 次强制重排，改为脏检查 + GPU `transform: scaleX()` + 事件驱动；④ `.hud-center` 常驻 `backdrop-filter: blur(4px)` 与默认 `alpha: true` 画布。
- **PixiJS v8 + SwiftShader 避坑（M3）**：① `<script src="vendor/pixi-8.23.0.min.js">` 须在 `document.head` 就绪后立即注入并设 `fetchPriority='high'`、超时 ≥25s，避免在大图解码竞争下超时；② SwiftShader 软渲染下 Playwright 默认 `page.screenshot()` 易等 rAF 静止超时，改用 CDP `Page.captureScreenshot` 且每个 WebGL 用例独立启短生命周期浏览器实例避免跨上下文 GPU 锁死；③ `index.html` 里已有 `const GFX2`（`[GODOTFX2]`），后续 M4 画质模块须命名为 `GFXM4` 避免重名。
- **2D 光照勿用全屏 `multiply` + 2D 自动化用例用本机 Chrome（M4）**：① Canvas2D 全屏 `globalCompositeOperation='multiply'` 会强制全画布回读并拖垮软渲染帧率，且在 GL 透明顶层画布上无效；应改为轻量 `source-over` 氛围层 + 局部 `lighter` 光源包围盒（GL 模式直接走 `PIXI1.ext.postSync` ADD 发光）；② Playwright 2D 用例务必用 `m1common.launch()`（`/usr/bin/google-chrome`），仅 WebGL 用例用 ANGLE SwiftShader，否则 1280×800 截图慢 20 倍以上。
- **模块注入时序与 `lobbyflow` 退回路径（M5）**：① 插在 `PERF1` 之后的模块早于 `const ITEMS` 声明，不能在 IIFE 顶层同步读 `ITEMS`（TDZ），应通过 `const ITEMS = [...];` 后的锚点延迟调用 `S2.injectItems()`；② `lobbyflow` 下单人中途点 `#quitBtn` 返回 `#lfSelect` 选角页而非 `#lfHome`，自动测 `#lbEntry` / `#cb1TaskBtn` 等主页入口前须先经 `#lfBackBtn` 回 `#lfHome`；③ `cities.json` 城市 ID 格式为 `cn-bj-beijing` / `cn-sh-shanghai`。
- **大厅按钮顺序、暂停菜单容器与客机 UI 显隐（M6）**：① `lobbyflow` 大厅 `.title-actions` 使用 CSS Grid `order`（1–4 为单人/联机/任务/设置），新增大厅按钮须显式设 `order: 5/6` 才不会挤到主按钮上方；② `#pauseOverlay` 按钮容器是 `.btn-stack`（非 `.modal-actions`）；③ 联机客机不执行 `startWave()`，联机专属控件（如 `#m6PingBtn`）须在共享渲染/帧更新里用脏检查同步显隐。
- **商店改版、更新公告与 S3 注入踩坑（v2.0.0）**：① 禁止用正则直接改 `innerHTML` 去括号（会破坏 `onerror="if(!this.dataset.fb)"` 与 `data:` URI），一律遍历文本节点（`cleanTextNodes()`）；② 手机端「特工属性」常驻判定 `fitStats()` 须检查 `.active` 并用不受 `cardSpringIn` 缩放影响的 `offsetTop`/`offsetHeight`，且在入场动画结束（340ms）后复核；③ `HAND_DRAWN_URLS` 在 `ITEMS` 之后声明，新增道具图标注册须拆出 `M7B.registerIcons()` 挂在 `const HAND_DRAWN_IMGS = {};` 之前避免 TDZ；④ 更新公告 `PN1.isLobbyIdle()` 必须同时要求 `state === 'title'`、非选角页（`data-view !== 'select'`）且无打开中的 `.lf-sheet`/弹窗，否则会在进选角页或联机房时误弹；⑤ 源站直连 HTTPS 用 Cloudflare Origin 证书，4 点 MD5 核验直连 HTTPS 需加 `-k`（公开正式域名走 CF 受信任 TLS）。
- **ssh 下发 nginx 配置时 `$变量` 会被 shell 提前展开（2026-12-04 修复）**：15:47 上线 `/__perf` 时 `log_format potato_perf '$time_iso8601 $args';` 被展开成 `' '`，导致 12/04 15:47–18:37 期间帧率日志全是空行（接口 204 正常、玩家无感）。修复：备份到 `/root/potato-perf.conf.bak-<时间戳>`，用**单引号 heredoc**（`<<'EOF'`）整段下发，写入后 `grep -F` 回读校验含 `$time_iso8601 $args`，`nginx -t` 通过再 `reload`，并用全部 running 服务的 MainPID 快照前后对比（25 个服务全不变）。**以后凡是经 ssh 下发含 `$` 的配置，必须用 `<<'EOF'` 并回读校验。** 日志里 `v=fixcheck*` 是验证用测试行，统计时忽略。
- **WebGL 双层渲染下敌弹层级（2026-12-04 23:01 已由 `release_v201` `[EBTOP]` 修复并上线）**：2D 模式敌弹画在玩家/敌人之后；GL 模式原敌弹全在下层 GL 画布，导致敌弹临近玩家或出膛时被顶层 2D 玩家/Boss 挡住。`tools/apply_ebtop.py` 在 GL 顶层 2D 画布补画可能被挡住的敌弹（优先玩家/队友 52px 内，其次 Boss/顶层精英半径+28px 内，封顶 24 颗/帧，`?ebtop=0`），并顺手修复 `PIXI1.renderFrame` 误读 `eb.fromKind`（实际字段 `eb.ek`）的真 bug。
- **S3 数值调平防回归**：用 `tools/m7test/balance_sim_s3.py`（2,160 局）校验 15 角色 D1 胜率（35–65%）与危险 0–5 曲线；此前吸血土豆 `-20%` 血量叠加 16 基础血仅 16.7% 胜率，而豆苗/站桩/和平过高（87–96%），已调至全员 37.5–62.5%、平均阵亡波次 8.15。
- **RIG2 与 CNY1 整合防坑（v2.1.0）**：① `test_audit.py` P1-6 严守 `index.html` gzip ≤ 600 KB，新大模块务必外置 JS（`rig2/rig2-bridge.js`、`cny/cny1-core.js`、`cny/cny1-audio.js`），`release_cny1/index.html` gzip 仅 554.3 KB；② `?cny1=0` 必须在 `apply()` 顶部提前返回，防止被 `THEME1.apply()` 联动调用时注入隐藏 DOM；③ 大厅红灯笼须下移至 `.best-record` 下方（`top: 46–52px`），且在 `#titleOverlay[data-view="select"]` 选角视图隐藏灯笼与春联，避免压盖角色卡片；④ 联机房 `renderLobbyCharPicker()` 与右侧选角详情 `#lfSelHead` 须同步切换 RIG2 立绘并监听 `cny_cosmetics` 图集加载完成刷新缓存；⑤ `test_perf1.py` 复测 PERF3 及之后版本须传 `M2_VER=v2.0.1-perf3`。
- **远程怪蓄力预警异常膨胀（巨型粉色/紫色/蓝色圆盘，2026-12-05 已由 `[TELFIX]` 根治）**：`index.html` 中 `spitter`/`sniper`/`ghost`/`inferno` 等敌人每帧 `en.aiTimer -= dt` 但仅在射程内重置，玩家风筝超 20s 后 `aiTimer` 跌至 `-26`；而 `anim-upgrade.js` 的 `telegraphWindow(en)` 返回 `(0.35 - t)/0.35` 未做 `[0, 1]` 钳制，导致 `w ≈ 75`、`drawTelegraph` 把原本 `5–8px` 蓄力点画成偏移 `460px`、直径 `466px`、不透明度 `1.0` 的纯粉大圆盘。`tools/apply_telfix.py` 从逻辑层将全部 9 处 `aiTimer` 递减钳制 `>= 0`，渲染层加死亡/冰冻早退、全队最近距离射程过滤与双重 `clamp(w, 0, 1)`，并将蓄力珠美化为 `4.5–7.3px` 柔和发光珠（`?telfix=0` 可一键复现对照）；另记：Arena 世界坐标中心是 `(0, 0)`、范围 `[-680, +680]`，`M1_NEW`/`M1_OLD` 环境变量不可带尾斜杠（否则 `roomcap_devserver.mjs` `new URL('//?...', 'http://x')` 报 `ERR_INVALID_URL`）。
- **PC 网页版地图中央卡顿与自动 WebGL 隐蔽黑屏坑（2026-12-05 已由 `[HITPERF]` 根治）**：① `HITFX.hitStop`（50ms / 0.25s 冷却）在密集交火中硬冻结 21.7% 帧，必须取消普通暴击硬顿帧，仅精英/Boss 击杀保留 `24ms` 轻顿帧（冷却 ≥ 0.8s）；② 原 `PERF2.wantAlpha = !on || g('gl') === '1'` 存在隐蔽缺陷——自动启用 WebGL（URL 无 `?gl=1`）时顶层 `#gameCanvas` 会被设 `{ alpha: false }` 用不透明黑画布盖住底层 `#pixiCanvas`，必须改为 `PERF2.wantAlpha || (PIXI1.st && PIXI1.st.wantGl)` 且勿在 `const PIXI1` 声明前直接引用词法变量（改用 `window.__pixi1` 防 TDZ）；③ Canvas2D 在 1080p 大屏上 `GFXM4.drawLighting` 软件 `lighter` 混合占 ~9.6ms、`HITFX` 84 万像素每帧 `cliffShade` 线性渐变/二层视差/摇草/飘尘占 ~20.9ms、怪物受击 `drawTintedFrame` 的 `source-atop` 离屏刷新开销极高——大屏跳过阈值应设 `vw * vh > 1.2e6`（保住 `1280×800` 2D 光照兼容 `test_gfx2`），怪物纯白剪影须在序列帧加载后一次性离线预烘焙（2D `rec.whiteImg` + GL `rec.pixiWhiteFrames`），彻底清零运行时离屏回退并修复 WebGL 受击闪回旧单图；④ `test_pn1.py` 校验往期公告版本号须基于页面当前 `window.__pn1.version` 在 `notes.json` 中取紧邻下一条（而非硬编码 `versions[1]`），兼容同时维护 v2.0.2 热修线与 v2.1.0 候选线。
- **手机端深层卡顿与 Safari WebGL 误杀坑（2026-12-05 已由 `[MOBPERF]` 根治）**：① `PERF3.probeGlDecision()` 原条件 `!ren || SOFT_RE.test(ren)` 在 iOS Safari / 隐私内核屏蔽 `WEBGL_debug_renderer_info` 返回空串时会把真硬件 GPU 误判成 `software_renderer` 拒用 WebGL，已改为回退读标准 `ctx.getParameter(ctx.RENDERER)` 且仅在 `failIfMajorPerformanceCaveat:true` 失败或明确命中 `SOFT_RE` 时跳过；② 手机 `390×844`/`412×915` 在 `DPR=2` 下物理像素达 132 万–151 万（超优化后 PC 1080p），且 `PERF2.allowLowStep()` 只看 CSS 面积未覆盖手机——已用独立移动端像素预算（2D `7.5e5` / GL `1.0e6`）+ 2D 团战去光影/氛围 + `@1x` 怪图（省 75% 显存）+ 波间商店空闲预烘下一场景地表 + 6 图分批预解码 + 错峰白剪影烘焙 + 进战清空 `#theme1Snow` 显存 + 零分配 `O(N)` 空间哈希软分离 + 震动 120ms/音频 12 声道节流全面提速；③ `MOBPERF.isMobile()` 严格按真实移动 UA / iPadOS 多指触控判定，保证桌面 UA 的 `m390` 历史回归（如 `test_perf1` DPR=2 断言）100% 零冲突；④ 浏览器 `performance.getEntriesByType('resource')` 默认 250 条上限会截断后加载的 `art/monsters/`，自动化验收应改用 Playwright `page.on('request')` 抓包。
- **全端与联机深度审计新挖隐蔽坑（2026-12-13 已由 `[AUDITFIX]` 根治）**：① **单人波间商人误变紫大祭司**：`revive.js` 在单人局未推进 `clock`（`clock === 0`）时会触发大祭司变形分支，已严格限定仅联机存在待复活/灵魂状态才允许变形，单人 `priestState().morph` 恒为 `0`；② **无尽 W25→26 词条弹窗期主循环二次 `finishWave()`**：`maybePromptMutation` 调 `ShopNPC.end(true)` 但未切换 `state`（仍 `'playing'`）且 `waveTime === 0`，16ms 后 `update(dt)` 重入触发二次清波发钱/扣债并在弹窗背后重开商店——已新增 `S2.isMutOpen()` 在 `update(dt)` 开头早退，弹窗前先调 `ShopNPC.resolvePending()` 防漏领升级/宝箱；③ **房主战中 WS 断开切单人遗留 AI Bot 僵尸态**：`handleHostWsLost()` 仅清 `net.conns` 时，AI Bot 队友会隐形冻结并永久锁死能量石、若房主恰好倒地会阻断 `REV.checkAllDown()`——现已遍历 `game.allies` 归还能量石至 `'ground'`、清 Bot 炮台、清 `game.allies` 并调 `REV.checkAllDown()`；④ **中继快路径 Unicode 转义绕过**：`relay-node/server.js` 快路径仅黑名单 `'"_sys"'` 可被 `"\u005fsys"` / `"\u0074o"` 绕过——现改为快路径禁绝 `"to"`、第二个 `"type"`（`indexOf('"type"', 16) === -1`）与任何 `\\u` 转义，未命中时落回 `JSON.parse` 慢路径；⑤ **原版新手教学 `tutMarkFeatured` 漏 `#shopGrid .shop-item`**：只查 `.shop-card` 导致教学商店从未高亮真实商品卡，且聚光灯 200ms 飞行期只查 `T._holes` 吞玩家首击——现同步高亮 `.shop-item`、以实时目标几何校验命中并在 `pointerdown` 同步恢复 `cv.style.pointerEvents = ''` + 单次 `tgt.click()`；⑥ **空间查询缓冲重入与历史回归脚本版本号参数化**：棱镜激光链式查询共用全局 `QUERY_BUF` 会踩坏外层循环（改独立查询缓冲）；`test_mobperf.py` / `test_hitperf.py` 已补 `--expect-ver` 参数与 `#pnHistBtn` 查往期公告，兼容后续版本零回归。
- **线上实机 `potato-relay` 含 `[ROOMCAP]` 独立功能切勿直接覆盖（2026-12-13 上线前只读核对发现）**：实机 `/srv/potato/relay/server.js`（md5 `4419027c…`，11,131 B）含 `[ROOMCAP]` 限房排队（`MAX_ROOMS=30`、`ROOM_IDLE_MS=600000`、`HEARTBEAT_MS=15000`、结算回房 `_room_back` 优先晋升、本机 `/stats` 监控），且已原生支持无 `to` 单包广播。仓库 `server_deploy/relay-node/server.js` 不含 `[ROOMCAP]`，因此**严禁直接拿仓库模板覆盖实机中继**；未来升级线上中继时必须先只读备份实机文件并基于 `[ROOMCAP]` 增量合入后单独测试再部署。另记：`ssh` 在外层 heredoc 脚本中须加 `-n` 或改为单次远程脚本，避免首个 `ssh` 吃掉外层 stdin。

## 9. 测试与统计工具（M1–v2.1）
- `tools/m1test/serve_m1.sh`：本地中继 8787 + 8091–8099 各版本预览；`roomcap_devserver.mjs` 支持任意 `release_*` 与 `/__perf` 返回 204。
- `tools/m1test/`：`repro_bugfix1.py`、`regress_m1.py`、`coop_matrix.py`、`perf_bench.py` 均支持环境变量 `M1_DOC_DIR`、`M1_NEW`、`M1_BEFORE`、`M1_OLD` 复用于后续版本。
- `tools/m2test/`：`test_perf1.py`（28 项专项，PERF3 起传 `M2_VER=v2.0.1-perf3`）、`bench_perf1.py`（手机第 15 波 + slow15 对照）、`bench_desktop.py`（电脑 1440/1920 60fps 专项）。
- `tools/m3test/`：`test_pixi1.py`（29 项 M3 专项：PixiJS WebGL 批处理与对象池、2D/GL 视觉差异、`WEBGL_lose_context`、`/__perf` gl 字段、CAM1、READ1、`?pixi1=0`）。
- `tools/m4test/`：`test_gfx2.py`（15 项 M4 专项：Q2 自动降档与锁档、11 怪物序列帧 2D/GL 绘制与死亡动画、4 场景地表烘焙、2D 局部光源、GL ADD/Bloom、FEEL2、HUD2、`?gfxm4=0`）。
- `tools/m5test/`：`balance_sim.py`（S1 vs S2 平衡模拟）、`test_lbsrv_s2.py`（6 项 lbsrv S1/S2 隔离）、`test_s2.py`（14 项 M5 专项）。
- `tools/m6test/`：`test_lbsrv_daily.py`（6 项 `/api/lb/daily` 3 次上限/防作弊/周榜隔离）、`test_m6.py`（11 项 M6 专项：每日挑战、图鉴与徽章、30 项成就页签、联机战术标记、`?m6=0`）。
- `tools/icon1test/`：`no_emoji.py`（手机 390 + 电脑 1280 全界面 DOM + Canvas 零违规 emoji 守卫）。
- `tools/m7test/`：`test_compat.py`（8 项老内核无 `roundRect` 兼容）、`test_audit.py`（9 项每日计分对齐/周榜隔离/50 局双 RNG 确定性/首屏 4G 体积）、`test_pn1.py`（10 项木牌三态公告与 `version.json` 轮询）、`test_theme1.py`（8 项冬季日期窗口/设置与远程开关/战斗零开销）、`test_ta_shop2.py`（7 项艺术字与商店改版/手机常驻三行属性/桌面 880px）、`test_m7a.py`（7 项前期缓坡/单人 2×/DPS 浮层）、`test_m7b.py`（5 项 8 标签 6 件质变与 20 原创道具图标）、`test_m8_s3.py`（8 项 15 角色规则/6 新立绘/危险 0–5/旧星迁移/辅助滑块/大嗓门 W15 性能）、`balance_sim_s3.py`（2,160 局 S3 平衡模拟）、`test_lbsrv_v2.py`（10 项 S3/危险 0–5/辅助禁榜/每日 `mutId` 计分/D38 头像框称号白名单）。
- `tools/perf3test/test_perf3.py`、`test_ebtop.py`、`test_telfix.py`、`test_hitperf.py` & `test_mobperf.py`：v2.0.1 流畅版 16 项 + WebGL 敌弹置顶 7 项 + `[TELFIX]` 6 项 + `[HITPERF]` PC/受击动画 8 项 + `[MOBPERF]` 手机 390/412 深度提速/Safari WebGL 防误杀/`@1x` 怪图/空闲预烘/空间哈希网格/清晰度并排对照图 7 项专项（均支持 `--expect-ver`）。
- `tools/apply_auditfix.py`（`tools/auditfix_src/auditfix-core.js`）& `tools/auditfixtest/`（`test_coop_e2e.py` 28 项 + `test_solo_e2e.py` 27 项）：`[AUDITFIX]` 可复现补丁链生成器（`release_v202_m` → `release_v203`）与双端/3 人联机、中继/榜单后端并发、单人全流程及横竖屏/WebGL/教学深度闭环 E2E 套件。
- `tools/gen_rig2_manifest.py`、`tools/rig2_cut.py`、`tools/apply_rig2.py`、`tools/rig2test/check_parts.py` & `test_rig2.py`：RIG2 9 层部件设定表生成、贴身服装提取、补丁构建与 21 组资产质检 + 14 项运行时专项。
- `tools/apply_cny1.py`、`tools/cny1test/test_cny1.py` & `color_guard.py`：2027 丁未羊年两段主题/纯免费新春商店/武器外观/D38 头像框称号补丁构建 + 16 项功能专项 + 8 组 P1-④ 功能色对比度守卫。
- `tools/apply_telfix.py`、`tools/apply_hitperf.py`（`tools/hitperf_src/hitperf-core.js`）& `tools/apply_mobperf.py`（`tools/mobperf_src/mobperf-core.js`）：`[TELFIX]` / `[HITPERF]` / `[MOBPERF]` 可复现补丁链生成器（`release_v201` → `release_v202` → `release_v202_hp` → `release_v202_m`）。
- `tools/build_patchnotes.py`：由 `patch_notes/notes.json` 生成 `version.json`（含 `glRollout`）并校验玩家可读文案格式。
- `tools/perf_report.py`：解析本地或 SSH 只读拉取的 `potato_perf.log` 生成帧率汇总与 D27 WebGL 灰度放量判定报告。
- 语法检查：`node tools/syntax_check.mjs <index.html>`。

## 10. 变更日志
- 2026-12-13 23:20 北京时间：**`v2.0.3` 联机与全端深度审计修复版（`release_v203`，md5 `397a459b…`）正式低峰上线全绿**。按牵手亲口批准「上线」执行：① 上线前只读核对确认 `healthz ok rooms=0`、同机共存服务 HTTP 200，并发现实机 `/srv/potato/relay/server.js` 含独立 `[ROOMCAP]` 排队功能且原生支持无 `to` 广播，遂按最小风险原则仅切换前端静态包、零触碰中继与榜单进程；② 23:13 北京时间经 `server_deploy/deploy.sh release` 部署至 `/srv/potato/releases/20261213-151307`，`previous` 指向 `release_v202_m`（`/srv/potato/releases/20261205-105549`，md5 `e713c6cb…`，可 1 秒回滚）；③ 上线后校验 4 点 MD5 与公开正式域名全逐字节一致（`397a459b…`）、`/version.json`（`ver: "2.0.3", theme: "winter", glRollout: 0.1`）、`/auditfix/auditfix-core.js`（200, `23,967 B`, md5 `dc34d4a5…`）、`/mobperf/mobperf-core.js` 与 `/hitperf/hitperf-core.js` 200、`/__perf` 204、`/api/lb/health` `ok: true, season: 3`、全部 26 个运行中系统服务（含 `nginx`、`potato-relay`、`tudou-lbsrv` 及同机业务服务）MainPID diff 为 0 且同机业务服务 HTTP 200；④ 正式域名 Playwright 实机冒烟 **8/8 全绿**（手机 390 iPhone UA 自动弹出 v2.0.3 更新简报、Esc 关闭进冬季大厅、开战自动 DPR 1.51 且 `priestMorph=0`；电脑 1280 大厅、正式服 `/ws` 联机建房连通并优雅退房恢复 `rooms=0`、开战正常；6 张实机截图全部人工肉眼复核；0 `pageerror`、0 `console.error`、0 个 4xx/5xx）。
- 2026-12-13 22:08 北京时间：**`[AUDITFIX]` 联机与全端深度审计修复落地 `release_v203`（v2.0.3 候选版，md5 `397a459b…`，gzip 573 KB，4G 首屏 3.61s，严守 D29 未部署）**。按牵手「全部按推荐做」批复并经多子 Agent 分维度独立审计 + 3 轮交叉复审迭代，基于冻结线上版 `release_v202_m` 经 `tools/apply_auditfix.py`（外置 `tools/auditfix_src/auditfix-core.js`）产出 `release_v203`，同步加固 `server_deploy/relay-node/server.js` 与 `lbsrv_build/server/lb_server.py`：① **联机与中继**：单包广播零重复发包（326/184/88 帧 `snap_with_to=0`）、断线立清幽灵与残留炮台并保持固定槽位配色、3 人房主迁移重置 `lastSnapSeq` 零冻结、`handleHostWsLost` 清理 AI Bot/Bot 炮台并归还能量石防僵尸态、客机实时同步刷怪预警红叉（`sn.spn`）与无尽血量及 T4 不降阶、准备锁禁刷钱（Q3-A）、中继 64KB 上限/300/s 踢出/`cf-connecting-ip`/快路径禁重复 `"type"` 与 `\u` 注入、榜单并发幂等/防伪日期/16KB 上限/单 SQL JOIN+TTL 缓存及每日挑战不覆写未传装饰；② **战斗与物理**：高速子弹 CCD 防穿墙、独立空间查询缓冲防棱镜激光重入、队友开火与房主被动隔离、近战砍树蓄电电容守卫、贴墙炮台回夹出膛、裂变子怪破土保护、极低负移速钳制 `≥30%`、原始 6 件满血吃果不扣血、和平土豆队友零武器与放生结算；③ **商店与操控状态**：独臂土豆 1 槽升阶/替换（Q2-A）、T4 回收防 `NaN`、宝箱防重入双连点、根除无尽 W25→26 词条弹窗二次 `finishWave()`、修好单人商人误变紫大祭司、多层弹窗单次 `Esc` 不穿透、开店不误冲刺与自动降 1×、连续重开两局零残留与念咒音必停、修好新手教学 `tutMarkFeatured` 漏 `.shop-item` 与聚光灯吞首击；④ **性能与渲染**：掉落物 180 无损合并、飘字对象池真复用、主角朝左武器反镜像、手机双横屏 `640×360`/`844×390` 与竖屏 `390×844` 零遮挡重叠、隐私模式 0 崩溃、WebGL 回退 2D 彻底释放显存；⑤ **全量验收全绿**：4 位独立只读子 Agent 对最终 MD5 `397a459b…` 全部签发 **`4/4 VERDICT: PASS`**，全新双端/单人闭环 **55/55** + 23 组历史零回归 **258/258 + 2,160 局 S3 平衡模拟全绿（总计 313/313 PASS）**，手机 390/412 2D 降耗 **57.1%/57.3%**、PC 1080p 中央 2D 降耗 **39.1%**、冻结帧 **0%**、对比线上 `release_v202_m` 双向联机 **20/20**、全程 0 `pageerror`/0 `console.error`/0 HTTP 4xx/5xx，17 张实机 JPG 全部肉眼核验归档至 `docs/v203_build/README.md` 与 `regress_summary.json`，待牵手审阅截图与数据后亲口拍板是否低峰上线。
- 2026-12-05 19:01 北京时间：**`v2.0.2` 全端流畅完整热修版（`release_v202_m`，md5 `e713c6cb…`）正式低峰上线全绿**。按牵手亲口批准「上线 v2.0.2 看低峰直接上」执行：① 上线前先只读拉取 `v2.0.1` 匿名帧率基准（4 条 2D 样本均 33.0fps，8 核大屏 W5-9 仅 40–43fps），并核认 `healthz ok rooms=0`、同机业务服务 HTTP 200；② 18:56 北京时间经 `server_deploy/deploy.sh release` 部署至 `/srv/potato/releases/20261205-105549`，`previous` 指向 `release_v201`（`/srv/potato/releases/20261204-150103`，md5 `e7ad7050…`，可一键回滚）；③ 上线后校验 4 点 MD5 与公开正式域名全逐字节一致（`e713c6cb…`）、`/version.json`（`ver: "2.0.2", theme: "winter", glRollout: 0.1`）、`/mobperf/mobperf-core.js` 与 `/hitperf/hitperf-core.js` 均为 200、`/__perf` 204、`/api/lb/health` `ok: true, season: 3`、除本次 SSH 会话 `user@0.service` 外全部 25 个运行中系统服务（含 `nginx`、`potato-relay`、`tudou-lbsrv` 及同机业务服务）MainPID 零变动且同机业务服务 HTTP 200；④ 正式域名 Playwright 实机冒烟 **8/8 全绿**（手机 390 iPhone UA 自动弹出 v2.0.2 更新简报、声音设置「高速渲染」三态切换生效、开战自动 DPR 1.51；电脑 1280 公告/大厅/战斗正常；6 张实机截图全部人工肉眼复核；0 `pageerror`、0 个 4xx/5xx）。
- 2026-12-05 17:20 北京时间：**`[MOBPERF]` 手机端深度流畅优化落地 `release_v202_m`（v2.0.2 全端流畅完整热修版，md5 `e713c6cb…`，gzip 554.1 KB，4G 首屏 3.41s，严守 D29 未部署）**。按牵手「全部按推荐做」批复（手机真硬件 GPU 默认开 WebGL + 2D `7.5×10⁵` / GL `1.0×10⁶` 像素预算 + 合并进 v2.0.2 一次交付），新增外置模块 `tools/mobperf_src/mobperf-core.js`、可复现补丁 `tools/apply_mobperf.py` 与专项测试 `tools/perf3test/test_mobperf.py`，基于冻结的 `release_v202_hp` 产出 `release_v202_m`：① 手机 2D 物理像素预算收口（`390×844` → `DPR 1.51`、`412×915` → `DPR 1.41`，WebGL → `1.0×10⁶`）+ 2s/22ms/3s 快降档 + `0.9` 千元机兜底 + 波间商店绝不误回升；② 修复 iOS Safari / 隐私内核屏蔽 `WEBGL_debug_renderer_info` 返回空串误判 `soft_gpu` 的 Bug，真显卡手机默认开启 WebGL（保留 3s 自动退 2D、`glRollout=0` 远程熔断与「高速渲染」开关）；③ 手机 2D 团战跳过全屏 `lighter` 光照与云影/光柱/烟雾/84 万像素渐变，`ENEMYANIM`/`HITFX`/`BOSSANIM` 优先 `@1x`（省 75% 显存）；④ 波间商店空闲预烘下一场景地表（淡入缩至 0.40s）+ 6 图分批预解码 + 错峰白剪影烘焙 + 进战清空 `#theme1Snow` 显存，根除 200ms+ 尖刺；⑤ 敌群软分离升级零分配 `O(N)` 空间哈希网格、2D 粒子免描边、摇杆 `pointerdown` 缓存 rect + `pointermove` passive、震动 120ms 节流、音频 12 声道全局保护；⑥ 全套 16 个零回归套件新鲜独立实测 **206 / 206 PASS + 2,160 局平衡模拟 PASS**（手机 390/412 稳态 2D 降耗 **51.6%–56.8%**、冷切场景口径降 **65.6%** / p95 降 **76.5%**、PC 2D 降 **23.5%**、冻结帧 **0%**、对比线上 `release_v201` 双向联机 20/20、0 `pageerror`），390×844 清晰度并排对照图与公告截图均人工肉眼复核并归档至 `docs/v202_m_build/README.md`，待牵手看过对照图与数据后亲口批准上线。
- 2026-12-05 15:22 北京时间：**`[HITPERF]` PC 网页版地图中央提速 + 怪物命中动画重塑落地 `release_v202_hp`（v2.0.2 热修完整版，md5 `6a20702c…`，gzip 552.4 KB，严守 D29 未部署）**。按牵手批复（方案 B 单打 v2.0.2 热修 + 取消普通暴击硬顿帧/精英 Boss 保留 24ms 轻顿帧 + 真显卡 PC 默认开 WebGL &「高速渲染」开关），新增外置模块 `tools/hitperf_src/hitperf-core.js`、可复现补丁 `tools/apply_hitperf.py` 与专项测试 `tools/perf3test/test_hitperf.py`，基于冻结的 `release_v202` 产出 `release_v202_hp`：① 取消 `HITFX.hitStop` 50ms 与普通暴击击杀 22ms 硬冻结（密集交火冻结帧 **21.7% → 0.0%**），精英/Boss 击杀保留 `24ms` 轻顿帧（冷却 ≥ 0.8s）；② 真显卡 PC 默认自动开启 WebGL（修复原无 `?gl=1` 时 `#gameCanvas` 缺少 `alpha: true` 盖成黑屏的隐蔽缺陷，保留 3s 自动退 2D 与远程熔断），设置与暂停菜单新增「高速渲染：自动 / 开启 / 关闭」（`tudou_gl_pref_v1`），GL 模式无叠加普通怪跳过空转 2D 外壳；③ PC 2D 大屏（1080p）收口像素预算至 `1.35e6` 并跳过软件 `lighter` 光晕（`>1.2e6`）/ 84 万像素每帧 `cliffShade` / 二层视差 / 中央过绘，地图中央 2D 帧耗时实测 **62.04ms → 48.69ms（-21.5%）**；④ 怪物序列帧离线一次性预烘焙纯白剪影（2D 0 次离屏 `source-atop` 回退、WebGL 不再闪回旧单图）+ 56/72ms 时间无关轮廓闪光 + 入射方向弹退/面积守恒挤压/轻歪头阻尼回正 + 64 槽接触点 3 尖刺火花 / 暴击 4 角金白交叉星芒；⑤ 全部 15 套零回归新鲜独立复测 **199 / 199 PASS + 2,160 局 S3 平衡模拟 PASS**（含对比线上 `release_v201` 双向联机 20/20、0 `pageerror`、0 静态 4xx/5xx），3×4 受击连拍图与设置/暂停/公告截图均人工肉眼复核并归档至 `docs/v202_hp_build/README.md`，待牵手看过实测图与数据后亲口批准上线。
- 2026-12-05 12:48 北京时间：**`[TELFIX]` 战场巨型粉色圆盘 Bug 标本兼治修复并完成双线出品与独立全量复测全绿（`release_v202` v2.0.2 热修 + `release_v210` v2.1.0 候选，严守 D29 均未部署）**。① 100% 实锤定位牵手截图里的直径 467px 纯粉实心圆盘（`#f472b6`）为 `spitter` 射程外久留 `aiTimer` 负漂（`-26`）叠加 `anim-upgrade.js` `telegraphWindow` 未钳制 `[0, 1]` 引发 75 倍线性膨胀（同步清除 `sniper` / `ghost` / `inferno` / `healer` / `boss` / `mut_danmaku` 同类雷区）；② 新增 `tools/apply_telfix.py`（逻辑层全部 9 处 `aiTimer >= 0` + 渲染层死亡/冰冻早退、联机兼容最近目标射程过滤、双重 `clamp(w, 0, 1)`、`4.5–7.3px` 柔和发光蓄力珠，`?telfix=0` 一键对照）与 `tools/perf3test/test_telfix.py`，并更新 `patch_notes/notes.json` v2.0.2 修复说明；③ 产出 `release_v202`（md5 `f3034b27…`，gzip 550.2 KB，本机 **130/130 PASS**，对比线上 v2.0.1 双向联机 20/20）与 `release_v210`（md5 `854af511…`，gzip 554.8 KB，本机新鲜实测 **178/178**、累计 **254/254 + 21/21 质检 + 2,160 局平衡模拟全绿**，对比线上 v2.0.1 双向联机 20/20），修前 467px 粉盘 vs 修后柔和蓄力珠实机并排对照图已人工复核归档至 `docs/v202_build/README.md` 与 `docs/v21_build/README.md`，待牵手看图拍板决定先上 `v2.0.2` 还是直接上 `v2.1.0`。
- 2026-12-05 00:22 北京时间：**v2.1.0 候选（`release_cny1`，md5 `fba147de…`，gzip 554.3 KB）本机出品与全量独立复测 100% 全绿（严守 D29 未部署、未动线上 `lbsrv`）**。基于线上 `release_v201` 经 `tools/apply_rig2.py` → `tools/apply_cny1.py` 完整交付：① RIG2 9 层贴身部件系统全面上线全员 15 特工 + 商人 + 16 局内道具叠穿 + D33 浮动小手球 + D34 优先道具/皮肤开关 + P1-①/②/③ 脚底原点/平滑步态/2D+GL 零分配 y 排序与影子垫底/暴击飘字弹跳 + 联机可选 `ap`/`eq`；② CNY1 2027 丁未羊年两段主题（瑞雪迎春 / 红火新春 / 除夕烟花夜与铜钱 ×2 / 兑换延展）+ 纯免费新春商店（8 分页实时试穿、老玩家成就补发、吉羊套餐赠金色烟花拖尾、金羊肤色、红包/爆竹纯外观子弹零数值差）+ D38 联机房/排行榜头像框与称号（含本地 `lbsrv_build` 白名单升级）+ D41 原创五声音阶新春 BGM 与兑换音效 + P1-④ 低对比暖褐地表暗纹；③ 本机全量复测 **248/248 + 21/21 部件质检 + 2,160 局平衡模拟全绿**（含 `release_cny1` vs 线上 `release_v201` 双向联机 20/20、P1-④ 8/8 敌弹 ΔE 73.1–86.6、0 pageerror、0 违规 emoji），全套实机截图经肉眼复核并精修 5 处细节后归档至 `docs/v21_build/README.md`，待牵手看图亲口批准后再上线。
- 2026-12-04 23:12 北京时间：**v2.0.1（`release_v201`，md5 `e7ad7050…`）正式低峰上线全绿 + RIG2 全量 21 组贴身部件资产量产过检**。① `tools/apply_ebtop.py` 基于 `release_perf3` 补齐 WebGL 敌弹置顶（`[EBTOP]`，`?ebtop=0`）并修好 `PIXI1` 敌弹字段 bug；本机 208/208 + 2,160 局平衡模拟全绿；23:01 CST 低峰（`rooms=0`）部署至 `/srv/potato/releases/20261204-150103`，`previous` → `release_v2_s3`，4 点 MD5 一致、全部 25 个运行中服务（含同机业务服务）MainPID 未变、正式域名 Playwright 冒烟 6/6 全绿（0 pageerror、0 4xx/5xx）。② 按牵手批复 Option B（共享统一光头身体 + 模板贴身重画 + 10% 露小肚皮）完成全部 15 特工 + 商人 + 羊年皮肤 + 16 道具外观 + 新春大厅装饰共 21 组资产并升级 `rig2/potato-rig2.js` 与 `check_parts.py`，达成 **21/21 ALL PASS（0 errors）**，即将整合 `release_rig2` 与 `release_cny1`（v2.1.0 仅本机出品与复测，严守 D29 不上线）。
- 2026-12-04 21:40 北京时间：评审外部「6 模块视觉/打击感规范」（标题 Godot 4）。对照 `release_perf3` 约 70% 已实现；不采纳换引擎/单图角色/过猛数值；发现 P0「GL 模式敌弹被玩家/Boss 盖住」，建议并入 v2.0.1 再上线；P1（RIG2 脚底原点+平滑过渡、敌人 y 排序+影子垫底、暴击飘字弹跳、新春功能色保护）拟入 v2.1.0。待牵手拍板，未改代码、未动服务器。
- 2026-12-04 20:32 北京时间：**v2.0.1 流畅版（`release_perf3`，md5 `860e04fe…`）本机出品全绿 + RIG2 美术关卡样张就绪**。① `tools/apply_perf3.py` 基于 `release_v2_s3` 产出 `release_perf3`（自动 WebGL 10% 灰度放量 + 3s 自检 + `version.json` `glRollout` 远程熔断、p99/长帧/刷新率/画质/角色/退回原因遥测、暂停与设置双开关、左下角无遮挡实时帧率胶囊、234 贴图开战预解码、合并 `ANIMFW` 心跳与 `cb1Loop` 多余 rAF、swap-and-pop + 对象池 + `TANum` 13 字形条 + 低血红晕缓存 + 战中核心存档零写盘 + D39 高刷自适应与 60fps 稳锁）；独立复测 **201/201 + 2,160 局平衡模拟全绿**、0 pageerror、0 静态 4xx/5xx（未上线，按 D29 待低峰 23:00 后或牵手同意）。② 按牵手批准的参考图方案产出美术关卡 4 组设定表（共享身体基准 + 全能土豆 + 独臂土豆 + 追击小怪），经 `tools/rig2_cut.py` + `tools/rig2test/check_parts.py` 全部 PASS（0.0% 白边，单角色 `@2x` 图集 27–48KB），并用 `rig2/potato-rig2.js` 渲染出 7 态连拍与手机 390/电脑 1280 实机比例预览待牵手验收。
- 2026-12-04 18:38 北京时间：**修复线上帧率统计日志格式**（牵手批准）。`/etc/nginx/conf.d/potato-perf.conf` 恢复为 `log_format potato_perf '$time_iso8601 $args';`，`nginx -t` 通过后 reload；本机与正式域名 HTTPS 各发 1 条测试上报均 204 且已正确落日志；nginx / relay / lbsrv active，全部 25 个运行中服务 MainPID 前后一致。v2.1 方案（PERF3 60 帧 + RIG2 9 层部件角色 + CNY1 羊年新春/新春商店）正在与牵手逐项确认。
- 2026-12-04 17:23 北京时间：**v2.0.0 冬季新赛季全量版（`release_v2_s3` + `lbsrv` S3）正式上线**。按牵手「7 份方案全部按推荐，好了自动部署」授权，基于 `release_m6` 依次建成可复现补丁链并上线至 `/srv/potato/releases/20261204-091615`（md5 `3b5fb0ef…`），`previous` 指向 `release_hotfix1`（`20261204-074727`，md5 `ccff9955…`，可一键回滚）；`lbsrv` 备份旧 SQLite 后升级至 `season: 3` 并自动迁移表结构。上线前本机复测 **239 项 + 2,160 局 S3 平衡模拟全绿**、0 pageerror；上线后 4 点 MD5 全一致、`/version.json` / `/__perf` 204 / `/api/lb/health`（`season: 3`）/ `/fonts/ta-num.woff2` 全部生效、同机业务服务 MainPID 未变、`healthz ok rooms=0`、正式域名 Playwright 冒烟 7/7 通过（0 pageerror、静态资源 0 个 4xx/5xx）。同步完成 `AGENTS.md`（P2-6）与 `docs/v2_build/README.md` 归档。
- 2026-12-04 15:47 北京时间：**Stage 1 热修先行上线**。`release_hotfix1`（md5 `ccff9955…`：老内核 `roundRect` 兼容补丁 + 渲染异常保护）上线至 `/srv/potato/releases/20261204-074727`，同步在线上 nginx 增量启用 `/__perf`（204、无 IP 日志），同机业务服务 MainPID 未变。
- 2026-12-04 14:19 北京时间：M6 长线留存 `release_m6`（md5 `fe241518…`）与 `lbsrv_build/server/lb_server.py` `/api/lb/daily` 本机出品，**至此 M3–M6 全线开发与独立复测完成**。基于 `release_s2` 增量叠加 B5.1（每日挑战确定性 Mulberry32 种子/每日 3 次上限/独立 `daily_runs` 表）、B5.2（15 怪/19 武器/28 道具特工图鉴与集齐皇冠/星章/宝石装饰徽章）、B5.3（「特工任务」弹窗内嵌 30 项成就页签）、B6（联机战术标记 `m6_ping` 双向同步 + 手机端 `#m6PingBtn` + 桌面右键打点）。本机复测 **136 项 0 失败**（lbsrv daily 6/6、lbsrv S2 6/6、M6 专项 11/11、M2 专项 28/28、回归 52/52、联机矩阵 20/20、电脑 60fps 13/13）。**未上线、未动服务器。**
- 2026-12-04 13:57 北京时间：M5 新赛季玩法 `release_s2`（md5 `646afb3b…`）与 `lbsrv_build/server/lb_server.py` S2 升级本机出品。基于 `release_gfx2` 增量叠加 B1（5 种战术编队/8 种波次事件/软分离 0.58 + 30% 绕侧 AI）、B2（精英 6 词缀 + 联机第 7 项可选同步）、B3（8 把 T4 武器进化每局上限 2 把 + 8 件机制道具）、B4（Boss 三阶段 + 无尽第 21 波起 3 选 1 全局词条 + lbsrv 旧库自动补 `season`/`endless_wave` 与 S1/S2 榜隔离，复核维持 `WEEKLY_CAP=300000`）。本机复测 **121 项 0 失败**（2,160 局平衡模拟 PASS、lbsrv S2 6/6、M5 专项 14/14、M2 专项 28/28、回归 52/52、联机矩阵 20/20）。**未上线、未动服务器。**
- 2026-12-04 13:43 北京时间：M4 画质与动画 `release_gfx2`（md5 `fa34f2e6…`）本机出品。基于 `release_pixi1` 增量叠加 Q2 自动画质三档（`#pauseQualBtn` 锁档持久化）+ `art/monsters/` 11 种怪物 3 动作 `@1x/@2x` 序列帧（2D 与 PixiJS WebGL 共用，GL 第 15 波 + ADD/Bloom 仅 **2 Draw Calls**）+ 4 场景差异地表烘焙与轻量局部光源 + 打击感二期（方向受击/碎裂/慢动作/`#pauseVibBtn`）+ HUD2 屏外指示与 Boss 阶段刻度。本机复测 **115 项 0 失败**（M4 专项 15、M2 专项 28、回归 52、联机矩阵 20）。**未上线、未动服务器。**
- 2026-12-04 13:18 北京时间：M3 引擎底座 `release_pixi1`（md5 `4c5eb69a…`）本机出品。基于 `release_perf2` 增量叠加本地 `vendor/pixi-8.23.0.min.js` + `atlas/m3_world_0.webp`（89 帧单图集）+ 双层 WebGL 渲染层（D23 默认关闭，`?gl=1` 启用，第 15 波仅 **1 Draw Call**，5 重安全回退）+ CAM1 统一视野（`#pauseViewBtn` 持久化）+ READ1 可读性降噪。本机复测 **142 项 0 失败**（M3 专项 29、M2 专项 28、回归 52、联机矩阵 20、电脑 60fps 专项 13）。**未上线、未动服务器。**
- 2026-12-03 23:10 北京时间：M2 增强版 `release_perf2`（md5 `e5450a48…`）本机出品。解决牵手反馈的「电脑端不足 60 帧」4 大根因（`HITFX.backdrop` 外框裁剪、220 万像素预算 DPR、HUD 脏检查与血条 `transform: scaleX()` 消除 98% 强制重排、主画布不透明 + 大屏敏锐轻档）。本机复测 **175 项 0 失败**（电脑专项 13、手机性能 2、M2 专项 28、F1–F6 60、回归 52、联机矩阵 20），电脑 1080p/1440p 降耗时 54%–87%。同步完成实机 nginx 只读核对与仓库 `nginx-potato.conf` 补齐 `/api/lb/`，并出具 M3（PixiJS v8）详细方案。**未上线、未动服务器。**
- 2026-12-03 21:11 北京时间：**M1 正式上线**。`release_bugfix1`（md5 `6faa2bd2…`）部署至 `releases/20261203-130732`，`previous` → `releases/20261203-110428`（titlefx2，可一键回滚）。源站 4 点 md5 一致、同机业务服务 MainPID 未变、`healthz ok rooms=0`、正式域名 Playwright 冒烟 7/7（0 pageerror、静态资源 0 个 4xx/5xx）。
- 2026-12-03 20:55 北京时间：M2 本机出品。`release_bugfix1`（6faa2bd2）→ `release_perf1`（6756fb10，28 锚点，perfhud / 动态 DPR / 贴花烘焙+视口裁剪 / `/__perf` 匿名上报），新增 `server_deploy/nginx-potato-perf.conf`、`tools/perf_report.py`、`tools/m2test/`、`docs/perf1_build/`。本机复测 161 项 0 失败（M2 专项 28、性能 2、F1–F6 复现 59、回归 52、联机矩阵 20），第 15 波平均帧间隔降 49.9%（66.22 → 33.16ms）。记录决策 D19–D24。**未上线、未碰服务器。**
- 2026-12-03 19:40 北京时间：M1 出品。`release_merged_v1`（d47c4c5f）→ `release_bugfix1`（6faa2bd2，F1–F6，22 处标记）。本机复测 133 项 0 失败（复现 59、回归 52、联机矩阵 20、性能 2），两种视口 0 pageerror。新增 `.gitignore`、`docs/bugfix1_build/`、`tools/m1test/`。**未上线、未放 /lab/。**
- 2026-12-03 18:40 北京时间：M0 完成。新增 MEMORY.md、AGENTS.md、`tools/privacy_scan.py`；nginx 配置的域名改为占位符；`deploy.sh` 支持 `SECRETS` 和 `SRV_DOMAIN`。本机 Skill `tudou-agent-memory` 已保存。

