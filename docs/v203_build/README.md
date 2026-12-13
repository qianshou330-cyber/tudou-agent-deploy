# `release_v203`（v2.0.3 联机与全端深度审计修复版：`[AUDITFIX]`）构建与独立复测归档

> 生成时间：2026-12-13 22:05 北京时间  
> 构建链：`release_v202_m`（`e713c6cbe28e761a774e56e6e4ca3398`，线上冻结版） → **`release_v203`**（`397a459bd8997f8d1e0677fba5bd2f1e`，`[AUDITFIX]`）  
> 同步加固后端：`server_deploy/relay-node/server.js`（MD5 `fc15dd7b74fdbd6dea8ff892b96de625`）与 `lbsrv_build/server/lb_server.py`  
> 发布状态：**本机出品并完成 4/4 独立子 Agent 复审 + 313/313 自动化测试 + 2,160 局 S3 平衡模拟全绿（严守 D29 尚未部署生产服，未触碰线上服务、同机共存服务与全部已冻结 `release_*` 目录）**

---

## 1. 产物信息与可复现构建命令

| 项 | 值 |
|---|---|
| 产物目录 | `release_v203/` |
| 基线目录（冻结零改动） | `release_v202_m/`（MD5 `e713c6cbe28e761a774e56e6e4ca3398`） |
| `release_v203/index.html` MD5 | **`397a459bd8997f8d1e0677fba5bd2f1e`** |
| `release_v203/index.html` 体积 | 原始 `1,735,505 B` / `gzip` **`573 KB`**（`test_audit.py` 口径，严守 ≤ 600 KB 红线） |
| 模拟 4G 首屏可玩 | **`3.61s`**（≤ 4.0s 红线） |
| 新增外置核心脚本 | `release_v203/auditfix/auditfix-core.js`（`23,967 B`，MD5 `dc34d4a5c51c5b651609b0ef04433654`，与 `tools/auditfix_src/auditfix-core.js` 逐字节一致） |
| `version.json` | `ver: "2.0.3"`, `date: "2026-12-13"`, `theme: "winter"`, `glRollout: 0.1`, `headline: "联机更稳不卡顿，全面修好手感与商店问题！"` |
| 一键回退 URL 参数 | `?auditfix=0`（整包回退，兼容沿用 `?mobperf=0` / `?hitperf=0` / `?telfix=0` / `?gl=0`） |
| 语法与静态扫描 | `node tools/syntax_check.mjs release_v203/index.html`（7 段内联脚本 0 错）、外置 JS `node --check` 0 错、`no_emoji.py` 0 违规、`privacy_scan.py` 0 命中 |

复现构建命令：
```bash
python3 tools/apply_auditfix.py --src release_v202_m --out release_v203
node tools/syntax_check.mjs release_v203/index.html
node --check release_v203/auditfix/auditfix-core.js
node --check server_deploy/relay-node/server.js
python3 -m py_compile lbsrv_build/server/lb_server.py
```

---

## 2. 本轮 `[AUDITFIX]` 4 大维度修复总览（含 Q1-A / Q2-A / Q3-A / Q4-A）

### 维度 A：联机同步、房间迁移与中继加固
1. **单包广播替代逐客复制（COOP-06 / HPERF-01）**：房主发送房间快照严格走无 `to` 单包广播（经实测抓包 `host_main` 326 帧、`mig_host` 184 帧、迁移新房主 `mig_guestB` 88 帧全部 `snap_with_to === 0`，单包最大仅 `2,392 B`），大幅压低上行与服务端 CPU。
2. **断线清幽灵、固定槽位配色与房主迁移零冻结（COOP-01 / COOP-02 / COOP-03）**：
   - 客机断线后立即清理对应 `game.allies` 与其残留炮台，留存队友保持原有固定槽位标签与配色（P2 掉线后 P3 仍为 P3 绿色不错位）；
   - 3 人房房主迁移自动重置客机 `lastSnapSeq` 彻底消除画面冻结，中继 `promoteFrom` 同步清空新房主 `next.meta.peerId = ''`，`onClose` 严校 `role === 'guest'`；
   - 房主战中 WS 断开切真单人（`handleHostWsLost`）时同步清理 AI Bot 队友与 Bot 炮台、将携带中的能量石归还至 `'ground'` 并复核 `REV.checkAllDown()`，结算页恢复完整 `#restartBtn`。
3. **联机准备锁防刷钱与客机无尽/预警同步（COOP-05 Q3-A / COMBAT-03）**：
   - 客机点击「准备」后双向禁用 `#shopRerollBtn` 与 `.buy-btn`，取消准备立即恢复，堵住准备态继续买卖刷钱漏洞；
   - 快照新增可选字段 `sn.spn` 实时向客机同步刷怪预警红叉，杜绝客机「空气贴脸刷怪」；
   - 修复联机无尽模式客机 `endless_start` 漏加 `maxHp += gl; hp += gl`，以及客机 T4 武器同步不降阶。
4. **中继与榜单后端并发/安全加固（SRV-RELAY / SRV-LB）**：
   - `server_deploy/relay-node/server.js`：64KB 载荷上限、300 帧/秒超频踢出（4009）、`cf-connecting-ip` 优先限流、快路径严禁 `"to"`、第二个 `"type"`（`indexOf('"type"', 16) === -1`）及任何 `\u` Unicode 转义（彻底封堵 `\u005fsys`/`\u0074o` 伪造绕过）；
   - `lbsrv_build/server/lb_server.py`：同 `runId` 并发幂等防 500、每日挑战日期严格校验 + 并发严格 3 次限额、16KB 载荷上限、单 SQL JOIN + TTL 城市榜缓存、`/api/lb/daily` 仅覆写传入的 `frame`/`title` 并立即失效 `board` 缓存。

### 维度 B：割草战斗、武器物理与角色规则
1. **高速子弹防穿墙（CCD）与独立空间查询缓冲（PHYS-08 / COMBAT-06 / REENTRY）**：高速弹丸执行分段连续碰撞检测；重构零分配空间网格独立查询缓冲，棱镜激光链式查询不再踩坏外层循环缓冲区。
2. **队友触发隔离与近战防误伤（COMBAT-ISO / COMBAT-NOWPN-ALLY）**：队友开火绝不误触发房主蓄电电容/枪械 6 件计数；近战砍树触发第 6 击蓄电电容增加 `tree` 守卫；联机「和平土豆」队友初始化零武器且不发射武器。
3. **贴墙炮台防自毁、半血复活与破土保护（COMBAT-02 / 05 / 07）**：贴墙炮台出膛坐标回夹竞技场内，消除第 0 帧即被越界删除问题；联机倒地队友复活维持半血与合理无敌帧（`invuln <= 0.65`）；精英裂变子怪补齐 `spawnAnim` 破土保护，防止瞬间贴脸秒人。
4. **特工专属规则边界（PHYS-02 / 05 / ECON-02）**：`speedPct = -150%` 时移速下限钳制 `>= 30%` 绝不方向反转；原始 6 件满血吃果绝不反扣血；和平土豆波末放生结算准确入账。

### 维度 C：商店经济、波次闭环与操控状态流转
1. **独臂土豆 1 槽升阶与替换（PHYS-03 Q2-A）**：独臂单武器槽商店正常刷新武器，支持同款自动升阶（T1→T2）与异款折抵替换；修复 T4 武器回收界面金币结算 `NaN` 漏洞（PHYS-04）。
2. **无尽 W25→26 词条弹窗与波尾结算防重入（PHYS-01 / ECON-03 / ECON-05）**：
   - 新增 `S2.isMutOpen()`，在主循环 `update(dt)` 开头早退并在弹窗前先调用 `ShopNPC.resolvePending()`，彻底根除词条弹窗期间 16ms 后二次触发 `finishWave()` 导致双倍发钱、双倍扣债、背景重开 20s 商店的隐蔽 Bug；
   - 波尾吸金确保残箱与经验材料无损回收，宝箱连点加防重入锁绝不重复领奖或负计数。
3. **单人商人防误变大祭司与多层弹窗/新手教学修复（REV-PRIEST-01 / FLOW-01 / 02 / 04 / 06）**：
   - 修复单人 `revive.js` 在 `clock === 0` 时把波间普通商人误渲染为紫色大祭司的问题；
   - 修复多层弹窗（`#pnOverlay` + `#paSettingsOverlay`）单次 `Esc` 穿透关闭、开店 `Space` 误触发冲刺与单人 2× 进店自动降回 1×；
   - 修复重开两局残留与念咒音效未停问题，确保连续重开无 `rAF` 叠加加速；
   - 修复新手教学 `tutMarkFeatured` 漏查 `#shopGrid .shop-item` 以及聚光灯 200ms 飞行动画期间吞首击的问题，教学退出彻底清理 DOM 且真实点击严格单发（`clicks === 1`）。

### 维度 D：高频性能、对象池与跨端画面适配
1. **高频对象池真复用与掉落物无损合并（PERF-08 / 09 / 14）**：`PERF3.swapPop` + `allocFloat` 实现真同引用复用并彻底复位 10 个扩展字段；`drops` 超过 180 个时执行材料与经验 100% 守恒合并；导出 `PERF3.isReduceMotionCached`。
2. **渲染与交互健壮性（REND-01 / 02 / 04 / 06 / 07 / 12 / PERF-01 / 03）**：
   - 修复主角朝左时武器上下倒置镜像问题；
   - 修复手机横屏 `640×360` 与 `844×390` 商店底部栏遮挡与顶部角标重叠，验证手机竖屏 `390×844` HUD 零重叠；
   - 验证 S3 新增角色结算页渲染正常、禁用 `localStorage` 隐私模式 0 崩溃、WebGL 异常 `fallback()` 彻底释放 `#glCanvas` 显存并平滑回退 2D。

---

## 3. 四位独立只读子 Agent 最终核验（4 / 4 `VERDICT: PASS`）

4 位独立只读子 Agent 经三轮深度代码审查 + 实机测试脚本核验 + 实机截图目视复查，全部针对最终冻结产物 **`release_v203/index.html`（MD5 `397a459bd8997f8d1e0677fba5bd2f1e`）** 签发通过结论：

| 子 Agent 角色 | 审查覆盖维度 | 最终裁定 |
|---|---|---|
| `Combat & Physics Verifier` | CCD 碰撞、独立查询缓冲、队友触发隔离、炮台回夹、裂变破土、和平/原始/移速边界 | **`VERDICT: PASS`** |
| `Economy Input & State Verifier` | 独臂 1 槽升阶/替换、T4 回收、宝箱锁、无尽词条防重入、单人商人形态、多层 Esc、教学聚光灯 | **`VERDICT: PASS`** |
| `Perf Visual & Server Verifier` | 对象池真复用、掉落合并守恒、横竖屏商店与朝左武器渲染、WebGL 回退、隐私模式、`lb_server.py` | **`VERDICT: PASS`** |
| `Coop Sync & Relay Final Verifier` | 单包广播、断线清幽灵、固定槽位配色、3 人房迁移、`handleHostWsLost` 清 Bot/能量石、`relay-node` 防 Unicode 绕过 | **`VERDICT: PASS`** |

---

## 4. 性能基准（零退步且持续优异）

| 实机测试场景（第 15 波 75 怪满载，本机 SwiftShader 比例基准） | 修前基线（关优化） | `release_v203` 实测 | 改善幅度 |
|---|---:|---:|---:|
| **手机 `390×844` DPR=2（iPhone Safari 2D 稳态）** | 65.09ms（p95 78.8ms） | **27.92ms（p95 37.9ms）** | **-57.1%**（p95 **-51.9%**） |
| **大屏手机 `412×915` DPR=3（微信安卓 2D 稳态）** | 66.13ms（p95 79.7ms） | **28.24ms（p95 38.2ms）** | **-57.3%**（p95 **-52.1%**） |
| **PC `1920×1080` 地图中央 2D（25 怪闪白）** | 60.73ms / 冻结帧 **18.5%** | **36.99ms** / 冻结帧 **0.0%** | **-39.1%** / 冻结帧 **-100%** |
| **模拟 4G 首屏可玩时间 / `index.html` gzip** | 红线 ≤ 4.0s / ≤ 600 KB | **`3.61s` / `573 KB`** | 全达标 |

---

## 5. 全量独立测试汇总（**313 / 313 PASS + 2,160 局平衡模拟 PASS**）

全部 25 套测试（2 套全新联机/单人审计闭环 + 23 套历史零回归，原始汇总见 [`regress_summary.json`](regress_summary.json)）均针对同一最终构建 `release_v203`（MD5 `397a459bd8997f8d1e0677fba5bd2f1e`）顺序跑通，全程 **0 失败、0 `pageerror`、0 `console.error`、0 HTTP 4xx/5xx**：

| 序号 | 测试套件 | 通过 / 总数 | 核心验证 |
|---:|---|---:|---|
| NEW-01 | `tools/auditfixtest/test_coop_e2e.py` | **28 / 28** | 中继限流/防注入 + 榜单并发/缓存 + 桌面/手机/3 人联机建房→战斗→预警→商店准备锁→断线→房主迁移→无尽 W25→房主断网转单人→连续重开 |
| NEW-02 | `tools/auditfixtest/test_solo_e2e.py` | **27 / 27** | 多层 Esc、朝左武器、CCD/缓存重入、贴墙炮台、负移速钳制、单人商人、独臂 1 槽、T4 回收、宝箱锁、掉落合并、对象池复用、横竖屏布局、教学聚光灯、隐私模式、WebGL 回退 |
| REG-01 | `tools/perf3test/test_mobperf.py` | **7 / 7** | 手机 390/412 2D 降耗 >57%、像素预算、Safari WebGL 防误杀、`@1x` 怪图、空间哈希软分离 |
| REG-02 | `tools/perf3test/test_hitperf.py` | **8 / 8** | PC 1080p 2D 降耗 -39.1%、冻结帧 0%、精英 24ms 轻顿帧、自动 GL 与「高速渲染」开关 |
| REG-03 | `tools/perf3test/test_telfix.py` | **6 / 6** | 远程怪蓄力预警零假膨胀与柔和蓄力珠 |
| REG-04 | `tools/perf3test/test_ebtop.py` | **7 / 7** | WebGL 顶层敌弹补画与 24 颗封顶 |
| REG-05 | `tools/perf3test/test_perf3.py` | **16 / 16** | 帧率胶囊、预解码、字形条、延迟存档、灰度与远程熔断 |
| REG-06 | `tools/m4test/test_gfx2.py` | **15 / 15** | Q2 自动/锁档、11 怪序列帧、4 场景地表、GL 2 Draw Calls |
| REG-07 | `tools/icon1test/no_emoji.py` | **4 / 4** | 手机 390 + 电脑 1280 全界面零违规 emoji |
| REG-08 | `tools/m7test/test_pn1.py` | **10 / 10** | v2.0.3 公告首弹、往期切 v2.0.2、战中不打扰与强制更新小卡 |
| REG-09 | `tools/m7test/test_theme1.py` | **8 / 8** | 冬季大厅日期窗、开关与战斗零开销 |
| REG-10 | `tools/m7test/test_compat.py` | **8 / 8** | 老内核无 `roundRect` 兼容补丁 |
| REG-11 | `tools/m7test/test_audit.py` | **9 / 9** | gzip 573 KB、4G 首屏 3.61s、50 局双 RNG 确定性、每日挑战隔离 |
| REG-12 | `tools/m7test/test_m8_s3.py` | **8 / 8** | 15 特工规则、危险 0–5、辅助滑块、大嗓门 W15 性能 |
| REG-13 | `tools/m7test/test_ta_shop2.py` | **7 / 7** | 艺术字 L1–L5、手机常驻三行属性、桌面 880px 商店 |
| REG-14 | `tools/m7test/test_m7a.py` | **7 / 7** | 前期 6 波缓坡、单人 2× 加速、DPS 浮层 |
| REG-15 | `tools/m7test/test_m7b.py` | **5 / 5** | 8 标签 6 件质变与 20 原创道具图标 |
| REG-16 | `tools/m6test/test_m6.py` | **11 / 11** | 每日挑战、图鉴徽章、30 项成就、联机战术标记 |
| REG-17 | `tools/m2test/test_perf1.py` | **28 / 28** | M2 动态 DPR、贴花缓存、视口裁剪、`/__perf` 上报 |
| REG-18 | `tools/m1test/regress_m1.py` | **52 / 52** | 手机 390 + 电脑 1280 单人/暂停/商人/选角记忆/建房/榜单/任务全流程 |
| REG-19 | `tools/m1test/coop_matrix.py` | **20 / 20** | `release_v203` vs 线上 `release_v202_m`（新/新、新/老、老/新）无缝互通 |
| REG-20 | `tools/m7test/test_lbsrv_v2.py` | **10 / 10** | S3/危险 0–5/辅助禁榜/每日 `mutId` 计分/D38 头像框称号白名单 |
| REG-21 | `tools/m6test/test_lbsrv_daily.py` | **6 / 6** | `/api/lb/daily` 3 次上限、防作弊、周榜隔离 |
| REG-22 | `tools/m5test/test_lbsrv_s2.py` | **6 / 6** | 旧库迁移与 S1/S2 隔离 |
| REG-23 | `tools/m7test/balance_sim_s3.py` | **2,160 局 PASS** | 平均阵亡波次 8.15、D1 胜率 48.33%、全角色 37.5–62.5%、最大标签比 1.27 |

---

## 6. 实机验收截图归档（17 张 JPG，零 PNG，全部经肉眼与子 Agent 核验）

- **联机实机（`coop/`，9 张 JPG + 2 份 JSON 抓包摘要）**：
  - `coop/coop_01_wave1_host.jpg` & `coop/coop_01_wave1_guest.jpg`：桌面房主 + 手机客机第 1 波同房开火与刷怪预警同步；
  - `coop/coop_02_merchant_host.jpg` & `coop/coop_02_merchant_guest.jpg`：第 1 波结束双端同步进入商人营业；
  - `coop/coop_03_shop_guest.jpg`：客机商店买装与 Ready 锁按钮界面；
  - `coop/coop_04_wave2_host.jpg` & `coop/coop_04_wave2_guest.jpg`：双端同步进入第 2 波；
  - `coop/coop_05_migrated_host.jpg` & `coop/coop_05_migrated_guest.jpg`：3 人房主掉线后无缝迁移新房主并继续同步战斗。
- **单人实机（`solo/`，8 张 JPG + 1 份 JSON）**：
  - `solo/solo_01_facing_lr.jpg`：主角朝左/朝右武器反镜像并排对照；
  - `solo/solo_02_merchant_check.jpg`：单人波间正常商人外观（零误变紫大祭司）；
  - `solo/solo_02_land_shop_640x360.jpg` & `solo/solo_02_land_shop_844x390.jpg`：手机双横屏商店无遮挡无重叠实拍；
  - `solo/solo_03_s3_end.jpg`：S3 独臂土豆结算页渲染；
  - `solo/solo_04_restart_run2.jpg`：连续重开第 2 局零状态残留；
  - `solo/solo_05_webgl_battle.jpg`：WebGL 战斗实拍（随后验证平滑回退 2D）；
  - `solo/solo_06_hud_overlap_check.jpg`：手机竖屏 `390×844` 战斗 HUD 零重叠核验。
