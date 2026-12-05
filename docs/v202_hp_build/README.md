# `release_v202_hp`（v2.0.2 热修完整版：`[TELFIX]` + `[HITPERF]`）构建与独立复测归档

> 生成时间：2026-12-05 15:22 北京时间  
> 构建链：`release_v201` (`e7ad7050f1f057a65b4f0cf21e95d698`) → `release_v202` (`f3034b27aa759b59a38ec1a01b972446`, `[TELFIX]`) → **`release_v202_hp`** (`6a20702c8f9fec4d6669bbcd3668a7a7`, `[HITPERF]`)  
> 发布状态：**本机出品并完成全量独立复测（严守 D29 尚未部署生产服，未触碰线上 `release_v201` 与 `lbsrv`）**

---

## 1. 产物信息与可复现构建命令

| 项 | 值 |
|---|---|
| 目录 | `release_v202_hp/` |
| `index.html` MD5 | `6a20702c8f9fec4d6669bbcd3668a7a7` |
| `index.html` 体积 | 原始 `1,627 KB` / gzip **`552.4 KB`**（`567,912 B` ≤ 600 KB 红线） |
| 模拟 4G 首屏可玩 | **`3.51s`**（≤ 4.0s 红线） |
| 新增外置脚本 | `release_v202_hp/hitperf/hitperf-core.js`（ES 语法检查 0 错） |
| `version.json` | `ver: "2.0.2"`, `date: "2026-12-05"`, `theme: "winter"`, `glRollout: 0.1`, `headline: "电脑团战更丝滑，打击感升级，修好大粉盘！"` |
| 一键回退 URL 参数 | `?hitperf=0`（关闭本轮优化与新受击动画）、`?telfix=0`（关闭蓄力盘修复）、`?gl=0` / `?gl=1`（覆盖 WebGL） |

复现构建命令：
```bash
python3 tools/apply_hitperf.py --src release_v202 --out release_v202_hp
node tools/syntax_check.mjs release_v202_hp/index.html
node --check release_v202_hp/hitperf/hitperf-core.js
```

---

## 2. 本轮 `[HITPERF]` 核心改动清单

1. **彻底消除团战频繁冻结感**：
   - 取消 `HITFX.hitStop`（普通暴击 50ms）与普通暴击击杀 22ms 的整屏硬冻结；
   - 仅保留精英/Boss 击杀时一次极短 **`24ms` 轻顿帧（全局冷却 `≥ 0.8s`）**，并将 `GFXM4.FEEL2` 精英慢动作收敛为顺滑 `45ms × 0.72`（Boss `80ms × 0.60`）。
2. **PC 网页版地图中央提速（2D 降负 + 真硬件显卡默认开 WebGL）**：
   - 具备真硬件显卡（排除 SwiftShader / llvmpipe / Basic Render 等软渲染黑名单）的 PC 桌面网页版默认自动开启 WebGL（仍保留 3 秒自动退 2D 自检与 `version.json` `glRollout: 0` 远程熔断）；
   - 修复原自动开 WebGL（未传 `?gl=1`）时 `#gameCanvas` 被设为 `{ alpha: false }` 导致顶层不透明黑画布盖住 `#pixiCanvas` 的隐藏缺陷；
   - 设置与暂停菜单新增 **「高速渲染：自动 / 开启 / 关闭」**（持久化 `tudou_gl_pref_v1`），运行时切「关闭」立即平滑切回 2D；
   - PC 纯 2D 大屏减负：初始像素预算收紧至 `1.35e6`（1920×1080 → `1555×874`），大屏 2D（`vw*vh > 1.2e6`）跳过软件 `lighter` 全屏光晕混合与 84 万像素每帧 `cliffShade` 线性渐变、跳过二层视差与中央冗余云影/摇草/飘尘过绘；WebGL 模式下无冰冻/燃烧/减速等状态叠加的普通怪直接跳过空转 2D 外壳绘制。
3. **怪物命中动画重塑（2D & WebGL 视觉统一、零运行时离屏开销）**：
   - 加载怪物序列帧后一次性离线预烘焙纯白剪影（2D 供 `rec.whiteImg`，WebGL 供 `rec.pixiWhiteFrames`），彻底消除 2D 每帧 `drawTintedFrame` 的 `source-atop` 离屏刷新与 WebGL 受击闪回旧单图问题；
   - 升级为时间无关短促轮廓闪光（普通 `56ms` 纯白 / 暴击 `72ms` 暖金白）+ 入射方向弹性弹退（`6–9px`）+ 面积守恒横向压缩/纵向拉长过冲回弹 + 轻歪头阻尼回正；
   - 64 槽零分配接触点火花池：普通命中 3 条背离入射角锐利白红尖刺火花，暴击命中 4 角金白交叉星芒 + 微冲击圈，同时移除旧糊脸暴击大贴图。

---

## 3. PC 1920×1080 实机性能对比（本机 SwiftShader，对比比例见 `hitperf_bench.json`）

| 指标（75 怪地图中央，25 怪同屏受击闪白，锁 `?q=high`） | 修前（`?hitperf=0`） | 修后（默认开启） | 变化 |
|---|---:|---:|---:|
| 密集交火冻结帧占比（`HITFX.hitStop`） | **21.7%**（13/60 帧，8 次 50ms 冻结） | **0.0%**（0/74 帧，0 次硬冻结） | **-100%** |
| 地图中央 2D 平均帧耗时 / p50 | 62.04ms / 59.7ms | **48.69ms / 43.2ms** | **-21.5%** / -27.6% |
| 地图边缘 2D 平均帧耗时 / p50 | 24.73ms / 24.1ms | **24.23ms / 22.4ms** | 稳中略优 |
| 2D 受击离屏 `source-atop` 次数（`tintedFallbacks`） | 1,349 次 | **0 次**（604 次直画预烘焙白剪影） | **-100%** |
| 1080p 2D 画布尺寸 | `1920×1080` | **`1555×874`** | 像素减负 34% |
| PC 1280×720 无 `?gl=1` 自动开 WebGL | 仅 10% 桶内 | **自动启用**（中央亮度 89.9 零黑屏、GL 白闪 + 跳 2D 壳生效） | 真显卡默认高速渲染 |

---

## 4. 全量独立零回归测试汇总（**199 / 199 PASS + 2,160 局平衡模拟 PASS**）

全部 15 套测试均针对最终产物 `release_v202_hp`（MD5 `6a20702c8f9fec4d6669bbcd3668a7a7`）在本机严格顺序实测完成，全程 **0 失败、0 `pageerror`、0 静态资源 4xx/5xx**：

| 序号 | 测试套件 | 通过 / 总数 | 关键验证点 |
|---:|---|---:|---|
| 1 | `tools/perf3test/test_hitperf.py` | **8 / 8** | 冻结帧 21.7%→0%、精英 24ms/0.8s 冷却、PC 1080p 2D -21.5%、0 `tintedFallbacks`、PC 默认开 GL 非黑屏、设置三态持久化、3×4 受击连拍图、`?hitperf=0` 回退 |
| 2 | `tools/perf3test/test_telfix.py` | **6 / 6** | `?telfix=0` 复现 467px 粉盘 vs 默认零假预警与柔和蓄力珠、极值防御、四类怪与联机兼容 |
| 3 | `tools/perf3test/test_ebtop.py` | **7 / 7** | WebGL 模式下近身与 Boss 顶层敌弹补画置顶、24 颗封顶、`?ebtop=0` 回退 |
| 4 | `tools/perf3test/test_perf3.py` | **16 / 16** | 软渲染跳过 GL、FPS 胶囊、234 贴图预解码、对象池/字形条/红晕烘焙、延迟存档、灰度与远程 `glRollout=0` 熔断 |
| 5 | `tools/m4test/test_gfx2.py` | **15 / 15** | Q2 自动/锁档、11 怪序列帧、1280×800 2D 局部光照、FEEL2、HUD2、WebGL 2 Draw Calls |
| 6 | `tools/icon1test/no_emoji.py` | **4 / 4** | 手机 390 + 电脑 1280 全界面 DOM & Canvas 零违规 emoji |
| 7 | `tools/m7test/test_pn1.py` | **10 / 10** | v2.0.2 新公告首弹、往期切 v2.0.1、战中不打扰、波间横幅与强制更新小卡 |
| 8 | `tools/m7test/test_theme1.py` | **8 / 8** | 冬季大厅日期窗、节日装扮开关、战斗零开销 |
| 9 | `tools/m7test/test_compat.py` | **8 / 8** | 老内核无 `roundRect` 兼容补丁与异常保护 |
| 10 | `tools/m7test/test_audit.py` | **9 / 9** | gzip 552 KB、4G 首屏 3.51s、50 局双 RNG 确定性、每日挑战不污染周榜 |
| 11 | `tools/m7test/test_m8_s3.py` | **8 / 8** | 15 特工规则、危险 0–5、辅助滑块、大嗓门第 15 波稳定性 |
| 12 | `tools/m2test/test_perf1.py` | **28 / 28** | M2 性能底座、动态 DPR、贴花烘焙、视口裁剪、`/__perf` 遥测与 `?perf1=0` |
| 13 | `tools/m1test/regress_m1.py` | **52 / 52** | 手机 390 + 电脑 1280 单人开局/暂停/商人/选角记忆/建房/榜单/任务/邀请全流程 |
| 14 | `tools/m1test/coop_matrix.py` | **20 / 20** | `release_v202_hp` vs 线上 `release_v201`（新/新、新/老、老/新）三组合双向无缝互通 |
| 15 | `tools/m7test/balance_sim_s3.py` | **2,160 局 PASS** | 平均阵亡波次 8.15、危险 1 胜率 48.33%、全角色 37.5–62.5%、最大标签比 1.27（数值零变动） |

---

## 5. 实机验收截图（均已人工肉眼复核）
- `shots/hitperf_hit_filmstrip.jpg`：2D 普通命中 / 2D 暴击命中 / WebGL 暴击命中 3×4 连拍图（0ms / 22ms / 72ms / 125ms）
- `shots/hitperf_settings_m390.jpg` & `shots/perf3_pause_m390.jpg`：设置与暂停菜单新增「高速渲染」开关排版
- `shots/telfix_before_after_m390.jpg`：巨型粉盘修前 vs 柔和蓄力珠修后对照
- `shots/pn1_full_m390.jpg`：v2.0.2 更新公告木牌实机弹窗
