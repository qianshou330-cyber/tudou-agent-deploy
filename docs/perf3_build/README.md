# `release_perf3`（v2.0.1 流畅版）构建与独立复测记录

- **产出时间**：2026-12-04 20:30 北京时间
- **基线**：`release_v2_s3`（md5 `3b5fb0ef24cedd15d6485f719fb49f93`）
- **产物**：`release_perf3/index.html`（md5 `860e04feb05658082c0306a3d96c2ac5`）+ `release_perf3/version.json`（`ver: "2.0.1"`, `theme: "winter"`, `glRollout: 0.1`）
- **复现命令**：`python3 tools/apply_perf3.py --src release_v2_s3 --out release_perf3`
- **URL 回退开关**：`?perf3=0` 一键关闭全部 PERF3 改动回到 v2.0.0；`?gl=0` 强制 2D、`?gl=1` 强制 WebGL；`version.json` 中 `glRollout: 0` 可远程一键熔断切回 2D。

## 核心改动（P0–P4）
- **P0 遥测与显帧**：`/__perf` 上报扩展 7 个白名单字段（`f9` p99 ms、`lf` >33.3ms 长帧计数、`hz` 刷新率、`qt` 画质档、`ch` 角色、`gr` GL 退回原因、`fc` 帧率上限模式）；暂停菜单与大厅设置新增「显示帧率」「帧率上限（跟随屏幕 / 锁定 60）」双开关；实时帧率胶囊位于左下角武器栏上方（`z-index: 38`），零遮挡零 emoji；`tools/perf_report.py` 升级支持 D27 WebGL 灰度放量判定表。
- **P1 WebGL 自动灰度放量（D26/D27）**：支持 WebGL2 且排除软件渲染器（SwiftShader/llvmpipe 等），按持久化设备桶（`tudou_gl_bucket_v1` 0..99）与 `glRollout`（首期 10%）稳定分流；首 3 秒快速自检（均帧 >45ms 连续 3s 自动回退 2D）；远程 `glRollout: 0` 即时熔断。
- **P2 预解码与统一 rAF**：开战前异步 `img.decode()` 预热 234 张贴图；将 `ANIMFW` 心跳与 `cb1Loop` 两个多余 `requestAnimationFrame` 合并进主循环 `loop()` 统一驱动。
- **P3 零 GC 热路径与战中零写盘**：高频粒子/飘字/弹幕/碎屑改 swap-and-pop + 粒子/飘字对象池复用；伤害数字改 `TANum` 13 字形位图条（替代 192 缓存整清抖动）；低血红晕改为一次性离屏预烘焙（消除每帧 `createRadialGradient` 与 `localStorage.getItem`）；`saveCodex`/`saveAch`/`cb1Save` 在战斗中全部进延迟队列，于波次结束/暂停/结算/退出/`visibilitychange`/`pagehide` 统一落盘。
- **P4 高刷与 60fps+ 自适应（D39）**：所有设备默认跟随屏幕刷新率；自动画质降档阈值提档至 60fps（18.5ms / 24ms），降档阶梯为 粒子 → 光源 → DPR → 贴花 → 高刷屏降到底仍不稳时自动稳锁 60fps 节拍。

## 独立复测结果（201/201 + 2,160 局平衡模拟全绿）

| 套件 | 通过 / 总数 | 关键指标 |
|---|---:|---|
| `tools/perf3test/test_perf3.py` | 16 / 16 | 预解码 234、swapPop 41、对象池复用 14、TANum 字形条 3 张命中 90、低血缓存 1 次、战中核心写盘 0 次、灰度分桶与远程熔断通过、`perf_report.py` D27 判定通过 |
| `tools/icon1test/no_emoji.py` | 4 / 4 | 手机 390 + 电脑 1280 零违规 emoji |
| `tools/m7test/test_compat.py` | 8 / 8 | 老内核无 `roundRect` 兼容 |
| `tools/m7test/test_audit.py` | 9 / 9 | 50 局双 RNG 确定性 + 首屏体积 + 每日计分对齐 |
| `tools/m7test/test_pn1.py` | 10 / 10 | v2.0.1 公告弹窗、折叠展开、v2.0.0 往期切换、不停机波次横幅 |
| `tools/m7test/test_theme1.py` | 8 / 8 | 冬季主题窗口与零战中开销 |
| `tools/m7test/test_ta_shop2.py` | 7 / 7 | 艺术字 L1–L5 与商店改版 |
| `tools/m7test/test_m7a.py` | 7 / 7 | 前 6 波缓坡 + 单人 2× |
| `tools/m7test/test_m7b.py` | 5 / 5 | 8 标签 6 件质变 + 20 道具 |
| `tools/m7test/test_m8_s3.py` | 8 / 8 | 15 特工 + 危险 0–5 + 大嗓门 W15 |
| `tools/m2test/test_perf1.py` | 28 / 28 | 18 白名单遥测字段、0 多余字段、0 Cookie、动态 DPR/贴花/裁剪 |
| `tools/m6test/test_m6.py` | 11 / 11 | 每日挑战/图鉴/30 成就/联机标记 |
| `tools/m1test/regress_m1.py` | 52 / 52 | 核心战斗与功能回归 |
| `tools/m1test/coop_matrix.py` | 20 / 20 | 新/新、新/老、老/新（对比 `release_v2_s3`）零报错零失步 |
| `tools/m7test/test_lbsrv_v2.py` | 8 / 8 | 排行榜 S3/危险 0–5/每日隔离 |
| `tools/m7test/balance_sim_s3.py` | 2,160 局 PASS | 数值平衡零回归 |
| `tools/m2test/bench_desktop.py` | 基准对照 | 对比 `release_bugfix1`：1080p/1440p W1 降耗 40.5%–86.4%、W15 降耗 72.7%；对比 `release_v2_s3`：1920p DPR=2 W1 中位帧耗时 33.2ms → 16.7ms，全程 0 pageerror |
