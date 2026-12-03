# 子弹 / 弹壳 · 最终切图 MANIFEST（final）

- 日期：2026-12-03（北京时间）。**没改任何 release_* 目录和 index.html，没改游戏代码，没部署。** `_draft/`、`overview.png`、`overview_small.png`、`ingame_preview.png` 保持原样，没覆盖。
- 风格 / 画法：Krita 手绘粗描边平涂卡通，描边统一 `#120605`，平涂 + 单层阴影 + 高光 + 颗粒；全部原创、无照片、无占位图。
- 共 **25 个精灵 × @1x / @2x = 50 张 PNG**（透明底）。@2x 的画布严格 = @1x 的 2 倍。另有 `compat_oldnames/` 4 组旧名兜底副本（8 张），`sprites.json`（机读版本清单）、`overview_final.png`、`ingame_check.png`。
- 约定：**子弹朝右(+x)**；画布中心 = 精灵原点 = 子弹坐标（激光例外，见锚点）；敌人弹除狙击矛外是中心对称、不旋转；弹壳水平放。
- **显示规则（所有精灵）**：游戏里按 **@1x 画布像素 = 1 个游戏 CSS 像素** 画（`drawImage(img, −w/2, −h/2, w, h)`，w/h 取 @1x 画布宽高）；DPR≥1.5 时用 @2x 文件但仍按 @1x 的 w/h 画（即 naturalWidth/2）。不要再按 `radius×3.4` 缩放。判定半径不变。

## 1. 文件清单

锚点 = 子弹坐标点在画布里的位置。除激光外都是画布中心（归一化 0.5, 0.5）。

| 新文件名（@1x；@2x 加 `@2x`） | 名称 | 旧资源对应 | 画布 @1x / @2x | 游戏内可见尺寸（含描边） | 锚点 @1x px（归一化） | 用途 | T3 / 帧 |
|---|---|---|---|---|---|---|---|
| `bullet_smg.png` | 冲锋枪·曳光弹 | bullet_pellet（T1/T2） | 32×22 / 64×44 | 18.3×9.8 | (16, 11)（0.5, 0.5） | SMG 子弹，T1/T2 | T3 版：`bullet_smg_t3` |
| `bullet_smg_t3.png` | 冲锋枪·曳光弹 · T3 | bullet_heavy（T3） | 32×22 / 64×44 | 20.7×10.8 | (16, 11)（0.5, 0.5） | SMG 子弹，T3（tier≥3） | T3 版（tier≥3 用） |
| `bullet_pistol.png` | 左轮·穿透弹 | bullet_pellet（T1/T2） | 36×24 / 72×48 | 21.5×11.4 | (18, 12)（0.5, 0.5） | 左轮子弹（穿透1），T1/T2 | T3 版：`bullet_pistol_t3` |
| `bullet_pistol_t3.png` | 左轮·穿透弹 · T3 | bullet_heavy（T3） | 36×24 / 72×48 | 24.1×12.5 | (18, 12)（0.5, 0.5） | 左轮子弹（穿透1），T3（tier≥3） | T3 版（tier≥3 用） |
| `bullet_shotgun.png` | 霰弹·弹丸 | bullet_pellet（T1/T2） | 32×24 / 64×48 | 18.6×13.3 | (16, 12)（0.5, 0.5） | 霰弹 5 连发每发一颗，T1/T2 | T3 版：`bullet_shotgun_t3` |
| `bullet_shotgun_t3.png` | 霰弹·弹丸 · T3 | bullet_heavy（T3） | 32×24 / 64×48 | 21.6×15.3 | (16, 12)（0.5, 0.5） | 霰弹 5 连发每发一颗，T3（tier≥3） | T3 版（tier≥3 用） |
| `bullet_watch.png` | 麻醉手表·麻醉针 | bullet_pellet（T1/T2） | 40×22 / 80×44 | 27.5×11.7 | (20, 11)（0.5, 0.5） | 麻醉手表（命中减速），T1/T2 | T3 版：`bullet_watch_t3` |
| `bullet_watch_t3.png` | 麻醉手表·麻醉针 · T3 | bullet_heavy（T3） | 40×22 / 80×44 | 31.1×12.9 | (20, 11)（0.5, 0.5） | 麻醉手表（命中减速），T3（tier≥3） | T3 版（tier≥3 用） |
| `bullet_rocket_f1.png` | 火箭筒·火箭弹 · 尾焰帧1 | bullet_pellet（T1/T2） | 52×30 / 104×60 | 34.8×17.1 | (26, 15)（0.5, 0.5） | 火箭筒，T1/T2；与另一帧交替播放 | 尾焰帧 f1 |
| `bullet_rocket_f2.png` | 火箭筒·火箭弹 · 尾焰帧2 | bullet_pellet（T1/T2） | 52×30 / 104×60 | 33.7×17.1 | (26, 15)（0.5, 0.5） | 火箭筒，T1/T2；与另一帧交替播放 | 尾焰帧 f2 |
| `bullet_rocket_t3_f1.png` | 火箭筒·火箭弹 · T3 · 尾焰帧1 | bullet_heavy（T3） | 52×30 / 104×60 | 38.5×18.7 | (26, 15)（0.5, 0.5） | 火箭筒，T3；与另一帧交替播放 | T3 版（tier≥3 用）；尾焰帧 f1 |
| `bullet_rocket_t3_f2.png` | 火箭筒·火箭弹 · T3 · 尾焰帧2 | bullet_heavy（T3） | 52×30 / 104×60 | 37.3×18.7 | (26, 15)（0.5, 0.5） | 火箭筒，T3；与另一帧交替播放 | T3 版（tier≥3 用）；尾焰帧 f2 |
| `bullet_laser_t1.png` | 激光束 · 银（等级 1） | 代码画线 + bullet_energy | 48×20 / 96×40 | 38.9×12.6 | (29, 10)（0.60417, 0.5） | 激光枪；颜色=武器等级 1/2/≥3 | 颜色=等级 1/2/≥3 |
| `bullet_laser_t2.png` | 激光束 · 蓝（等级 2） | 代码画线 + bullet_energy | 48×20 / 96×40 | 38.9×12.6 | (29, 10)（0.60417, 0.5） | 激光枪；颜色=武器等级 1/2/≥3 | 颜色=等级 1/2/≥3 |
| `bullet_laser_t3.png` | 激光束 · 金（等级 3） | 代码画线 + bullet_energy | 48×20 / 96×40 | 38.9×12.6 | (29, 10)（0.60417, 0.5） | 激光枪；颜色=武器等级 1/2/≥3 | 颜色=等级 1/2/≥3 |
| `bullet_turret.png` | 炮台弹（绿） | bullet_pellet（r=5） | 28×16 / 56×32 | 20.1×11.6 | (14, 8)（0.5, 0.5） | 工程师炮台（cb1Turret，颜色 #34d399） | — |
| `bullet_turret_cyan.png` | 炮台过载弹（青） | bullet_pellet（r=5） | 28×16 / 56×32 | 20.1×11.6 | (14, 8)（0.5, 0.5） | 炮台过载齐射（cb1Turret，颜色 #22d3ee） | — |
| `ebullet_spitter.png` | 吐酸怪·酸液弹 | 红圆（代码，#f43f5e） | 28×28 / 56×56 | 19.1×17.8 | (14, 14)（0.5, 0.5） | spitter，r=6，速度 235 | — |
| `ebullet_sniper.png` | 狙击怪·狙击矛 | 红圆（代码） | 40×20 / 80×40 | 29.3×12.5 | (20, 10)（0.5, 0.5） | sniper，r=6，速度 420；需按飞行方向旋转 | 需按飞行方向旋转 |
| `ebullet_inferno.png` | 炼狱怪·火球 | 红圆（代码） | 34×34 / 68×68 | 24×22.7 | (17, 17)（0.5, 0.5） | inferno，3 连扇形，r=7.5，速度 265 | — |
| `ebullet_boss.png` | Boss·荆棘魔球（刺已收短） | 红圆（代码） | 34×34 / 68×68 | 20.2×20.2 | (17, 17)（0.5, 0.5） | boss / boss_mid 扇形弹，r=7，速度 240 | — |
| `ebullet_boss_final.png` | 终极母皇·虚空弹 | 红圆（代码） | 36×36 / 72×72 | 25×25.3 | (18, 18)（0.5, 0.5） | boss_final 12 向环形弹，r=7.5，速度 235 | — |
| `shell_smg.png` | 弹壳·冲锋枪 | VFX1 SPR.smg（代码预渲染）/ bullet_shell | 20×14 / 40×28 | 11.1×5.6 | (10, 7)（0.5, 0.5） | SMG 抛壳 | — |
| `shell_pistol.png` | 弹壳·左轮 | VFX1 SPR.pistol / bullet_shell | 20×14 / 40×28 | 12.1×7.4 | (10, 7)（0.5, 0.5） | 左轮抛壳（一次倒 6 个） | — |
| `shell_shotgun.png` | 弹壳·霰弹 | VFX1 SPR.shotgun / bullet_shell | 20×14 / 40×28 | 11.3×8.6 | (10, 7)（0.5, 0.5） | 霰弹抛壳 | — |

@2x 锚点像素 = @1x × 2（`sprites.json` 里 `anchor_px_2x`）。

### 激光的锚点

旧激光是一条线，从子弹坐标沿朝向 **−20 → +10**（长 30，中点在 −5）。新精灵画布 48×20，**子弹坐标在画布像素 (29, 10)**（归一化 0.604, 0.5），也就是整张图要往左挪 5 px 再居中：`ctx.drawImage(img, −w/2 − 5, −h/2, w, h)`。弹头（亮团）在右。

## 2. 火箭尾焰 2 帧

| 帧名 | 说明 |
|---|---|
| `bullet_rocket_f1` / `bullet_rocket_t3_f1` | 长焰（弹体 + 描边 + 颗粒与 f2 完全相同） |
| `bullet_rocket_f2` / `bullet_rocket_t3_f2` | 短而宽的焰，只改尾焰区域 |
- 四张**同画布 52×30、同锚点（中心）**；弹体区域像素逐点一致（自检：x > −8.5 的区域 f1/f2 最大差值 0），换帧时弹体不抖。
- **建议闪烁频率：12 fps（每 ~83 ms 换一帧）**，`frame = (floor(t × 12) % 2) + 1`；多发火箭可加 `+ 子弹序号` 错开相位。T3 同理用 `_t3_f1/_f2`。
- 火箭可见尺寸 f1 34.8×17.1 / f2 33.7×17.1（T3：38.5×18.7 / 37.3×18.7），画布 52×30（含外光圈余量）。

## 3. 弹壳（尺寸表、朝向、旋转）

| 文件 | 画布 | 可见（含描边） | 旧 `SHELL_DIM`（body） | **新 `SHELL_DIM`** |
|---|---|---|---|---|
| `shell_smg` | 20×14 | 11.1×5.6 | [7, 3] | **[16, 10]** |
| `shell_pistol` | 20×14 | 12.1×7.4 | [8.5, 3.4] | **[16, 10]** |
| `shell_shotgun` | 20×14 | 11.3×8.6 | [10, 4.6] | **[16, 10]** |
- 现有 `_drawShell` 是 `drawImage(spr, −dim[0]/2−2, −dim[1]/2−2, dim[0]+4, dim[1]+4)`，所以三款的 `SHELL_DIM` 都改成 **[16, 10]**（= 画布 − 4），画出来正好 20×14；也可以直接 `drawImage(img, −10, −7, 20, 14)`。
- **朝向**：弹壳水平画，**+x = 弹口，−x = 底缘（带底缘 / 黄铜底）**；旋转中心 = 画布中心（0.5, 0.5），随现有 `s.rot` 任意角度旋转，不需要翻转。
- 落地后 1.2 s 开始 0.4 s 淡出沿用现有逻辑（`globalAlpha`），图本身不含淡出。
- 三款靠颜色 + 比例区分：smg 亮黄铜、细长（长宽比 ≈1.9）；pistol 铜橙、较粗带底缘；shotgun 红壳黄铜底、粗短（≈1.3）。

## 4. 敌人 / Boss 子弹对应

| 敌人种类（`ek`） | 精灵 | 判定 r | 速度 |
|---|---|---|---|
| spitter | `ebullet_spitter` | 6 | 235 |
| sniper | `ebullet_sniper` | 6 | 420 |
| inferno | `ebullet_inferno` | 7.5 | 265 |
| boss（boss / boss_mid 的扇形弹） | `ebullet_boss` | 7 | 240 |
| boss_final（12 向环形弹） | `ebullet_boss_final` | 7.5 | 235 |
- 注意 boss_final 同时还发 boss 的扇形弹（r=7），那部分用 `ebullet_boss`。
- **本次改动**：`ebullet_boss`（荆棘魔球）刺已收短（外径 10.6 → 8.9），可见 23.4 → 20.2 px，其余造型不变；这是与「总览确认版」唯一的造型差异。

## 5. 旧资源 → 新资源 映射

| 旧资源 / 旧绘制 | 新资源 | 怎么选 |
|---|---|---|
| `bullet_pellet`（T1/T2，所有枪共用） | `bullet_smg` / `bullet_pistol` / `bullet_shotgun` / `bullet_rocket_f1·f2` / `bullet_watch` / `bullet_turret` / `bullet_turret_cyan` | 按子弹的武器 id（炮台弹按 `cb1Turret` + 颜色） |
| `bullet_heavy`（T3） | 上述各 `_t3`（火箭 `bullet_rocket_t3_f1·f2`） | `tier ≥ 3` |
| `bullet_energy` + 代码画线（激光） | `bullet_laser_t1/t2/t3` | 等级 1 / 2 / ≥3（与 `weaponVisualTier` 的银 / 蓝 / 金一致） |
| `bullet_crit`（粉，代码从未使用） | 不需要 | — |
| 敌人弹：代码画红圆（`#f43f5e`） | `ebullet_spitter / sniper / inferno / boss / boss_final` | 按敌人种类 `ek` |
| `bullet_shell`（48² webp，12 px，VFX 关闭时的兜底） | `shell_pistol`（兜底用，见下） | 按枪种可选 `shell_smg / shotgun` |
| VFX1 `SPR.smg / pistol / shotgun`（代码预渲染） | `shell_smg / shell_pistol / shell_shotgun` | 按抛壳种类 |

`compat_oldnames/`：为了「旧名也有一份」放的**兜底副本**（不是直接替换用的）：`bullet_pellet` = `bullet_smg`，`bullet_heavy` = `bullet_smg_t3`，`bullet_energy` = `bullet_laser_t2`，`bullet_shell` = `shell_pistol`。它们的画布不是旧的 64²/48² 方形，**不能**原样塞进旧的 `drawHandSprite(key, size)`（会被压扁）；真正接入请用上表的新名。

## 6. 自检结果

脚本 `_src/selfcheck.py`，结果 `_src/selfcheck.json`。
- **@2x = 2 × @1x**：25 个精灵画布宽高全部严格 2 倍；@2x 缩回 @1x 与 @1x 的平均差 0.03–0.09（/255，仅抗锯齿级别）。
- **描边 #120605**：非 T3 精灵的最外圈像素 100% 是 #120605（T3 最外圈是金色外光圈，其内侧紧贴 #120605 描边；纯 #120605 不透明像素每个精灵 92–484 个）。
- **无绿边 / 无杂边**：最外圈半透明像素中「绿色明显偏高」的比例 = 0（绿色炮台弹的边缘同样是墨色）；预乘缩放，没有抠绿幕。画布四周一圈 alpha 全为 0（含 T3 外光圈，没有被裁切；火箭画布已放大到 52×30 防止 T3 光圈被裁）。
- **与总览确认版一致性**：除下面两项外，23 个精灵与 `_draft/new/*@2x.png` **逐像素相同**；`ebullet_boss` = 按要求收短的刺；`bullet_rocket_f1` / `_t3_f1` = 同造型，但画布从 48×28 放到 52×30，颗粒图案因此换了一版（视觉相同）。
- **游戏内实际大小**：`ingame_check.png`（预览副本，新图接进副本里的绘制；线上包没改）：T1 五把枪、敌人弹、火箭 f1/f2 在 1× 与 2× 下都清晰，玩家弹与敌人弹一眼可分。

## 7. 接入需求（给程序）

接入在新目录 `release_bulletart` 做（从线上 `release_animfw4e_titlefx2` 复制），**不要改已有 release_* 目录**；部署由德邦总管做。以下行号来自 `release_animfw4e_titlefx2/index.html`，仅供定位。

1. **玩家子弹带武器 id**：`fireWeapon` 里 `game.bullets.push({...})`（约 L11309 附近）加 `wid: def.id`；工程师炮台弹（约 L4593、L11309 的 `cb1Turret` 子弹）已有 `cb1Turret: true` 和 `color`（绿 `#34d399` / 过载青 `#22d3ee`），按它们选 `bullet_turret` / `bullet_turret_cyan`。
2. **敌弹带种类**：所有 `game.enemyBullets.push({...})` 加 `ek`：`'spitter'`（L~10943，r=6，速度 235）、`'sniper'`（L~10966，r=6，速度 420）、`'inferno'`（L~11003，r=7.5）、`'boss'`（boss / boss_mid 扇形，L~11024，r=7）、`'boss_final'`（12 向环，L~11018，r=7.5）。选图：`ebullet_<ek>`。
3. **狙击矛按飞行方向旋转**：`ek==='sniper'` 时 `ctx.rotate(Math.atan2(eb.vy, eb.vx))` 再画；其它敌人弹**不旋转**（中心对称）。
4. **火箭尾焰 2 帧**：火箭（`wid==='rocket'`）交替画 `_f1/_f2`（T3 用 `_t3_f1/_f2`），12 fps，`frame = floor(t*12)%2 + 1`；四张同画布同锚点。
5. **玩家子弹绘制**：画 @1x 画布尺寸（见顶部显示规则），不要再按 `radius×3.4 / 3.8` 缩放；T2/T3 的彩色拖尾仍由代码画，保留即可（T3 拖尾是金色，与金色外光圈一致）。激光按 §1 锚点左移 5 px，不再画线 + `bullet_energy`。
6. **T3 使用规则**：`tier ≥ 3`（`weaponVisualTier===4`）用 `_t3`；T1/T2 用基础版（T2 仍靠代码拖尾区分）。火箭用 `bullet_rocket_t3_f1/f2`。激光不用 `_t3`，用 `bullet_laser_t3`（金）；等级 2 用 `bullet_laser_t2`（蓝），等级 1 用 `bullet_laser_t1`（银）。炮台弹、敌人弹没有 T3。
7. **弹壳尺寸表**：`SHELL_DIM` 三款都改成 `[16, 10]`，并把 `SPR.smg/pistol/shotgun` 换成 `shell_smg / shell_pistol / shell_shotgun`（@2x 优先）；VFX 关闭时的旧抛壳兜底（`game.shells`，`bullet_shell`）改用 `shell_pistol`（或按枪种）。朝向 / 旋转见 §3。
8. **联机客机端换新图**：客机端用的是**同一套图**，**不需要**无描边版本。现状客机端画纯色圆（约 L13553–13597，读快照 `sn.b` / `sn.eb`），需要快照里带够信息才能选图：`sn.b` 每项现为 `[x, y, color, radius, tier]`（约 L17732），在末尾加武器 id（如 `b[5]`，炮台弹可用 `'turret'`/`'turret2'`）；`sn.eb` 现为 `[x, y, radius]`（约 L17733），末尾加种类 `eb[3]`。老房主没有这些字段时回退：玩家弹用颜色 → 武器近似（`#fbbf24` smg、`#60a5fa` pistol、`#fb923c` shotgun/rocket、`#38bdf8` laser/watch），敌弹用 半径 + 速度（r≤6 且速度>300 → sniper，r≤6 → spitter，r<7.2 → boss，r=7.5 且速度>250 → inferno，否则 boss_final；预览补丁里就是这样推断的，见 `_draft/ingame_preview_patch.diff`）。
9. **旧 → 新映射**：见 §5。
10. **不动判定**：新图画面比判定大一圈（敌人弹可见 20–25 px，判定仍是 r=6–7.5），碰撞逻辑不要改。
