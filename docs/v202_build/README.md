# `release_v202`（v2.0.2 热修：远程怪蓄力预警异常膨胀修复 `[TELFIX]`）构建与独立复测记录

- **产出时间**：2026-12-05 12:48 北京时间
- **部署状态**：**仅本机出品与全量复测全绿，严守 D29 未部署生产服务器、未改动线上 `release_v201` 与 `lbsrv`**（待牵手查看修前/修后实机对照图并亲口批准后择机发布）。
- **可复现补丁链**：
  - `release_v2_s3`（`3b5fb0ef24cedd15d6485f719fb49f93`，线上回滚点）
  - → `release_perf3`（`860e04feb05658082c0306a3d96c2ac5`）
  - → `release_v201`（`e7ad7050f1f057a65b4f0cf21e95d698`，**线上运行中 v2.0.1**）
  - → **`release_v202`**（**`f3034b27aa759b59a38ec1a01b972446`**，v2.0.2 热修；`index.html` gzip **550.2 KB** ≤ 600 KB 红线）
- **复现命令**：
  - `python3 tools/apply_telfix.py --src release_v201 --out release_v202`
- **URL 回退开关**：`?telfix=0` 一键回退至修复前逻辑与画法（可用于复现对比）；其余保留 `?ebtop=0` / `?perf3=0` / `?gl=0`。

## 问题根因与标本兼治修复（`[TELFIX]`）
玩家实机截图出现直径约 467px 的纯粉实心圆盘（`#f472b6`），经像素与几何反推 100% 定位为酸液喷吐虫（`spitter`）开火前摇蓄力光球的两处叠加缺陷：
1. **逻辑层治本（`index.html`）**：`spitter` 等远程/闪现怪每帧无条件 `en.aiTimer -= dt`，但仅在射程内开火重置；风筝超过 20 秒后 `aiTimer` 跌成巨额负数（如 `-26`）。本次将全部 **9 处** `en.aiTimer` 递减统一钳制下限 `>= 0`（`charger` / `spitter` / `sniper` / `healer` / `ghost` / `inferno` / `boss` / `bomber` + 无尽弹幕风暴 `mut_danmaku`），**零攻速/射程/伤害变动**，并确认与 `BOSSANIM` 开火检测 100% 兼容。
2. **渲染层双重防爆 + 射程过滤 + 蓄力珠美化（`anim_upgrade/anim-upgrade.js`）**：
   - `telegraphWindow(en)` 增加死亡/冰冻早退、按单人/联机全队最近存活目标距离过滤射程外假预警（`spitter > 460` / `sniper > 580` / `inferno > 460` / `ghost < 100 || > 440`），并强制 `clamp(raw, 0, 1)`；
   - `drawTelegraph(ctx, en)` 入口二次 `clamp(w, 0, 1)`，彻底消除 `spitter`（粉盘）、`sniper`（紫盘）、`ghost`（全屏蓝圈）、`inferno`（全屏橙三角）等所有同类膨胀风险；
   - 将原本偏硬的平涂蓄力圆升级为「柔和外晕 + 实色小珠（4.5–7.3px）+ 亮白核」的精致蓄力珠。
3. **同步更新公告**：`patch_notes/notes.json` 新增 `2.0.2` 玩家可读修复说明，`release_v202/version.json` 写入 `ver: "2.0.2", theme: "winter", glRollout: 0.1`。

## 独立复测结果（130 / 130 PASS，0 失败，0 pageerror，0 4xx/5xx）

| 套件 | 通过 / 总数 | 关键指标 |
|---|---:|---|
| `tools/perf3test/test_telfix.py` | **6 / 6** | `?telfix=0` 完整复现巨型粉盘（53,997 近粉像素，`w=75.43`）；默认修复后四类怪射程外 `aiTimer` 稳停 `0`、粉色圆盘降为 **0 px**；射程内正常 `5~8px` 柔和蓄力珠；强注 `aiTimer=-999 / _auTel=75.3` 触发双保险钳制不炸屏；四类怪/冰冻/死亡/联机队友兼容全通；`v2.0.2` 公告与双视口 0 报错 |
| `tools/perf3test/test_ebtop.py` | **7 / 7** | WebGL 敌弹置顶、24 颗硬封顶与玩家优先、`?ebtop=0` |
| `tools/perf3test/test_perf3.py` | **16 / 16** | 自动 GL 10% 分桶与远程熔断、234 贴图预解码、对象池、战中零写盘、遥测与 D27 报告 |
| `tools/icon1test/no_emoji.py` | **4 / 4** | 手机 390 + 电脑 1280 零违规 emoji |
| `tools/m7test/test_theme1.py` | **8 / 8** | 冬季动态大厅日期窗口、远程开关与战斗零开销 |
| `tools/m7test/test_audit.py` | **9 / 9** | gzip **550 KB ≤ 600 KB**、模拟 4G 首屏 **3.40s ≤ 4.0s**、50 局双 RNG 确定性、每日隔离 |
| `tools/m7test/test_m8_s3.py` | **8 / 8** | 15 特工规则 + 危险 0–5 + 大嗓门 W15 31.48ms 稳定 |
| `tools/m1test/regress_m1.py` | **52 / 52** | 单人/商店/暂停/结算/联机入口核心回归全绿 |
| `tools/m1test/coop_matrix.py` | **20 / 20** | **新 `release_v202` vs 线上 `release_v201`** 新/新、新/老、老/新双向无缝互通、0 pageerror |

## 实机验收截图（均已人工肉眼复核）
- 手机 390 修前（`?telfix=0` 巨型粉盘）vs 修后（射程外零假预警 + 射程内柔和蓄力珠）并排对照图：`shots/telfix_before_after_m390.jpg`
- 电脑 1280×720 射程内粉/紫双柔和蓄力珠实机图：`shots/telfix_after_d1280.jpg`
- WebGL 敌弹置顶留档：`shots/ebtop_gl_on.jpg`
