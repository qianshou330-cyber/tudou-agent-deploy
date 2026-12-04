# release_gfx2 出品记录（M4 · 自动画质档位 + 11 种怪物序列帧 + 4 场景地表与光照 + 打击感二期 + 屏外指示）

> 状态：**候选，仅本机完成，未上线、未触碰服务器**。
> 出品时间：北京时间 2026-12-04 13:42。

## 1. 产物与 md5 链

| 步骤 | 命令 | 产物 index.html md5 |
|---|---|---|
| M3 引擎底座 | `release_pixi1` | `4c5eb69a44a9d4e8a98c195e4b5d72c4` |
| **M4 画质与动画** | `python3 tools/apply_gfx2.py --base release_pixi1 --out release_gfx2` | **`fa34f2e65d2c134cc0141b49663c71ec`** |

- 核心源文件：`tools/gfx2_src/gfx2_core.js`（md5 `9c29021842024e322230d49ccfd4e315`，命名 `GFXM4` 避开已有 `[GODOTFX2]` 的 `GFX2`）。
- 怪物序列帧：`tools/monster_anim/build_monster_sheets.py` 离线生成 11 种非 BOSSANIM 怪物（`chaser / charger / spitter / bomber / splitter / swarmer / sniper / healer / shielder / ghost / bruiser`）× 3 动作（`walk` 6 帧、`attack` 4 帧、`death` 6 帧）× `@1x/@2x` WebP + PNG 兜底 + `art/monsters/manifest.json`（总 WebP 2.0MB，约定格式可直接被美术精修稿原位替换）。
- 语法检查：`node tools/syntax_check.mjs release_gfx2/index.html` → 7 段内联脚本，0 错误。
- 联机版本戳：`BV = 'gx2-20261204'`，`PERF1.VER = 'gx2-20261204'`。

## 2. 核心改动（19 处锚点，23 处 `[GFXM4]` 标记）

| 模块 | 内容 | 开关 |
|---|---|---|
| **自动画质三档 Q2（D17）** | 支持 `auto / high / med / low`，按帧耗时自动降档（>22ms×3s 降中、>30ms×3s 降低，减少动态默认低档），暂停弹窗新增 `#pauseQualBtn` 手动锁定并持久化 `tudou_gfxm4_qmode_v1` | `?q=auto\|high\|med\|low`、`?gfxm4=0` |
| **11 种怪物序列帧 ENEMYANIM（D16）** | 2D 与 PixiJS WebGL 共享清单与序列帧（接入 `PIXI1.ext.enemyTex`，按当前波次 `WAVE_ROSTERS` 预载），未加载完成无缝回退静态手绘精灵，死亡时播放 6 帧碎裂动画 | `?eanim=0`、`?gfxm4=0` |
| **4 场景地表烘焙 + 光照 + GL 发光（A3）** | 荒漠沙纹、丛林苔藓孢子、冰原裂纹、熔岩火缝直接烘焙进 `HITFX.gradeTex`（2D/GL 零运行时开销）；2D 模式采用轻量 `source-over` 氛围层 + 局部 `lighter` 光源（避开全屏 `multiply` 软渲染瓶颈）；GL 模式通过 `PIXI1.ext.postSync` 叠加 ADD 发光拖尾、精英光环与高档爆炸 Bloom | `?light2=0`、`?gfxm4=0` |
| **打击感二期 FEEL2（A4）** | 方向性受击位移（4.5px 回弹）、击杀碎裂色块、单人精英/Boss 击杀 0.12s 慢动作、低血脉动尊重 `reduce-motion`、安卓震动反馈与暂停菜单 `#pauseVibBtn`（持久化 `tudou_vib_v1`） | `?feel2=0`、`?gfxm4=0` |
| **屏外指示与 Boss 刻度 HUD2（A5）** | 屏外边缘箭头指示 Boss / 精英 / 宝箱 / 能量石 / 联机倒地队友与步数（主/客双端支持）；Boss 血条新增 66% / 33% 阶段刻度；倒计时最后 5 秒缩放脉冲 | `?hud2=0`、`?gfxm4=0` |

## 3. 全量复测结果（本机，2026-12-04 13:33–13:42 北京时间，共 115 项，0 失败）

| 套件 | 脚本 | 结果 | 要点 |
|---|---|---|---|
| M4 专项 | `tools/m4test/test_gfx2.py` | **15/15** | Q2 自动降档与 `#pauseQualBtn` 持久化；ENEMYANIM 2D 2,182 帧绘制 + 死亡序列帧；4 场景地表全部烘焙 + 2D 局部光源 369 帧；FEEL2 方向受击/碎裂/慢动作/`#pauseVibBtn` 生效；HUD2 屏外箭头(7 个含宝箱/能量石/倒地队友)、Boss 刻度、最后 5s 脉冲生效；WebGL `?gl=1&q=high` 怪物序列帧 1,025 帧 + ADD 发光/Bloom 仅 **2 Draw Calls**；`?gfxm4=0` 与低档全跳过；0 pageerror |
| M2 专项 | `tools/m2test/test_perf1.py` | **28/28** | perfhud、动态 DPR、贴花烘焙差异 0.229%、视口裁剪、匿名 `/__perf` 上报、`?perf1=0` 零回退 |
| 全量回归 | `tools/m1test/regress_m1.py --site new` | **52/52** | m390 + d1280 **0 pageerror、0 console.error** |
| 联机混版矩阵 | `tools/m1test/coop_matrix.py` | **20/20** | 新/新、新房主/老客机（线上）、老房主/新客机，两端 0 pageerror |

原始数据：`docs/gfx2_build/{m4,m2,regress,coop}/*.json`，截图均已转 JPG 存在各自 `shots/`。
