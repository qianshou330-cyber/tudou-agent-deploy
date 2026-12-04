# M5 出品记录：`release_s2`（新赛季玩法：编队、精英词缀、武器进化、机制道具、Boss 三阶段、无尽词条、lbsrv 赛季隔离）

> 出品时间：2026-12-04 13:57 北京时间
> 状态：**本机出品、121 项独立复测 0 失败；未上线、未触碰生产服务器**（上线时机建议按既定方案选周一 00:00 开新赛季）。

## 1. 产物与 md5 链

| 项 | 值 |
|---|---|
| 基线 | `release_gfx2/index.html`，md5 `fa34f2e65d2c134cc0141b49663c71ec` |
| **产物** | `release_s2/index.html`，md5 **`646afb3b7598b7b3dff53fdb067bdd60`**（`BV = 's2-20261204'`，35 处锚点全命中，39 处 `[S2]` 标记） |
| 核心源码 | `tools/s2_src/s2_core.js`（md5 `21eefc17b42071e09a3d3dc42538d3e4`）+ `tools/apply_s2.py` |
| 后端升级 | `lbsrv_build/server/lb_server.py`（自动兼容旧 S1 SQLite 库，零停机增量迁移） |
| 一键关闭开关 | `?s2=0`（完全回退至 `release_gfx2` 玩法，隔离 S2 道具与机制） |

重建命令：
```bash
python3 tools/apply_s2.py --base release_gfx2 --out release_s2
node tools/syntax_check.mjs release_s2/index.html
```

## 2. 核心玩法与后端改动（B1–B4）

1. **B1 波次编队、波次事件与群体 AI**
   - 5 种战术编队（第 3 波起按波次定时触发并绘制地面虚线/红叉预警）：`ring`（环形合围）、`line`（冲锋阵列）、`sniper_tri`（狙击三角）、`phalanx`（盾卫方阵）、`escort`（精英护卫队）。
   - 8 种波次事件（疾风波、精英潮、材料雨、巨兽降临、远程齐射、自爆狂潮、补给空投、双倍经验）。
   - 软分离力调优至 `0.58`（减少敌群重叠），并赋予 30% 近战怪绕侧包抄 AI。
2. **B2 精英 6 词缀与联机同步**
   - 6 种词缀：`swift`（疾速）、`shield`（护盾：独立护盾值 + 吸收伤害 + 护盾未破免疫击退）、`split`（分裂：死亡生 3 只小怪）、`frenzy`（狂暴：半血增伤增速）、`vortex`（牵引：周期拉扯玩家）、`vamp`（吸血：命中回血）。第 5–9 波 1 词缀，第 10 波起最多 2 词缀；击败词缀精英额外掉落材料与概率宝箱。
   - **联机兼容**：主机在敌人快照尾部新增第 7 项可选词缀数组 `e[6]`；新客机解析并渲染词缀光环与标签，老客机自动忽略，零报错、零失步。
3. **B3 8 把 T4 武器进化与 8 件机制型道具**
   - **T4 武器进化**（每局最多进化 2 把，需满级 T3 + 对应核心道具，在商店检视条点击 `#doEvolveBtn` 进化）：
     `smg→加特林(gatling)`、`shotgun→龙息霰弹(dragon_breath)`、`laser→棱镜射线(prism_laser)`、`rocket→集束导弹(cluster_rocket)`、`knife→影刃冲刺(shadow_blade)`、`scythe→死神镰刀(reaper_scythe)`、`wrench→无人机工厂(drone_wrench)`、`watch→绝对零度(frost_watch)`。保留原 `wInst.id` 以完全兼容弹道美术、羁绊与老联机客机。
   - **8 件 S2 机制道具**（均标 `s2: true`，`?s2=0` 自动隔离）：`orbit_sat`（轨道卫星）、`ricochet`（跳弹核心）、`revenge_heart`（复仇之心）、`mag_coil`（磁暴线圈）、`lucky_coin`（幸运硬币）、`berserk_mask`（狂战面具）、`flame_boots`（烈焰靴）、`scarecrow`（替身稻草人：每波一次致命保命留 1 血）。
4. **B4 Boss 三阶段、无尽模式 3 选 1 词条与 lbsrv S2 赛季隔离**
   - **Boss 三阶段**：66% 血进二阶段、33% 血进三阶段，触发 1 秒金环无敌、头顶台词气泡与护卫刷怪，配合 M4 的 Boss 血条 66%/33% 刻度直观可读。
   - **无尽第 21 波起**：每 5 波弹出 `#s2MutOverlay` 3 选 1 全局环境词条（如「极速狂潮 ×1.20」「双词缀精英 ×1.25」「战时通胀 ×1.15」），叠乘无尽积分倍率（上限 3.0×）。
   - **城市榜后端 (`lb_server.py`) 与前端切换栏 (`#s2SeasonBar`)**：
     - `init_db()` 幂等自动为旧库 `runs` 表补列 `season INTEGER NOT NULL DEFAULT 1`、`endless_wave INTEGER NOT NULL DEFAULT 0` 与索引 `idx_runs_season_week`；旧历史数据自动归入 S1 荣誉榜。
     - `POST /api/lb/run` 支持可选 `sv`（缺省为 1，完全兼容老客户端）、`endlessWave`、`mutMult`（服务端封顶 `MAX_MUT_MULT = 3.0`，且单局仍受 `RUN_CAP = 100000` 与 `kill_cap` 防作弊保护）。
     - `GET /api/lb/board?season=1|2` 严格隔离 S1 荣誉榜与 S2 新赛季榜，并返回个人最高无尽波次 `maxEndlessWave`。

## 3. 数值平衡校验与 `WEEKLY_CAP` 复核

使用 `python3 tools/m5test/balance_sim.py` 对 9 角色 × 3 难度 × 40 随机种子（S1 1,080 局 vs S2 1,080 局）做确定性数值模拟（详见 `balance/balance_sim.json`）：

| 指标 | S1 基线（1,080 局） | S2 新赛季（1,080 局） | 变化 | 阈值（±15%） |
|---|---:|---:|---:|---|
| 20 波综合通关率 | 9.17%（普通 26.39% / 困难 1.11%） | **10.37%**（普通 29.72% / 困难 1.39%） | +1.20pp（相对 +13.09%） | ✅ PASS |
| 平均阵亡波次 | 5.27 波 | **4.67 波** | -0.60 波（相对 -11.39%） | ✅ PASS |

- **`WEEKLY_CAP = 300000` 复核结论**：S2 引入无尽词条倍率（上限 `3.0×`），单局有效分仍由服务端 `RUN_CAP = 100000` 封顶，每日 5 局加权上限 `DAILY_CAP = 120000`、每周上限 `WEEKLY_CAP = 300000`（约需高分日满 2.5 天达成）。按模拟结果，普通与高玩周贡献差距保持健康梯度，**维持 `WEEKLY_CAP = 300000` 无需膨胀调整**，避免破坏 S1/S2 跨赛季对比观感。

## 4. 独立复测汇总（共 121 项，0 失败）

| 套件 | 结果 | 关键验证点 |
|---|---|---|
| `tools/m5test/balance_sim.py` | **1/1 PASS** | 2,160 局确定性数值对照，通关率与阵亡波次偏差均 ≤15% |
| `tools/m5test/test_lbsrv_s2.py` | **6/6 PASS** | 旧库幂等迁移、老客户端兼容、`sv=2/endlessWave/mutMult`、防作弊 `kill_cap`、S1/S2 榜严格隔离 |
| `tools/m5test/test_s2.py` | **14/14 PASS** | 5 编队 + 8 事件；6 精英词缀 + 护盾/分裂 + 联机第 7 项同步；商店 T4 进化与 2 把上限 + 8 机制道具效果；Boss 三阶段；无尽 W21 3 选 1 弹窗；S2/S1 榜切换；`?s2=0`；0 pageerror |
| `tools/m2test/test_perf1.py` | **28/28 PASS** | 动态 DPR、贴花缓存差异 0.229%、视口裁剪、`/__perf`（`v=s2-20261204`） |
| `tools/m1test/regress_m1.py --site new` | **52/52 PASS** | m390 + d1280 全流程 0 pageerror、0 console.error |
| `tools/m1test/coop_matrix.py` | **20/20 PASS** | `newH_newG`、`newH_oldG`、`oldH_newG` 全通过、0 pageerror |

## 5. 实拍截图

- 编队预警：`m5/shots/s2_formation_telegraph.jpg`
- 精英 6 词缀与分裂实战：`m5/shots/s2_elite_affixes.jpg`
- 商店 T4 武器进化按钮与 8 机制道具：`m5/shots/s2_shop_evolve_btn.jpg`
- Boss 第 3 阶段（1s 无敌金环 / 台词 / 护卫预警）：`m5/shots/s2_boss_phase3.jpg`
- 无尽第 21 波 3 选 1 全局词条弹窗：`m5/shots/s2_endless_mutation_modal.jpg`
- 城市榜 S2 新赛季 / S1 荣誉榜切换栏：`m5/shots/s2_lb_season_switch.jpg`
