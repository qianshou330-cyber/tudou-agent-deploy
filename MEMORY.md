# 《土豆特工》项目长期记忆（MEMORY.md）

> 新会话或上下文被压缩后，**先 `git pull`，再完整读完本文件和 [AGENTS.md](AGENTS.md)**，然后再动手。
> 有新结论、踩到新坑、出了新版本、上线或回滚之后，**马上更新本文件**，提交并推送到 main。
> 本文件公开：**不写**服务器地址、域名、密码、私钥、token、LB 密钥，也不写同机其他服务的名称。
> 最后更新：2026-12-03 18:40 北京时间

## 1. 项目一句话
- **是什么**：ALLIN 科技的 H5 生存射击游戏，手机竖屏为主，电脑也能玩。
- **结构**：单文件 `index.html`（约 1.9 万行、3.8MB），外加动画、音效、特效等静态资源。
- **联机**：最多 4 人。**房主浏览器做权威模拟，服务器只转发 WebSocket**（Node 中继 `potato-relay`，nginx 反代 `/ws`、`/region`）。
- **排行榜**：城市榜后端 `lbsrv_build/server/lb_server.py`（`tudou-lbsrv`，SQLite，按 `week_id` 分周）。
- **用户**：牵手。只有牵手能批准上线、确定范围和文案。

## 2. 版本现状

| 项 | 值 |
|---|---|
| ★ 线上 | `release_animfw4e_titlefx2`，md5 `3f05d9cca10267349236b0c2c571cc22`（服务器上 `current` → `releases/20261203-110428`） |
| 回滚目标 | `release_bossanim_live`，md5 `85088e2b0e0934d459bcfe6e2ad58a65`（服务器上 `previous` → `20261202-201933`） |
| 最近一次只读巡检 | 2026-12-03 18:10 北京时间：md5 四点一致（文件、`.md5`、外网 HTTP、外网 HTTPS）；nginx / relay / lbsrv 都是 active；healthz 为 `ok rooms=0` |

**未上线候选**（都从 titlefx2 分叉，还没合并）：

| 候选 | md5 | 状态 |
|---|---|---|
| cityfix（城市榜返回） | `dca1ef22dcd8ff65b4d5a6cc18f08d12` | 程序2 复测通过；修复已包含在 lobbyflow A |
| bulletart → bulletart2（子弹美术） | `bc311264…` → `7e8657218d4308673f1f6a28002d55f0` | 补测未完成（联机配对、DPR） |
| lobbyflow A（大厅：单人 / 建房联机） | `6f4bc698d446a906fe52c479e0671416` | 程序自测通过；已含 cityfix C1 和防拖拽 |
| lobbyflow B（联机路径、暂停退房） | 脚本 `tools/apply_lobbyflow_b_on_lobbyflow.py` | 还没定稿出品 |
| lobbyflow C（`tudou_agent_lastsel_v1`、按钮文字「回到大厅」） | — | 没做（已定：并入 M1） |

美术资源：子弹和弹壳切图在 `art_bullets_shells/final/`，整组 md5 `4813d505c17ccc8cf06fe18fb8c58a8f`。

## 3. 总路线（2026-12-03 牵手批准的总开发方案）

| 里程碑 | 内容 | 产出 | 状态 |
|---|---|---|---|
| M0 | 记忆 Skill + 本文件 + AGENTS.md + nginx 域名占位符 + `tools/privacy_scan.py` | 文档 | ✅ 2026-12-03 |
| M1 | 合并候选（lobbyflow A→B→C、bulletart→2）+ bugfix1（F1–F6） | `release_bugfix1` | ⏳ 下一步 |
| M2 | 匿名帧率统计（nginx `/__perf` 返回 204，日志不含 IP）+ 免引擎快赢（perfhud、动态 DPR、静态层缓存） | `release_perf1` | 待办 |
| M3 | PixiJS v8 渐进式 WebGL 渲染层（双层画布，`?gl=0` 回退）+ 镜头缩放（保留「经典视野」）+ 可读性 | `release_pixi1` | 待办 |
| M4 | GL 画质自动档位（低/中/高）+ 怪物序列帧（AI 草稿 → Godot 离线 → 美术精修） | `release_gfx2` | 待办 |
| M5 | 新赛季玩法：编队、词缀、武器进化、Boss 二阶段、无尽规则；周一 00:00 上线，lbsrv 加 `season` | `release_s2` | 待办 |
| M6 | 留存：每日挑战、图鉴、成就 | — | 新赛季后再定 |

### bugfix1 内容（M1）
- **F1 低帧率慢动作**：`loop()` 里 `dt` 封顶 0.05，导致低于 20fps 时游戏变慢。改成帧间隔切片：每片 ≤0.05 秒、总共 ≤0.2 秒。开关 `?dtfix=0`。
- **F2 联机暂停**：
  - 现状：房主暂停或切到后台会冻住全房；客机的暂停菜单会被快照里的 `st===1` 立刻关掉。
  - 改法：联机时只开菜单、不暂停；客机超过 1.5 秒没收到快照就显示提示横幅。
- **F3 客机看不到火箭溅射和自爆爆炸**：在这两处补上 `cb1NetFx`（复用已有的 `cx` 字段，老客机也能看到）。
- **F4 预加载卡住**：bulletart2 的 `startHeld` 在建房、加入、点锁定角色时一直挂着。改为只在单人且已解锁、或点联机开始时才挂起，8 秒后安全释放。
- **F5 新老版本混玩**：分不清的子弹画回旧版圆点；加可选版本戳 `bv`，不一致时提示刷新。
- **F6 联机灵魂画法**：灵魂改用新美术站立帧 + 半透明蓝色 + 漂浮。

## 4. 已定决策（D1–D18，2026-12-03）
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
- **D10–D13 引擎和测试**：
  - PixiJS v8，Godot 只做离线出图；
  - 玩家入口不明，先加匿名统计；
  - 性能底线：千元安卓 + 微信，第 15 波 ≥30fps；中端机 ≥50fps；
  - 真机测试用隐藏路径 `/lab/`，每次放测试版前告诉牵手。
- **D14–D17 画质和玩法**：
  - 镜头两端统一视野，保留「经典视野」开关；
  - 数值改动直接走新赛季；
  - 怪物美术：AI 草稿 + 美术精修；
  - 画质按帧率自动选档，可以手动锁定。
- **D18 服务器安全加固**：暂不动（不改 sshd、不改密码）。
- **还没回答**：
  - `/__perf` 要改 nginx，同意吗？
  - 新赛季叫什么？要不要保留 S1 荣誉榜？
  - 美术精修由谁做、怎么交接？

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
- 补丁 bulletart / bulletart2 的基线是 titlefx2，叠到 lobbyflow 上要重新定位锚点（M1 写 `apply_merge_ba2_lfc.py`）。
- lobbyflow B 复用 `#startBtn` 当「创建/加入房间」，点完 `state` 仍是 `'title'` → 会影响所有监听 `#startBtn` 的模块（比如 F4）。
- 本机 Playwright 测试要用 `webdriver=false`，否则标题开场按规则不播。
- 公开仓库的 git 历史里，初始提交 `5bcb430` 含有域名，**不重写历史**（重写有破坏性；域名本身是公开信息）。新提交一律用占位符。

## 9. 变更日志
- 2026-12-03 18:40 北京时间：M0 完成。新增 MEMORY.md、AGENTS.md、`tools/privacy_scan.py`；nginx 配置的域名改为占位符；`deploy.sh` 支持 `SECRETS` 和 `SRV_DOMAIN`。本机 Skill `tudou-agent-memory` 已保存。
