# release_v2_s3（v2.0.0 冬季新赛季全量版）构建与验证记录

- **最终产物**：`release_v2_s3/index.html`（md5 `3b5fb0ef24cedd15d6485f719fb49f93`，约 1.62MB，经首屏资源拆分较原单文件 gzip 体积减少 79.5%）
- **版本声明**：`release_v2_s3/version.json`（`ver: "2.0.0"`, `date: "2026-12-04"`, `theme: "winter"`）
- **排行榜后端**：`lbsrv_build/server/lb_server.py`（默认 `CURRENT_SEASON=3`，旧库幂等自动补全 `season`/`danger`/`endless_wave` 与 `daily_runs.mut_id`，保留 S3/S2/S1 隔离与危险 0–5 筛选）

## 1. 可复现补丁链（均带 md5 白名单与 URL 回退开关）

| 阶段 | 脚本 | 输入 → 输出 | 产物 md5 | 核心内容 |
|---|---|---|---|---|
| 基线 | — | `release_m6` | `fe241518…` | M1–M6 全量基线 |
| Hotfix | `tools/apply_hotfix1.py` | `m6` → `m6_hf1` | `bb424439…` | 老内核 `roundRect` 补丁 + 渲染异常保护（`?nohotfix1=1`） |
| 体检修复 | `tools/apply_m7_audit.py` | `m6_hf1` → `m7_audit` | `6830221c…` | 每日挑战 `mutId` 计分对齐、每日不混入周榜、双 RNG 流、Boss P3/角色调平、首屏资源拆分（`assets_ext/`） |
| 手绘图标 | `tools/apply_icon1.py` | `m7_audit` → `icon1` | `57ba5015…` | 54 枚手绘切图（108 张 `@1x/@2x .webp`）、木牌弹窗统一、全界面零占位 emoji（`?noicon1=1`） |
| 更新公告 | `tools/apply_pn1.py` | `icon1` → `pn1` | `c7df0c03…` | 木牌三态不停机更新公告、`patch_notes/notes.json`、`version.json` 轮询、仅大厅空闲自动弹出（`?nopn1=1`） |
| 冬季换装 | `tools/apply_theme1.py` | `pn1` → `theme1` | `4b0d76eb…` | 北京时间 12/1–2/28 自动冬季动态大厅（飘雪/彩灯/积雪/冬帽徽标），战斗零开销，设置与远程可关（`?theme=off`） |
| 艺术字体系 | `tools/apply_ta1.py` | `theme1` → `ta1` | `72715a9d…` | L1–L5 字效层级 + 6.5KB `fonts/ta-num.woff2` 数值字库 + Canvas 伤害数字（`?nota1=1`） |
| 商店改版 | `tools/apply_shop2.py` | `ta1` → `v1_1` | `2548ecf0…` | 单层稀有度边框、顶挂凑齐胶囊、底齐粗描边按钮、冷暖羁绊、绿红属性着色、手机常驻三行「特工属性」与 880px 桌面宽版（`?noshop2=1`） |
| 玩法节奏 | `tools/apply_m7a_ease.py` | `v1_1` → `m7a` | `4c22caba…` | 前 6 波上手缓坡、波次时长与 W20 90 秒收束、单人 2× 加速、商店属性/DPS 浮层与购买音效（`?nom7a=1`） |
| 羁绊与道具 | `tools/apply_m7b_build.py` | `m7a` → `m7b` | `f4b8403d…` | 8 标签 6 件质变效果、商店凑齐预览、15/20/65 刷店权重、6 件重平衡 + 20 件原创机制/代价道具及手绘图标（`?nom7b=1`） |
| S3 角色与危险 | `tools/apply_m8_s3.py` | `m7b` → **`release_v2_s3`** | **`3b5fb0ef…`** | 6 基础角色规则化 + 6 名原创规则角色及解锁挑战与立绘、危险 0–5 阶梯、旧星级自动迁移（1→2/2→4/3→6）、W11–18 精英预告、50–100% 辅助滑块（禁用上榜）、S3/S2/S1 榜切换（`?nocharrule=1&nodanger=1`） |

## 2. 本机独立复测汇总（0 pageerror）

- **2,160 局 S3 平衡模拟**（`tools/m7test/balance_sim_s3.py` → `balance_sim_s3.json`）：**6/6 PASS**
  - 平均阵亡波次 `8.15`（门槛 ≥8.0）
  - 危险胜率：D0 `97.22%`、D1 `48.33%`（45–55%）、D2 `21.39%`、D3 `10.83%`（10–20%）、D4 `3.33%`、D5 `1.39%`（1–5%）
  - 15 名角色 D1 胜率区间 `37.5% – 62.5%`（全在 35–65% 内）；最大羁绊倍率 `1.27×`（≤1.5×）
- **专项与回归套件**：
  - `test_compat.py`：8/8 PASS（`compat_test.json`）
  - `test_audit.py`：9/9 PASS（`audit_test.json`）
  - `no_emoji.py`：4/4 PASS（最终 md5 全界面 DOM+Canvas 零违规 emoji，`no_emoji.json`）
  - `test_pn1.py`：10/10 PASS（`pn1_test.json`）
  - `test_theme1.py`：8/8 PASS（`theme1_test.json`）
  - `test_ta_shop2.py`：7/7 PASS（`ta_shop2_test.json`）
  - `test_m7a.py`：7/7 PASS（`m7a_test.json`）
  - `test_m7b.py`：5/5 PASS（`m7b_test.json`）
  - `test_m8_s3.py`：8/8 PASS（最终 md5 大嗓门 W15 平均 `30.74ms`，`m8_s3_test.json`）
  - `test_m6.py`：11/11 PASS（图鉴 48 件道具，`m6/`）
  - `test_perf1.py`：28/28 PASS（`m2/`）
  - `regress_m1.py`：52/52 PASS（`regress/`）
  - `coop_matrix.py`（`release_v2_s3` vs `release_hotfix1`）：20/20 PASS（`coop/`）
  - `bench_desktop.py`：12/13 数值达标（1920/1440 降耗时 56%–86%，LayoutCount 122→2；`backdrop_1920_pair.jpg` 肉眼复核背景 0 差异，0.827% 仅来自两次运行落弹壳时序差）
  - `lbsrv` 后端套件（`test_lbsrv_s2` + `test_lbsrv_daily` + `test_lbsrv_v2`）：20/20 PASS（`test_lbsrv_v2.json`）

## 3. 正式线上部署与实机冒烟

- 上线目录：`/srv/potato/releases/20261204-091615`（`previous` → `/srv/potato/releases/20261204-074727` 即 `release_hotfix1`）
- 4 点 MD5（本地 / 服务器文件 / `.md5` / 直连 HTTP / 直连 HTTPS）：全一致 `3b5fb0ef24cedd15d6485f719fb49f93`
- 线上接口：`/version.json` 返回 `ver: "2.0.0", theme: "winter"`；`/__perf` 返回 `204`；`/api/lb/health` 返回 `ok: true, season: 3`；`/fonts/ta-num.woff2` 返回 `200`；`healthz` 返回 `ok rooms=0`
- 正式域名 Playwright 冒烟（`live_smoke_v2.json` 与 `live_smoke_*.jpg`）：手机 390 与电脑 1280 全流程 0 pageerror、静态资源 0 个 4xx/5xx。
