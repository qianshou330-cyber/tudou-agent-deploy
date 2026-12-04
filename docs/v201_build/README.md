# `release_v201`（v2.0.1 流畅版 + WebGL 敌弹置顶）构建与独立复测记录

- **产出时间**：2026-12-04 22:45 北京时间
- **补丁链**：`release_v2_s3` (`3b5fb0ef…`) → `release_perf3` (`860e04fe…`) → **`release_v201`** (`e7ad7050f1f057a65b4f0cf21e95d698`)
- **复现命令**：
  1. `python3 tools/apply_perf3.py --src release_v2_s3 --out release_perf3`
  2. `python3 tools/apply_ebtop.py --src release_perf3 --out release_v201`
- **URL 回退开关**：`?ebtop=0` 单独关闭敌弹置顶；`?perf3=0` 关闭 PERF3 回到 v2.0.0；`?gl=0` 强制 2D；`version.json` `glRollout: 0` 远程熔断切回 2D。

## 本次在 `release_perf3` 基础上新增的 P0 修复（`[EBTOP]`）
1. **WebGL 模式下敌弹永不被角色/头目盖住**：GL 模式在顶层 2D 画布（玩家、队友、Boss 与顶层精英绘制之后）仅补画可能被遮挡的敌弹：
   - 优先补画任一存活玩家/队友 52px 内的敌弹；
   - 其次补画 Boss 与顶层 2D 精英身体半径 + 28px 内的敌弹；
   - 每帧硬封顶 24 颗，零分配复用缓冲，单人/房主/客机均生效，GL Draw Call 不变。
2. **修复 GL 敌弹贴图字段**：修正 `PIXI1.renderFrame` 误读 `eb.fromKind` 为 `eb.ek || eb.fromKind`，GL 与 2D 顶层敌弹样式 100% 一致。
3. **同步公告与版本**：`patch_notes/notes.json`（v2.0.1 修复项新增「高速渲染弹幕遮挡」）与 `version.json`（`ver: "2.0.1"`, `theme: "winter"`, `glRollout: 0.1`）。

## 独立复测结果（208 / 208 + 2,160 局平衡模拟全绿）

| 套件 | 通过 / 总数 | 关键结果 |
|---|---:|---|
| `tools/perf3test/test_ebtop.py` | **7 / 7** | GL 玩家重叠像素验证通过（开启 44px vs 关闭 0px）、Boss 弹幕置顶通过、24 颗硬封顶 + 玩家优先于 Boss 通过、`?ebtop=0` 与 2D 模式回退通过、0 pageerror |
| `tools/perf3test/test_perf3.py` | **16 / 16** | 自动 GL 10% 分桶与远程熔断、234 贴图预解码、swapPop/对象池、TANum 13 字形条、低血缓存、战中零写盘、遥测与 `perf_report.py` D27 判定 |
| `tools/icon1test/no_emoji.py` | **4 / 4** | 手机 390 + 电脑 1280 零违规 emoji |
| `tools/m7test/test_compat.py` | **8 / 8** | 老内核无 `roundRect` 兼容 |
| `tools/m7test/test_audit.py` | **9 / 9** | 50 局双 RNG 确定性、首屏体积、每日计分对齐 |
| `tools/m7test/test_pn1.py` | **10 / 10** | v2.0.1 公告弹窗与往期 v2.0.0 切换 |
| `tools/m7test/test_theme1.py` | **8 / 8** | 冬季主题窗口与战斗零开销 |
| `tools/m7test/test_ta_shop2.py` | **7 / 7** | 艺术字 L1–L5 与商店改版 |
| `tools/m7test/test_m7a.py` | **7 / 7** | 前 6 波缓坡 + 单人 2× |
| `tools/m7test/test_m7b.py` | **5 / 5** | 8 标签 6 件质变 + 20 道具 |
| `tools/m7test/test_m8_s3.py` | **8 / 8** | 15 特工 + 危险 0–5 + 大嗓门 W15 |
| `tools/m2test/test_perf1.py` | **28 / 28** | 18 白名单遥测字段、0 多余字段、0 Cookie |
| `tools/m6test/test_m6.py` | **11 / 11** | 每日挑战/图鉴/30 成就/联机标记 |
| `tools/m1test/regress_m1.py` | **52 / 52** | 核心战斗与功能回归 |
| `tools/m1test/coop_matrix.py` | **20 / 20** | 新/新、新/老、老/新（对比线上 `release_v2_s3`）零报错零失步 |
| `tools/m7test/test_lbsrv_v2.py` | **8 / 8** | 排行榜 S3/危险 0–5/每日隔离 |
| `tools/m7test/balance_sim_s3.py` | **2,160 局 PASS** | 15 特工 D1 胜率 37.5–62.5%、平均阵亡波次 8.15 |
| `tools/m2test/bench_desktop.py` | 基准对照 | 对比 `release_bugfix1`：1080p/1440p W1 帧耗时降 **53.8%–86.5%**，W15 降 **71.6%**，全程 0 pageerror |

## 生产上线核验（2026-12-04 23:01–23:06 北京时间，D29 低峰自动发布）
- 发布目录：`/srv/potato/releases/20261204-150103`，`previous` → `/srv/potato/releases/20261204-091615`（`release_v2_s3`，可一键回滚）。
- 4 点 MD5 全一致：`e7ad7050f1f057a65b4f0cf21e95d698`（本地 / 服务器 `current/index.html` / `.md5` / 直连 `<HOST>` HTTP / 直连 `<HOST>` HTTPS；公开域名除 CF beacon 行外 0 差异）。
- 同机共存服务零触碰：部署前后全部 25 个运行中 systemd 服务 MainPID 完全一致（diff=0）。
- 接口核验：`/version.json` 返回 `ver: "2.0.1", theme: "winter", glRollout: 0.1`；`/__perf` 返回 `204`；`healthz` 返回 `ok rooms=0`；`/api/lb/health` 返回 `ok: true, season: 3`。
- 正式域名 Playwright 实机冒烟：**6 / 6 PASS**（手机 390 + 电脑 1280，v2.0.1 公告自动弹出、FPS 胶囊生效、0 pageerror、0 静态 4xx/5xx，截图归档为 `live_v201_*.jpg`）。
