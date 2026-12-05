# `release_v210`（v2.1.0 候选：RIG2 全体特工焕新 + 2027 丁未羊年新春主题 & 新春商店 + `[TELFIX]` 蓄力预警修复）构建与独立复测记录

- **产出时间**：2026-12-05 12:48 北京时间（基于 `release_cny1` 增量合入 `[TELFIX]`）
- **部署状态**：**仅本机出品与全量复测，严守 D29 未上线、未改动生产服务器与线上 `lbsrv`**（待牵手查看实机截图并亲口批准后再择机发布）。
- **可复现补丁链**：
  - `release_v2_s3`（`3b5fb0ef24cedd15d6485f719fb49f93`，线上回滚点）
  - → `release_perf3`（`860e04feb05658082c0306a3d96c2ac5`）
  - → `release_v201`（`e7ad7050f1f057a65b4f0cf21e95d698`，**线上运行中 v2.0.1**）
  - → `release_rig2`（`593d1f8f632a550008a34a0df445a981`，中间产物，`.gitignore` 忽略）
  - → `release_cny1`（`fba147de4e681e4398bcf9862783d8b6`，v2.1.0 前置基线，已冻结）
  - → **`release_v210`**（**`854af5111e66b64fd448b39d6af0fb54`**，v2.1.0 最新候选；`index.html` gzip **554.8 KB** ≤ 600 KB 红线）
- **复现命令**：
  1. `python3 tools/apply_rig2.py --src release_v201 --out release_rig2`
  2. `python3 tools/apply_cny1.py --src release_rig2 --out release_cny1`
  3. `python3 tools/apply_telfix.py --src release_cny1 --out release_v210`
- **URL 回退开关**：
  - `?telfix=0`：一键回退蓄力预警修复（用于修前/修后对照）；
  - `?cny1=0`：一键彻底关闭新春主题、新春商店与武器外观（0 DOM 注入）；
  - `?rig2=0`：一键回退旧序列帧角色系统；
  - `?cny_phase=warm|red|fireworks|ext|off`：预览任意新春阶段；
  - `version.json` `theme: "off"` / `glRollout: 0`：支持远程热关节日装扮与硬件加速熔断。

## 核心交付内容（严格按 D25–D42、Option B 服装贴合方案与 `[TELFIX]` 落地）

1. **RIG2 9 层部件化角色系统（`rig2/potato-rig2.js` + `rig2/rig2-bridge.js` + 21 组贴身部件资产）**：
   - 全部 15 名特工（10 街头校园 + 5 冰蓝机宠）+ 波间商人共用统一光头土豆基准与模板贴身服装（10% 露小肚皮），`check_parts.py` **21 / 21 ALL PASS（0 errors）**；
   - 运行时阻止旧 `ANIMFW` 下载 81 MB PNG 序列帧，单角色图集仅 ~30–48 KB；
   - **D33 浮动小手球**：每把武器配 1 只独立浮动手球 360° 瞄准，独臂土豆严格 1 手，空手角色 2 手；
   - **D34 局内装备穿戴可视化**：16 件局内道具自动挂载 9 层部位（同部位高品阶优先、同品阶后捡优先），暂停菜单与设置提供「外观显示：优先道具 / 优先皮肤」双开关；
   - **技术评审 P1-①/②/③**：脚底原点（`FOOT_PIVOT_Y=98`）+ 面积守恒呼吸 + 0.12s 待机↔走路平滑过渡；2D & WebGL 敌人零分配 y 坐标插入排序 + 脚底影子统一垫底；暴击飘字前 80ms `1.5× → 1.0×` 弹性缩放；
   - 联机快照可选字段 `ap` / `eq` 同步外观与道具顺序，与线上 v2.0.1 双向互通。
2. **CNY1 2027 丁未羊年新春主题与纯免费新春商店（`cny/cny1-core.js` + `cny/cny1-audio.js`）**：
   - **D35 两段式日历（北京时间）**：上线–1/14「瑞雪迎春」（除夕倒计时、红灯笼、春联、窗花羊、羊角帽徽标、保留飘雪）→ 1/15 腊八–2/20 元宵「红火新春」（红漆金边、`2027 丁未羊年大吉`、金币/红纸/梅花飘落）→ 2/5 除夕 20:00–24:00 烟花夜 + 2/5–2/12 铜钱 ×2 → 2/21–2/27 兑换延展（主题退场仍可兑换，已购皮肤永久保留）；
   - **D36/D37 福气铜钱 & 新春商店**：纯免费、不接真钱、只存本机 `tudou_cny_v1`、老玩家成就一次性补发、战中零写盘；左侧 `PotatoRig2` 实时试穿预览 + 右侧 8 分页货架 + 兑换烟花与红「福」印章；含吉羊如意/醒狮闹春套装（集齐吉羊 4 件自动赠金色烟花拖尾）、限定「金羊」肤色、3 头像框、3 称号与纯视觉红包/爆竹武器外观（2D 与 WebGL 双模生效，零数值改动）；
   - **D38 联机房 & 排行榜装饰**：本地 `lbsrv_build/server/lb_server.py` 升级可选白名单 `frame`/`title` 字段（未部署线上）；联机房间槽位、本城贡献榜与每日榜均渲染头像框与称号胶囊；
   - **D41 原创程序化音频**：`cny/cny1-audio.js` 以 WebAudio 实时合成 D 调中国五声音阶大厅旋律与兑换礼花/铜钱音效（CC0/项目原创，见 `docs/cny1_audio_licenses.md`），进入战斗自动停播；
   - **P1-④ 战场功能色保护**：战斗地表仅离线烘焙极低对比暖褐「福」暗纹，绝不使用大面积亮红/亮金。
3. **`[TELFIX]` 远程怪蓄力预警异常膨胀根因修复（标本兼治）**：
   - 全部 9 处 `en.aiTimer` 递减钳制下限 `>= 0`（杜绝射程外久留跌成巨额负数，0 数值变化）；
   - `anim-upgrade.js` `telegraphWindow` 增加死亡/冰冻早退 + 兼容联机的最近存活目标射程过滤 + 双重 `clamp(w, 0, 1)`，彻底根除巨型粉色/紫色/蓝色圆盘与全屏橙三角隐患，并将蓄力点美化为 `4.5–7.3px` 柔和发光蓄力珠。

## 独立全量复测结果（本轮 `release_v210` 新鲜实测 178 / 178 + 累计 254 / 254 + 21 / 21 质检 + 2,160 局平衡模拟全绿）

| 套件 | 通过 / 总数 | 关键指标 |
|---|---:|---|
| `tools/perf3test/test_telfix.py` | **6 / 6** | `?telfix=0` 复现巨型粉盘（54,562 近粉像素）；默认开启后射程外 `aiTimer` 稳停 `0`、粉盘降为 **0 px**、射程内柔和 `5~8px` 蓄力珠、极值 `-999 / 75.3` 强钳不炸屏、四类怪/冰冻/联机全通、v2.1.0 + 往期 v2.0.2 公告与 0 报错 |
| `tools/rig2test/check_parts.py` | **21 / 21** | 21 组资产贴合度/白边/尺寸全绿（0 errors） |
| `tools/rig2test/test_rig2.py` | **14 / 14** | 15 特工全渲染、0 旧 81MB `anim/` 请求、6 手/独臂 1 手、16 道具与 D34 切换、P1-①/②/③、商人、结算姿势、`?rig2=0` |
| `tools/cny1test/test_cny1.py` | **16 / 16** | 瑞雪迎春/红火新春/除夕烟花/延展全周期、老玩家成就补发不重复、8 分页商店购买与赠拖尾、红包外观零数值差、新春商人、D38 联机/榜单 DOM、战中零写盘、`?cny1=0` |
| `tools/cny1test/color_guard.py` | **8 / 8** | 4 场景 × 2 新春主题：敌弹 ΔE **73.1–86.6**、材料 ΔE **109.0–125.3**、宝箱 ΔE **95.0–109.2**、大红亮金占比 **0.00%–0.02%** |
| `tools/perf3test/test_ebtop.py` | **7 / 7** | WebGL 敌弹置顶、24 颗封顶与玩家优先、`?ebtop=0` |
| `tools/perf3test/test_perf3.py` | **16 / 16** | 自动 GL 10% 灰度、远程熔断、预解码、对象池、战中零写盘、遥测与 D27 报告 |
| `tools/icon1test/no_emoji.py` | **4 / 4** | 手机 390 + 电脑 1280 全界面零违规 emoji |
| `tools/m7test/test_compat.py` | **8 / 8** | 老内核无 `roundRect` 兼容（前置基线） |
| `tools/m7test/test_audit.py` | **9 / 9** | gzip **554 KB ≤ 600 KB**、50 局双 RNG 确定性、模拟 4G 首屏 **3.57s ≤ 4.0s**、每日计分对齐 |
| `tools/m7test/test_pn1.py` | **10 / 10** | v2.1.0 弹窗自动弹出、往期切换展示 v2.0.2、minVer 强更、战斗中零打扰 |
| `tools/m7test/test_theme1.py` | **8 / 8** | 冬季日期窗口、彩灯不压最高纪录、进入战斗零开销、远程开关兼容 |
| `tools/m7test/test_ta_shop2.py` | **7 / 7** | 艺术字 L1–L5 与商店改版（前置基线） |
| `tools/m7test/test_m7a.py` | **7 / 7** | 前 6 波缓坡 + 单人 2× 加速（前置基线） |
| `tools/m7test/test_m7b.py` | **5 / 5** | 8 标签 6 件质变 + 20 原创道具图标（前置基线） |
| `tools/m7test/test_m8_s3.py` | **8 / 8** | 15 特工规则 + 危险 0–5 + 大嗓门 W15 37.03ms 稳定 |
| `tools/m2test/test_perf1.py` | **28 / 28** | 动态 DPR 升降档、静态贴花缓存、视口裁剪、18 白名单遥测字段（前置基线） |
| `tools/m6test/test_m6.py` | **11 / 11** | 每日挑战/图鉴/30 成就/联机战术标记（前置基线） |
| `tools/m1test/regress_m1.py` | **52 / 52** | 核心战斗与功能回归全绿 |
| `tools/m1test/coop_matrix.py` | **20 / 20** | **新 `release_v210` vs 线上老 `release_v201`** 新/新、新/老、老/新双向无缝互通、0 pageerror |
| `tools/m7test/test_lbsrv_v2.py` | **10 / 10** | 本地 `lbsrv` S3 + D38 头像框/称号白名单落库与 XSS 过滤（仅本机测试，未部署线上） |
| `tools/m7test/balance_sim_s3.py` | **2,160 局 PASS** | 15 特工 D1 胜率 37.5%–62.5%、平均阵亡波次 8.15（外观/新春/蓄力修复对数值零影响） |
| `tools/m2test/bench_desktop.py` | 基准对照 | 对比 `release_bugfix1`：1080p/1440p W1 帧耗时降 **54.1%–87.2%**、W15 降 **70.6%**，全程 0 pageerror |

## 实机验收截图（均已人工肉眼复核无遮挡/错位）
- `[TELFIX]` 巨型粉盘修前 vs 修后并排对照图（手机 390 + 电脑 1280）：`shots/telfix_before_after_m390.jpg`、`shots/telfix_after_d1280.jpg`
- 大厅瑞雪迎春：`shots/cny1_warm_m390.jpg`、`shots/cny1_warm_d1280.jpg`
- 大厅红火新春：`shots/cny1_red_m390.jpg`、`shots/cny1_red_d1280.jpg`
- 新春商店实时试穿与红「福」盖章：`shots/cny1_shop_m390.jpg`、`shots/cny1_shop_d1280.jpg`
- 战斗内金羊吉羊皮肤 + 红包飞弹 + 新春薯老爹商人：`shots/cny1_battle_redpack_m390.jpg`、`shots/cny1_merchant_festive_m390.jpg`
- 联机房 RIG2 头像条 + D38 头像框/称号：`shots/cny1_coop_decor_m390.jpg`
- 15 特工选角页 + 6 手瞄准 + 16 道具穿戴 + 独臂 1 手：`shots/rig2_select_d1280.jpg`、`shots/rig2_battle_6wpn_items_m390.jpg`、`shots/rig2_battle_onearm_m390.jpg`
