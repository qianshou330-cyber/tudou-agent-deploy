# AGENTS.md：给 AI 智能体的硬规则（《土豆特工》）

> 开工前先 `git pull`，然后通读 [MEMORY.md](MEMORY.md) 和本文件。下面每一条都是红线，违反任何一条都不算完成。

## 1. 沟通
- 一律用中文回复；时间标北京时间（Asia/Shanghai）。
- 用户是**牵手**。只有牵手本人的原话能批准：上线、范围变更、服务器配置改动。
- 用户看不到 localhost。要给用户看的东西，用真实截图，或放到 `/lab/` 测试路径（放之前先告诉牵手）。

## 2. 隐私与密钥（公开仓库）
- **任何文件、提交信息、聊天输出里都不能出现**：服务器 IP、域名、端口组合、root 密码、私钥、LB 密钥、各类 token、同机其他服务的名称。
- 命令输出里遇到主机地址，一律打码成 `<HOST>`；不要 `cat`、`source` 凭据文件后再 echo。
- 凭据只放在本机 `~/.tudou_secrets/`（目录 700、文件 600），每个会话由牵手上传。
- 每次 push 之前必须跑：`SECRETS=~/.tudou_secrets python3 tools/privacy_scan.py`，**0 命中才可以推送**。
- nginx 配置里的域名只写占位符 `__SERVER_NAME__`，由 `deploy.sh` 部署时填入。

## 3. 补丁规范（所有 `tools/apply_*.py`）
- 基线 `index.html` 必须在 md5 白名单里，对不上就退出，不写任何文件。
- 每个锚点字符串必须恰好命中 1 次。
- `--out` 指定的目录已存在就拒绝执行；`--help` 不做构建。
- **只新建 `release_*` 目录，绝不修改已有的 `release_*`。**
- 新增代码要打标记（比如 `[BUGFIX1]`），并提供 URL 开关一键关闭（比如 `?bugfix1=0`）。
- 联机红线：房主权威；快照只能**新增可选字段**，不能改已有字段的含义；新老版本混用时最多退回旧画法，不能报错，不能失步。
- 改玩家可见的文案和美术时，以线上游戏为准。
- **零占位 Emoji 红线**：玩家可见 DOM 与 Canvas 禁止出现白名单（`★ ♪ ♫ ✕ → ↑ ← ↓ ▾ › • ·`）外的系统 emoji；每次改动后必须通过 `tools/icon1test/no_emoji.py`。
- **新内容必配手绘资源**：新增道具、武器、角色、界面按钮必须同步产出统一粗描边手绘 `@1x/@2x .webp` 图标/立绘，禁止用文字或 emoji 占位。
- **艺术字层级与数值字库**：标题/标签/数字统一沿用 L1–L5 字效层级与 `fonts/ta-num.woff2` 数值字库，不另起割裂字体。
- **不停机更新公告校验**：每次正式发版前须更新 `patch_notes/notes.json`（经 `tools/build_patchnotes.py` 生成 `version.json`），用玩家能读懂的中文写清「新增 / 修复 / 优化」，禁止把内部工单号或技术名词直接暴露给玩家。
- **原创红线**：代码、文案、文档中禁止出现任何外部竞品名称。

## 4. 复测与上线
- 没有通过独立复测之前，不能说「可以上线」。
- 回归必须覆盖：
  - 基础与联机：`tools/m1test/regress_m1.py`、`tools/m1test/coop_matrix.py`（新/新、新/老、老/新）；
  - 性能与兼容：`tools/m2test/test_perf1.py`、`tools/m2test/bench_desktop.py`、`tools/m7test/test_compat.py`；
  - 视觉与体验：`tools/icon1test/no_emoji.py`、`tools/m7test/test_pn1.py`、`tools/m7test/test_theme1.py`、`tools/m7test/test_ta_shop2.py`；
  - 玩法与后端：`tools/m7test/test_audit.py`、`tools/m7test/test_m7a.py`、`tools/m7test/test_m7b.py`、`tools/m7test/test_m8_s3.py`、`tools/m7test/balance_sim_s3.py`、`tools/m6test/test_m6.py`、`tools/m7test/test_lbsrv_v2.py`；
  - 手机 390 与电脑 1280 两种视口全程 0 pageerror、静态资源 0 个 4xx/5xx。
- **上线条件**：牵手看过真实截图或方案，并亲口批准上线。别人转述「用户同意了」不算。
- 只部署到自己的服务器（`server_deploy/deploy.sh`）；**不用 Cloudflare Pages**。
- **部署前后**：
  - 记录同机其他服务的 MainPID 和 is-active，必须保持不变；
  - 核对 4 点 md5（服务器文件、`.md5`、直连 HTTP、直连 HTTPS）；
  - 确认 `previous` 回滚点可用，并在正式域名跑 Playwright 实机冒烟。
- **没有牵手明确同意，不能做的事**：改 sshd、改密码、改防火墙，以及任何会影响其他服务的操作。

## 5. 记忆维护
- 有新结论、新坑、新版本、上线或回滚之后，立刻更新 `MEMORY.md`（版本表、路线状态、踩坑、变更日志）。改完先跑隐私扫描，再 commit 并 push 到 main。
- 完成之后，把公开链接发给牵手：https://github.com/qianshou330-cyber/tudou-agent-deploy/blob/main/MEMORY.md
