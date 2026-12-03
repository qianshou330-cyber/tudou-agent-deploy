# 《土豆特工》智能体交接说明

整理时间：2026-12-03 16:39 北京时间（Asia/Shanghai）。本包是**当前线上版本**的可运行源码与交接文档，不是尚未上线的合并候选。内容均来自工作区实际文件与构建/复测文档；不确定处写「未核实」。本文件不含服务器地址、密钥、密码或 token。

> **最新状态、路线图与决策请看 [MEMORY.md](MEMORY.md)，硬规则看 [AGENTS.md](AGENTS.md)。** 本文件（及 `AGENT_README.md`）保留为 2026-12-03 交接快照。

## 1. 项目一句话

《土豆特工》是 ALLIN 科技的手机竖屏 / 电脑可玩 H5 生存射击游戏：单文件 `index.html` 加动画、音效、特效等静态资源；最多 4 人联机，**房主浏览器做权威模拟，服务器只转发 WebSocket 消息**。用户：牵手。

## 2. 当前线上版本

| 项 | 值 |
|---|---|
| 目录 | `release_animfw4e_titlefx2/` |
| `index.html` md5 | `3f05d9cca10267349236b0c2c571cc22`（打包前已复核） |
| 上一版 / 回滚目标 | `release_bossanim_live/`，md5 `85088e2b0e0934d459bcfe6e2ad58a65`（本包附带） |
| 构建命令 | `cd /workspace/share/uploaded_game && python3 tools/apply_titlefx2_on_animfw4e.py --base release_animfw4e --out release_animfw4e_titlefx2` |
| 基线 | 只认 `release_animfw4e` 的 `bb276bb7881b8968ae45808e1a57fd04` |

线上这一版 = 角色动画框架 animfw4e + 标题页 / 波次转场 titlefx2（修复了触屏点「跳过」穿透到标题页声音按钮）。程序2 已对 titlefx2 做过独立复测：触屏跳过穿透旧版 8/12、本版 0/12；真机 / 微信未核实。

## 3. 目录地图（本包内）

| 路径 | 是什么 |
|---|---|
| `AGENT_README.md` | 本说明 |
| `release_animfw4e_titlefx2/` | 当前线上可运行游戏（含 `functions/` 等当时一并带上的静态/函数文件） |
| `release_bossanim_live/` | 上一版线上，回滚对照 |
| `tools/` | `apply_*.py` 补丁脚本及对应 `*_src/`（无 `__pycache__`） |
| `art_bullets_shells/final/` | 子弹 / 弹壳最终切图（重建 bulletart 用；整组 md5 须为 `4813d505c17ccc8cf06fe18fb8c58a8f`） |
| `design_lobby_flow/` | 大厅改版策划方案 `PLAN.md`、`lobby_flow.json`、线框与现状屏 |
| `server_deploy/` | 自有服务器部署：`deploy.sh`、nginx / systemd 示例、Node 中继 `relay-node/`（无 `node_modules`） |
| `lbsrv_build/server/` | 城市榜 / 排行榜后端 `lb_server.py` + `cities.json`（**不含**数据库和密钥） |
| `lbsrv_build/_server/` | 本地预览用 `restart.sh`、`worker.js`、`wrangler.toml`（无 site 软链、无日志） |
| `relay/room.js` | Cloudflare Durable Object 中继源码（仅供对照；当前生产走自有服务器 Node 中继） |
| `docs/` | 各次构建 README、复测 PROGRESS / summary、少量代表截图 |

工作区里还有大量历史 `release_*`、`*_build` 日志和截图缓存，**未全部打入本包**。完整中间产物如 `release_animfw4e/`、`release_charanim2/` 仍在 `/workspace/share/uploaded_game/`，如需从 bossanim_live 一步步重放到 titlefx2，请在工作区使用原目录。

## 4. 补丁链与如何构建一个 release

约定（所有较新的 `tools/apply_*.py` 都如此）：

- 只认白名单基线 `index.html` md5，对不上就退出，不写文件。
- 锚点字符串必须各命中恰好 1 次。
- `--out` 已存在则拒绝覆盖；`--help` 不构建。
- **只输出新的 `release_*` 目录，不改已有 `release_*`。**

与当前线上直接相关的链路：

```
release_bossanim_live     85088e2b   ← 上一版线上 / 回滚目标
  + apply_animfw4e.py --base release_bossanim_live --out release_animfw4e --assets release_charanim2/anim
  → release_animfw4e          bb276bb7
  + apply_titlefx2_on_animfw4e.py --base release_animfw4e --out release_animfw4e_titlefx2
  → release_animfw4e_titlefx2 3f05d9cc   ★ 当前线上
```

更早的商店、音效、教学、排行榜、VFX、Boss 动画等已叠进 `release_bossanim_live` 之前的历史链（见各 `*_build/README.md`）。本地预览里 `after` 常指向更早的 `release_lbsrv`（md5 `a46b282bd57f8d2056f9d09be1644e71`），那是排行榜后台对照，不是当前线上站。

未上线候选（见第 8 节）都从 titlefx2 分叉，**尚未合并成一个目录**。

## 5. 本地预览与测试（不含秘密）

简单静态预览（无排行榜 API、无联机）：

```bash
cd release_animfw4e_titlefx2 && python3 -m http.server 8080 --bind 127.0.0.1
```

工作区内完整预览（静态 + `/ws` 房间 + `/api/lb`）：

- `lbsrv_build/_server/restart.sh`：4258 为 wrangler（静态和中继），4257 为 `lb_server.py`（API 并反代到 4258）。
- 重启请用 `flock -o`（不要让子进程继承 `/tmp/potato_browser.lock`）。不要杀程序2 常用的 4261–4269。
- 常见预览别名（在工作区 `lbsrv_build/_server/site/`，本包未带软链）：`/a4t2/` = titlefx2，`/cf/` = cityfix，`/ba2/` = bulletart2，`/lf/` = lobbyflow。
- 排行榜本地密钥由 `restart.sh` 写在 `lbsrv_build/_scratch/lb_secret`，不要提交、不要打印。本包不含 `_scratch`。
- 程序2 复测常用：未压缩 `http.server`、`webdriver=false`（否则标题开场按规则不播）、通过标准为 playing 时 `rigMain=0`、`bone_after=0`、`pageerror` 为 0。本机对照口径大约是：本地可点击约 6.5s、慢网 slow15 可点击约 25.9s、黑屏约 30.6s（见各复测 summary；同机对照，受负载影响）。

联机本地也可用 `server_deploy/relay-node/`（`npm install` 后跑 `server.js`，默认只听 `127.0.0.1:8787`）。

## 6. 部署与回滚（规则）

只部署到**自有服务器**，**不要**用 Cloudflare Pages，除非用户本人明确要求。每次把版本推上线，必须有用户**亲口、原话**同意；队友说「用户同意了」不算。部署由德邦总管执行，不由程序 / 程序2 执行。回滚：

```bash
cd /workspace/share/uploaded_game/server_deploy
SRC=../release_XXXX ./deploy.sh release    # 上传新目录、切换 /srv/potato/current
./deploy.sh rollback                       # current 与 previous 互换，再 reload nginx
```

`deploy.sh` 从盒子上的密钥文件读取主机、端口和 SSH 钥（变量名 `KEY` / `ENVF` / `SRV_HOST` / `SRV_PORT`），**不要打印这些文件，不要 `source` 后 echo，不要把地址写进文档或聊天**。脚本本身不含主机字面量。发布时会排除 `_merge/`、`shots/`、`preview.html`、`*.md`。服务器布局：`/srv/potato/releases/<时间戳>/`，`current` / `previous` 为符号链接；中继为 `potato-relay.service`，只听 `127.0.0.1:8787`，nginx 反代 `/ws`、`/region`。

验收思路：本机 `127.0.0.1:8787/healthz`；浏览器竖屏 390×844 玩到第 2 波；两人建房加入后波次与位置一致；console / 4xx 为 0。也可用 `verify_server.py`（不要对游戏开调试加速、不要改状态）。上线后用 SSH 核 `md5sum /srv/potato/current/index.html` 和 `readlink /srv/potato/current`，不要打印主机名。

## 7. 团队分工与协作约定

- **牵手**：用户，唯一能批准上线、文案与范围的人。
- **德邦总管**：调度，向用户汇报；负责部署与回滚；转发任务给各智能体。
- **程序**：实现与自测，产出新的 `release_*` 和 `apply_*.py`。
- **程序2**：独立复测；构建在程序2 复测通过前，不得对用户宣称「可以上线」。
- **策划 / 美术 / 音效师 / 测试**：方案、资源与体验；**美术、策划、玩家可见文案以线上游戏为准**（与 brief 不一致时，以线上为准）。

一律用中文回复。时间标注北京时间。不发布视频。截图和视频发到与用户的 1:1 聊天（视频小于 20MB）；用户看不到 Slack 图，也打不开 localhost。不要打印第三方 API 密钥、美术服务密码、服务器登录密码或 Cloudflare 凭据。2026-11-30 起与游戏无关的任务仍暂停；不要为了体积牺牲品质。

## 8. 当前进度与未上线候选（均未部署）

用户已决定：**等三块合并、复测通过后再一起上线**；上线前先看真实游戏效果，用户再说可以才部署。三块都从当前线上 titlefx2 做出，**还没有合成一个目录**：

1. **城市榜返回** `release_cityfix`（`dca1ef22dcd8ff65b4d5a6cc18f08d12`）  
   `python3 tools/apply_cityfix_on_titlefx2.py --base release_animfw4e_titlefx2 --out release_cityfix`  
   根因：根视图 `view=near` 时「返回」走了 `go('near')`，只刷新同页。已修。程序2 于 2026-12-03 独立复测通过（触屏 10/10、鼠标 8/10；失败的 2 次是电脑拖拽图片，见第 9 节）。

2. **子弹 / 弹壳新美术** `release_bulletart2`（`7e8657218d4308673f1f6a28002d55f0`）  
   先 `apply_bulletart_on_titlefx2.py` 得到 `release_bulletart`（`bc311264…`），再 `apply_bulletart2_on_bulletart.py`。bulletart2 增加慢网预加载和火箭双帧同时就绪。程序自测通过。程序2 独立复测截至 16:35 北京时间：回归矩阵 21 组已跑完（三版 local×3、slow15×4），`rigMain` / `bone_after` / `pageerror` 均为 0，slow15 可点击约 25.88–25.94s、黑屏约 30.46–30.61s；补充项（联机配对、DPR 等）仍在跑，**完整结论未出**。

3. **大厅改版** `release_lobbyflow`（`6f4bc698d446a906fe52c479e0671416`）  
   `apply_lobbyflow_a_on_titlefx2.py`：先选「单人游玩 / 建房联机」，再进选角；含 cityfix 的返回修复，以及按钮内图片 `draggable="false"`。程序 A 步自测通过（含 regress 96 OK）。程序2 **尚未**独立复测。B 步（联机路径）脚本 `tools/apply_lobbyflow_b_on_lobbyflow.py` 已出现，目标目录 `release_lobbyflow_b`，截至打包时**尚未定稿出品**。C 步（如 `lastsel` 存档）按 PLAN 仍在后面。  
   注意：lobbyflow A **没有**叠子弹美术。合并版需要另写补丁，把 bulletart2 和大厅改版叠到同一目录，再交程序2 整体复测。

## 9. 已知问题与未核实项

下列内容来自构建 README 与程序2 复测文档，线上下一版未改的仍然存在。

- **真机、微信内置浏览器、抖音内置浏览器**：各次复测均写未核实（只用了 headless Chrome / CDP 触屏）。
- **Cloudflare 中继（Durable Object）**：程序2 子弹复测只用本地移植中继，真实 DO 环境未核实。当前生产策略是自有服务器 Node 中继，不是 Pages。
- **旧房主 + 新客机**（子弹美术引入的快照字段）：老快照没有种类，客机按半径回退——狙击矛会显示成吐酸弹，`boss_final` 会显示成炼狱火球；火箭按代码会显示成霰弹（这一项只看了代码，当时没实测）。只在新旧版本混用时出现。
- **快照变大**：新房主满载快照每包约 +700B（约 +23%）；程序2 实测均值约 +650–720B。
- **REV 魂仍用旧骨架**：联机倒地时的「灵魂」（REV 内非尸体调用）仍走原版骨骼；animfw4e 文档写明本轮未改，需要定夺。尸体已换成死亡序列帧。
- **客机看不到火箭溅射和自爆怪爆炸**：线上原有问题，不是后来补丁引入。客机只在精英 / Boss 死亡、爆破帽（`cx` 字段）时播爆炸；要修需在快照里加可选字段。
- **电脑拖拽取消点击**：按钮内 `<img>` 被拖动 ≥4px 会触发原生拖图，click 被取消。cityfix 复测发现，lobbyflow A 已加 `draggable="false"` 和 CSS 防拖；titlefx2 / cityfix 本身未改。
- bulletart 第一版还有慢网首次旧画法、火箭两帧闪切，这些是 bulletart2 要修的；是否修好以程序2 最终结论为准（打包时补充项未完）。

## 10. 下一步

1. 程序完成大厅 B 步（及 PLAN 中的 C 步收尾），目录不得覆盖 A 步产物。  
2. 程序2 先出 bulletart2 完整结论，再独立复测 lobbyflow，最后复测**三块合并版**。  
3. 把真实游戏截图 / 视频发给用户。用户明确说可以上线后，由德邦部署到自有服务器，核对线上 md5，并准备回滚。  
4. 合并版上线后再给用户一份对应的源码包和本说明的更新版。

不要在本包或后续文档里写入任何密钥、服务器地址或 token。
