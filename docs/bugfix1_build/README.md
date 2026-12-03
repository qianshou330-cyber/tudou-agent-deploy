# release_bugfix1 出品记录（M1）

> 状态：**✅ 已上线**（北京时间 2026-12-03 21:08 部署至 `/srv/potato/releases/20261203-130732`，回滚点 `releases/20261203-110428`，外网冒烟 7/7 通过）。
> 出品时间：2026-12-03 北京时间。

## 1. 产物与 md5 链

| 步骤 | 命令 | 产物 index.html md5 |
|---|---|---|
| 线上基线 | — | `release_animfw4e_titlefx2` `3f05d9cca10267349236b0c2c571cc22` |
| cityfix | `python3 tools/apply_cityfix_on_titlefx2.py --base release_animfw4e_titlefx2 --out release_cityfix` | `dca1ef22dcd8ff65b4d5a6cc18f08d12` |
| lobbyflow A | `python3 tools/apply_lobbyflow_a_on_titlefx2.py --base release_animfw4e_titlefx2 --out release_lobbyflow` | `6f4bc698d446a906fe52c479e0671416` |
| lobbyflow B | `python3 tools/apply_lobbyflow_b_on_lobbyflow.py --base release_lobbyflow --out release_lobbyflow_b` | `cd58c35cb56bdbbfa1991b4c4cd38ef9` |
| lobbyflow C | `python3 tools/apply_lobbyflow_c_on_lobbyflow_b.py --base release_lobbyflow_b --out release_lobbyflow_c` | `76f8a4c6ba68ab1ecc42e65f651d4f44` |
| bulletart | `python3 tools/apply_bulletart_on_titlefx2.py --base release_animfw4e_titlefx2 --out release_bulletart` | `bc311264…` |
| bulletart2 | `python3 tools/apply_bulletart2_on_bulletart.py --base release_bulletart --out release_bulletart2` | `7e8657218d4308673f1f6a28002d55f0` |
| 合并 | `python3 tools/apply_merge_ba2_lfc.py --base release_lobbyflow_c --ref-old release_animfw4e_titlefx2 --ref-new release_bulletart2 --out release_merged_v1` | `d47c4c5fe0f2c5ec8bfd07853ec9fca8` |
| **bugfix1** | `python3 tools/apply_bugfix1.py --base release_merged_v1 --out release_bugfix1` | **`6faa2bd2bcd12c646c6485d6816299a2`** |

- bugfix1 核心源文件：`tools/bugfix1_src/bugfix1_core.js`（md5 `9af69ac75f0765e008ee14d953eb4a85`，脚本里写死校验）。
- `release_bugfix1` 相对线上：只改了 `index.html`，新增 `art/bullets/` 50 张子弹图（约 88KB）。
- 中间目录（cityfix … merged_v1）不进仓库（见 `.gitignore`），可按上表重建。
- 语法检查：`node tools/syntax_check.mjs release_bugfix1/index.html` → 7 段内联脚本，0 错误。

## 2. bugfix1 改了什么（22 处 `[BUGFIX1]` 标记）

| 编号 | 问题 | 改法 | 开关 |
|---|---|---|---|
| F1 | 低于 20fps 时游戏变慢（`dt` 封顶 0.05） | 帧间隔切片：每片 ≤0.05 秒，最多 4 片（≤0.2 秒） | `?dtfix=0` |
| F2 | 联机暂停冻住全房；客机菜单被快照关掉 | 联机时暂停只开菜单不停模拟；菜单开着不移动；联机切后台不自动暂停；客机 1.5 秒没收到快照显示「房主网络不稳或已切到后台，等待中…」 | `?bugfix1=0` |
| F3 | 客机看不到火箭溅射、自爆怪爆炸 | 这两处补发 `cb1NetFx`（复用 `cx` 字段 kind 3/4），新客机额外画冲击环 | 同上 |
| F4 | 建房 / 加入 / 点锁定角色时子弹预加载卡住 | 只在单人且已解锁、或联机开局时挂起；最多 8 秒自动放行 | 同上 |
| F5 | 新老版本混玩时子弹画错、版本不一致无提示 | 分不清的子弹退回旧圆点；大厅 / 选角消息加可选 `bv`，不一致时提示「队友之间游戏版本不一致，请双方都刷新页面」 | 同上 |
| F6 | 联机灵魂还是旧骷髅画法 | 新美术站立帧 + 半透明淡蓝 + 漂浮 | 同上 |

调试：`window.__bugfix1`（`on/dt/coop/fx/hold/mix/soul` 开关、`st` 计数、`BV`）。

## 3. 复测结果（本机，2026-12-03 19:16–19:35 北京时间）

| 套件 | 脚本 | 结果 | 要点 |
|---|---|---|---|
| F1 慢动作 | `tools/m1test/repro_bugfix1.py f1` | 9/9 | 12fps：修复前游戏时间比例 0.59 → 修复后 0.996；15fps：0.78 → 0.996；25fps / 不封顶不变 |
| F2 联机暂停 | `… f2` | 17/17 | 新房主暂停：房主 state 仍 playing、客机照常收快照；房主卡住 3.5 秒 → 客机出现横幅，恢复后消失 |
| F3 爆炸同步 | `… f3` | 11/11 | 修复前客机看到 0 次火箭 / 自爆爆炸；新/新、新房主/老客机都能看到 |
| F4 预加载 | `… f4` | 9/9 | 修复前点锁定角色后预加载停在 4/25；修复后继续到 18–20/25 |
| F5 混版 | `… f5` | 8/8 | 新/新不提示；老房主/新客机、新房主/老客机各提示 1 次 |
| F6 灵魂 | `… f6` | 5/5 | 截图 `repro/shots/f6_pair_guest_soul.jpg`（左修复前骷髅，右新美术淡蓝灵魂） |
| 回归 | `tools/m1test/regress_m1.py --site new` | 52/52 | 手机 390 + 电脑 1280：大厅、单人、暂停、切后台、商人营业 → 第 2 波、结算、选角记忆、建房 / 详细选角 / 退房、错误房号、城市榜、任务面板、邀请链接、总开关；**两种视口 0 pageerror、0 console.error** |
| 联机矩阵 | `tools/m1test/coop_matrix.py` | 20/20 | 新/新、新房主/老客机、老房主/新客机：开局、收快照、暂停、商人营业 → 第 2 波、结算，两端 0 pageerror |
| 性能 | `tools/m1test/perf_bench.py` | 2/2 | 第 15 波平均帧间隔 before 66.1ms / new 60.8ms（不回退）；slow15 冷启动 27.2s / 27.1s |

原始数据：`docs/bugfix1_build/{repro,regress,coop,perf}/*.json`，截图在各自 `shots/`。
本机是 SwiftShader 软件渲染，性能只看比例。

运行方式：先起 `tools/m1test/serve_m1.sh`（本地中继 8787；8091 = bugfix1，8092 = merged_v1，8093 = 线上 titlefx2），每个套件单独顺序跑（本机 2 核）。

## 4. 已知限制

- 灵魂只有站立帧，没有挥手 / 漂移专用动作（等 M4 序列帧）。
- 房主切到后台时浏览器会停 rAF，房间仍会停（只能给客机显示横幅，没法替房主继续模拟）。
- `bv` 每次出品都要改（当前 `bf1-20261203`），否则混版提示失效。
- F4 的「8 秒安全放行」没有单独造场景测，只测了正常路径不挂起。
- 「96 项 regress」脚本不在本仓库，本次用 `regress_m1.py`（52 项）+ 6 组复现 + 联机矩阵替代。
- 波间商店是「走到商人处」（ShopNPC），波次结束后 `state` 仍是 `'playing'`；测试脚本要用 `window.__shopNpc.active` 判断。
