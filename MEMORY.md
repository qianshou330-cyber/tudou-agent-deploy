# 《土豆特工》项目长期记忆（MEMORY.md）

> 新会话或上下文被压缩后，**先 `git pull`，再完整读完本文件和 [AGENTS.md](AGENTS.md)**，然后再动手。
> 有新结论、踩到新坑、出了新版本、上线或回滚之后，**马上更新本文件**，提交并推送到 main。
> 本文件公开：**不写**服务器地址、域名、密码、私钥、token、LB 密钥，也不写同机其他服务的名称。
> 最后更新：2026-12-04 14:19 北京时间

## 1. 项目一句话
- **是什么**：ALLIN 科技的 H5 生存射击游戏，手机竖屏为主，电脑也能玩。
- **结构**：单文件 `index.html`（约 2.1 万行、3.9MB），外加动画、音效、特效等静态资源。
- **联机**：最多 4 人。**房主浏览器做权威模拟，服务器只转发 WebSocket**（Node 中继 `potato-relay`，nginx 反代 `/ws`、`/region`）。
- **排行榜**：城市榜后端 `lbsrv_build/server/lb_server.py`（`tudou-lbsrv`，SQLite，按 `week_id` 分周）。
- **用户**：牵手。只有牵手能批准上线、确定范围和文案。

## 2. 版本现状

| 项 | 值 |
|---|---|
| ★ 线上 | `release_bugfix1`（M1：lobbyflow A→B→C + bulletart→2 + bugfix F1–F6），md5 `6faa2bd2bcd12c646c6485d6816299a2`（服务器上 `current` → `releases/20261203-130732`） |
| 回滚目标 | `release_animfw4e_titlefx2`，md5 `3f05d9cca10267349236b0c2c571cc22`（服务器上 `previous` → `releases/20261203-110428`） |
| 最近一次上线验证 | 2026-12-03 21:11 北京时间：源站 4 点 md5 一致（文件、`.md5`、外网 HTTP、外网 HTTPS 均为 `6faa2bd2…`；域名经 Cloudflare 代理仅末尾多 1 行 367B `cloudflareinsights` 脚本）；nginx / relay / lbsrv / 同机业务服务均为 active 且同机服务 MainPID 部署前后未变；healthz `ok rooms=0`；正式域名 Playwright 冒烟 7/7 通过、0 pageerror |

**未上线候选**：

| 候选 | md5 | 状态 |
|---|---|---|
| ★ **m6**（M6 全量累积候选 = s2 + 每日挑战确定性种子/3次上限 + 15怪/19武/28道具图鉴与徽章 + 30项成就 + 联机战术标记 + lbsrv `/api/lb/daily`） | `fe2415186522b68a8b1df5bed60e32e0` | **M1–M6 最终全量候选**（本机完成，未上线）。**136 项复测 0 失败**（lbsrv daily 6/6 + lbsrv S2 6/6 + M6 专项 11/11 + M2 专项 28/28 + 回归 52/52 + 联机矩阵 20/20 + 电脑 60fps 13/13，见 `docs/m6_build/README.md`） |
| s2（M5 = gfx2 + 5 编队/8 事件/包抄 AI + 精英 6 词缀 + 8 把 T4 武器进化 + 8 机制道具 + Boss 三阶段 + 无尽词条 + lbsrv S2 隔离） | `646afb3b7598b7b3dff53fdb067bdd60` | M5 新赛季玩法候选（本机完成，121 项全过，未上线） |
| gfx2（M4 = pixi1 + Q2 自动画质 + 11 怪物序列帧 + 4 场景地表/光源 + 打击感二期 + 屏外指示） | `fa34f2e65d2c134cc0141b49663c71ec` | M4 画质与动画候选（本机完成，115 项全过，未上线） |
| pixi1（M3 = perf2 + PixiJS v8 WebGL + CAM1 统一视野 + READ1 可读性） | `4c5eb69a44a9d4e8a98c195e4b5d72c4` | M3 引擎底座候选（本机完成，142 项全过，未上线） |
| perf2（= perf1 + 电脑端 60fps 专项修复） | `e5450a4832c860a7a08537422aa6bdd7` | M2 主候选（本机完成，175 项全过，未上线） |
| perf1（= bugfix1 + M2 初版性能优化 + `/__perf`） | `6756fb104887d099033db51abeeb20a6` | 已被 `perf2` 增量覆盖（保留作为基线） |

已合并并上线链（可按 `docs/bugfix1_build/README.md` 重建）：titlefx2 (`3f05d9cc…`) → cityfix / lobbyflow A→B→C (`76f8a4c6…`) + bulletart→2 (`7e865721…`) → merged_v1 (`d47c4c5f…`) → bugfix1 (`6faa2bd2…`，已上线)。中间目录不进仓库（`.gitignore`）。

美术资源：子弹和弹壳切图在 `art_bullets_shells/final/`，整组 md5 `4813d505c17ccc8cf06fe18fb8c58a8f`。

## 3. 总路线（2026-12-03 牵手批准的总开发方案）

| 里程碑 | 内容 | 产出 | 状态 |
|---|---|---|---|
| M0 | 记忆 Skill + 本文件 + AGENTS.md + nginx 域名占位符 + `tools/privacy_scan.py` | 文档 | ✅ 2026-12-03 |
| M1 | 合并候选（lobbyflow A→B→C、bulletart→2）+ bugfix1（F1–F6） | `release_bugfix1` | ✅ 2026-12-03 21:08 已上线（`releases/20261203-130732`，外网冒烟 7/7） |
| M2 | 匿名帧率统计（nginx `/__perf` 返回 204，日志不含 IP）+ 免引擎快赢（perfhud、动态 DPR、贴花烘焙 + 视口裁剪 + **电脑端 60fps 专项修复**） | `release_perf2` | 🟡 本机出品 + 175 项复测全过（23:10）；实机 nginx 只读核对已完成，待牵手批准上线 |
| M3 | PixiJS v8 渐进式 WebGL 渲染层（双层画布，默认关闭、`?gl=1` 先真机验证再转默认，保留 `?gl=0` 回退）+ 镜头缩放（保留「经典视野」）+ 可读性 | `release_pixi1` | 🟡 本机出品 + 142 项复测全过（2026-12-04 13:17），未上线 |
| M4 | GL 画质自动档位（低/中/高）+ 怪物序列帧（AI 草稿 → Godot 离线 → 美术精修）+ 4 场景/光照/打击感二期/HUD2 | `release_gfx2` | 🟡 本机出品 + 115 项复测全过（2026-12-04 13:42），未上线 |
| M5 | 新赛季玩法：编队、词缀、武器进化、Boss 三阶段、无尽规则；周一 00:00 上线，lbsrv 加 `season` | `release_s2` | 🟡 本机出品 + 121 项复测全过（2026-12-04 13:57），未上线 |
| M6 | 留存：每日挑战、图鉴、成就、联机标记（含 lbsrv `/api/lb/daily`） | `release_m6` | 🟡 本机出品 + 136 项复测全过（2026-12-04 14:19），未上线 |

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

## 9. 测试与统计工具（M1–M6）
- `tools/m1test/serve_m1.sh`：本地中继 8787 + 8091（bugfix1）/ 8092（merged_v1）/ 8093（线上 titlefx2），另可起 8094（perf1）/ 8095（perf2）/ 8096（pixi1）/ 8097（gfx2）/ 8098（s2）/ 8099（m6）；`roomcap_devserver.mjs` 已支持 `/__perf` 返回 204。
- `tools/m1test/`：`repro_bugfix1.py`、`regress_m1.py`、`coop_matrix.py`、`perf_bench.py` 均支持环境变量 `M1_DOC_DIR`、`M1_NEW`、`M1_BEFORE`、`M1_OLD` 复用于后续版本。
- `tools/m2test/`：`test_perf1.py`（28 项专项）、`bench_perf1.py`（手机第 15 波 + slow15 对照）、`bench_desktop.py`（电脑 1440/1920 60fps 专项 13 项）。
- `tools/m3test/`：`test_pixi1.py`（29 项 M3 专项：D23 默认关闭、PixiJS WebGL 批处理与对象池、2D/GL 视觉差异、`WEBGL_lose_context`、`/__perf` gl 字段、CAM1、READ1、`?pixi1=0`）。
- `tools/m4test/`：`test_gfx2.py`（15 项 M4 专项：Q2 自动降档与锁档、11 怪物序列帧 2D/GL 绘制与死亡动画、4 场景地表烘焙、2D 局部光源、GL ADD/Bloom、FEEL2、HUD2、`?gfxm4=0`）。
- `tools/m5test/`：`balance_sim.py`（2,160 局 S1 vs S2 确定性平衡模拟）、`test_lbsrv_s2.py`（6 项 lbsrv 旧库自动迁移与 S1/S2 隔离）、`test_s2.py`（14 项 M5 专项：编队/事件、6 词缀+联机同步、8 进化+8 机制道具、Boss 三阶段、无尽 W21 词条、S2/S1 榜切换、`?s2=0`）。
- `tools/m6test/`：`test_lbsrv_daily.py`（6 项 `/api/lb/daily` 3 次上限/防作弊/周榜隔离）、`test_m6.py`（11 项 M6 专项：每日挑战确定性种子与 3 次上限、15 怪/19 武/28 道具图鉴与徽章持久化、「特工任务」内嵌 30 项成就页签、主客双向战术标记、`?m6=0`）。
- `tools/perf_report.py`：解析本地或 SSH 只读拉取的 `potato_perf.log` 生成帧率汇总 Markdown。
- 语法检查：`node tools/syntax_check.mjs <index.html>`。

## 10. 变更日志
- 2026-12-04 14:19 北京时间：M6 长线留存 `release_m6`（md5 `fe241518…`）与 `lbsrv_build/server/lb_server.py` `/api/lb/daily` 本机出品，**至此 M3–M6 全线开发与独立复测完成**。基于 `release_s2` 增量叠加 B5.1（每日挑战确定性 Mulberry32 种子/每日 3 次上限/独立 `daily_runs` 表）、B5.2（15 怪/19 武器/28 道具特工图鉴与集齐皇冠/星章/宝石装饰徽章）、B5.3（「特工任务」弹窗内嵌 30 项成就页签）、B6（联机战术标记 `m6_ping` 双向同步 + 手机端 `#m6PingBtn` + 桌面右键打点）。本机复测 **136 项 0 失败**（lbsrv daily 6/6、lbsrv S2 6/6、M6 专项 11/11、M2 专项 28/28、回归 52/52、联机矩阵 20/20、电脑 60fps 13/13）。**未上线、未动服务器。**
- 2026-12-04 13:57 北京时间：M5 新赛季玩法 `release_s2`（md5 `646afb3b…`）与 `lbsrv_build/server/lb_server.py` S2 升级本机出品。基于 `release_gfx2` 增量叠加 B1（5 种战术编队/8 种波次事件/软分离 0.58 + 30% 绕侧 AI）、B2（精英 6 词缀 + 联机第 7 项可选同步）、B3（8 把 T4 武器进化每局上限 2 把 + 8 件机制道具）、B4（Boss 三阶段 + 无尽第 21 波起 3 选 1 全局词条 + lbsrv 旧库自动补 `season`/`endless_wave` 与 S1/S2 榜隔离，复核维持 `WEEKLY_CAP=300000`）。本机复测 **121 项 0 失败**（2,160 局平衡模拟 PASS、lbsrv S2 6/6、M5 专项 14/14、M2 专项 28/28、回归 52/52、联机矩阵 20/20）。**未上线、未动服务器。**
- 2026-12-04 13:43 北京时间：M4 画质与动画 `release_gfx2`（md5 `fa34f2e6…`）本机出品。基于 `release_pixi1` 增量叠加 Q2 自动画质三档（`#pauseQualBtn` 锁档持久化）+ `art/monsters/` 11 种怪物 3 动作 `@1x/@2x` 序列帧（2D 与 PixiJS WebGL 共用，GL 第 15 波 + ADD/Bloom 仅 **2 Draw Calls**）+ 4 场景差异地表烘焙与轻量局部光源 + 打击感二期（方向受击/碎裂/慢动作/`#pauseVibBtn`）+ HUD2 屏外指示与 Boss 阶段刻度。本机复测 **115 项 0 失败**（M4 专项 15、M2 专项 28、回归 52、联机矩阵 20）。**未上线、未动服务器。**
- 2026-12-04 13:18 北京时间：M3 引擎底座 `release_pixi1`（md5 `4c5eb69a…`）本机出品。基于 `release_perf2` 增量叠加本地 `vendor/pixi-8.23.0.min.js` + `atlas/m3_world_0.webp`（89 帧单图集）+ 双层 WebGL 渲染层（D23 默认关闭，`?gl=1` 启用，第 15 波仅 **1 Draw Call**，5 重安全回退）+ CAM1 统一视野（`#pauseViewBtn` 持久化）+ READ1 可读性降噪。本机复测 **142 项 0 失败**（M3 专项 29、M2 专项 28、回归 52、联机矩阵 20、电脑 60fps 专项 13）。**未上线、未动服务器。**
- 2026-12-03 23:10 北京时间：M2 增强版 `release_perf2`（md5 `e5450a48…`）本机出品。解决牵手反馈的「电脑端不足 60 帧」4 大根因（`HITFX.backdrop` 外框裁剪、220 万像素预算 DPR、HUD 脏检查与血条 `transform: scaleX()` 消除 98% 强制重排、主画布不透明 + 大屏敏锐轻档）。本机复测 **175 项 0 失败**（电脑专项 13、手机性能 2、M2 专项 28、F1–F6 60、回归 52、联机矩阵 20），电脑 1080p/1440p 降耗时 54%–87%。同步完成实机 nginx 只读核对与仓库 `nginx-potato.conf` 补齐 `/api/lb/`，并出具 M3（PixiJS v8）详细方案。**未上线、未动服务器。**
- 2026-12-03 21:11 北京时间：**M1 正式上线**。`release_bugfix1`（md5 `6faa2bd2…`）部署至 `releases/20261203-130732`，`previous` → `releases/20261203-110428`（titlefx2，可一键回滚）。源站 4 点 md5 一致、同机业务服务 MainPID 未变、`healthz ok rooms=0`、正式域名 Playwright 冒烟 7/7（0 pageerror、静态资源 0 个 4xx/5xx）。
- 2026-12-03 20:55 北京时间：M2 本机出品。`release_bugfix1`（6faa2bd2）→ `release_perf1`（6756fb10，28 锚点，perfhud / 动态 DPR / 贴花烘焙+视口裁剪 / `/__perf` 匿名上报），新增 `server_deploy/nginx-potato-perf.conf`、`tools/perf_report.py`、`tools/m2test/`、`docs/perf1_build/`。本机复测 161 项 0 失败（M2 专项 28、性能 2、F1–F6 复现 59、回归 52、联机矩阵 20），第 15 波平均帧间隔降 49.9%（66.22 → 33.16ms）。记录决策 D19–D24。**未上线、未碰服务器。**
- 2026-12-03 19:40 北京时间：M1 出品。`release_merged_v1`（d47c4c5f）→ `release_bugfix1`（6faa2bd2，F1–F6，22 处标记）。本机复测 133 项 0 失败（复现 59、回归 52、联机矩阵 20、性能 2），两种视口 0 pageerror。新增 `.gitignore`、`docs/bugfix1_build/`、`tools/m1test/`。**未上线、未放 /lab/。**
- 2026-12-03 18:40 北京时间：M0 完成。新增 MEMORY.md、AGENTS.md、`tools/privacy_scan.py`；nginx 配置的域名改为占位符；`deploy.sh` 支持 `SECRETS` 和 `SRV_DOMAIN`。本机 Skill `tudou-agent-memory` 已保存。

