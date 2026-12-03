# ANIMFW：角色序列帧动画框架（《土豆特工》）

产物：`release_animfw/`（单文件 index.html 加 `anim/`）。另外原样带上基线的全部资源目录（vfx_smoke/ 等）：目录对比只多了 anim/ 和 anim/placeholder/。

## 1. 构建（可重放）
```
python3 tools/apply_lbfix1.py --base release_vfx2 --out animfw_build/_tmp_lbfix1   # vfx2 59b6401c → 72e43522
python3 tools/apply_animfw.py --base animfw_build/_tmp_lbfix1 --out release_animfw
```
| 文件 | md5 |
|---|---|
| release_vfx2/index.html（基线，未改动） | 59b6401cbdb366f3ecbb401db958a301 |
| animfw_build/_tmp_lbfix1/index.html（lbfix1 后） | 72e43522a7b4d42e7d2beace093dd998 |
| **release_animfw/index.html** | **201239f5ab3758b38058e9c4ffe8b013** |
| tools/apply_animfw.py | db0655801fff83b030a8e47d142b6c5c |
| tools/animfw_src/animfw.js（模块源） | d52adf356e57458930e6b6ab42dae49f |
| tools/animfw_src/make_placeholder.py（占位图生成） | 0bac56b4099a5b1d544c3b13d6f05586 |
| tools/apply_lbfix1.py（未改动） | 0444cbdcf1e3b44c3737427264811f7a |

脚本行为（日志在 logs/apply_script_checks.txt）：
- 只接受 72e43522 这个基线。如果给的是 59b6401c，会提示先跑 lbfix1。
- 每个锚点必须恰好出现 1 次，否则报错退出。
- `--out` 已存在就拒绝；`--help` 不触发构建。
- 基线里已有 ANIMFW 或 anim/ 也拒绝。
- 重建到另一个目录，得到的 index md5 与整棵目录树和 release_animfw 完全一致。

## 2. 锚点（共 2 处，都在 index.html）
| # | 锚点文本 | 改法 | 产物行号 |
|---|---|---|---|
| A1 | `  const HERO_ANCHORS = {\n` | 在它前面插入整个 `const ANIMFW = (function(){…})()` 模块（主闭包内） | 模块 12725–13249，锚点在 13250 |
| A2 | `rigDrawHero()` 里 `st.getWeaponDef = …;` 之后、`return PotatoGameRig.draw(…)` 之前 | 插入 1 行：`if (ANIMFW.on && ANIMFW.draw(ctx, charId, x, y, st, opt)) return true;` | 13286 |

没有碰的地方：
- tutlb 的 8 个锚点、排行榜代码、快照编码/解码代码。
- 程序2 的 VFX1 / vfxsmoke / vfx2 模块：都没有改一个字节。

运行时包裹（不是文本锚点）：
- `REV.drawWorld`（revive.js 尸体）在第一次绘制时被包一层，用来认出尸体那次 rigDrawHero 调用，并改画 death 序列帧。
- 3 个 MutationObserver：`#charGrid` childList → 选角卡；`#endOverlay` class → 结算；`#titleOverlay` class → 启停小画布动画循环。
- 结算页插入 `#afEndPose`（160px）。有序列帧时，给 `#endOverlay` 加 `af-end-on` class，把 anim-upgrade 的 `#auEndPose` 藏掉，所以同一位置只换图、不多占版面。没有对应状态时保留原版 #auEndPose。

## 3. 状态与规则
- 局内：移动 → walk；站立 → stand（没给时用 walk 第 0 帧）。移动判定有 0.12 秒滞后，防止抖动。
- hit：血量下降时播一次，播完回到 walk/stand。
- death：hp≤0 或倒地标志成立时播一次，停在最后一帧。联机倒地的尸体（revive.js）也画 death。
- 选角卡：idle。结算页：胜利播 victory；**失败播 death（我自己定的，原任务只要求了胜利 victory）**。
- 冲刺残影：walk 第 0 帧，加原版染色。
- 配件：帽子 / 专属头饰 / 手持道具 / 环绕武器继续由原版骨骼叠画在序列帧上面，身体骨骼被隐藏。偏移来自 JSON 的 attach / attachFrames（见 ANIM_JSON_SPEC.md）。death 状态默认不画配件。
- 联机：**不加、不改任何快照字段**。
  - 房主读本机 game 状态。
  - 客机读 `net.remoteSnap.p` 行里已有的 x/y（移动）、hp（p[5]，下降 = hit）和 dead（p[11]）；倒地另读已有的 rv 数据（REV.S）。
  - 双方都能看到彼此的动画。
- 性能：
  - JSON 和图集在加载时就展开成 Float32Array 帧表，每帧直接 `drawImage` 切图集，绘制路径零分配。
  - 染色用一块复用的离屏画布。
  - 选角 / 结算的小画布只在帧号变化时重画，且只在标题或结算界面激活时跑 rAF。
- 画质：
  - 低档用 1x：localStorage `tudou_vfx_quality_v1 = low`，与程序2 的 VFX 模块读法一致；测试也可用 `?vfxq=low`。
  - 高档且 DPR≥1.5 用 2x。每秒最多读一次 localStorage，切档后懒加载另一档。
- 加载：页面 load 后 200ms 才拉清单，用到哪个角色才拉哪个角色的 JSON 和图集，首屏不阻塞。图集还没好时先画原版。

## 4. 开关
| URL | 效果 |
|---|---|
| （默认） | 只启用清单里不带 `placeholder:true` 的角色（真素材）。现在清单里只有占位，所以默认等于关闭（`__animfw.on=false`）。 |
| `?animfw=1` | 连占位素材一起启用（balanced、brawler） |
| `?animfw=0` | 全关 |
| `?animfwm=index_fallback_test.json` | 换一份测试清单（文件名白名单正则） |
| `?vfxq=low` / `?vfxq=high` | 测试用画质档 |
调试：`window.__animfw` 包含 on、mode、quality、wantRes、chars、trk、stats、cards、end。

## 5. Godot 素材放哪、怎么改
1. 按角色建目录 `release_animfw/anim/<角色id>/`，例如 `anim/balanced/`。放进 `balanced.png`、`balanced_2x.png`（可选）和 `balanced.json`。
2. JSON 照 **ANIM_JSON_SPEC.md** 写：
   - 最省事的是统一网格，每个状态一行。
   - 也可以直接用 TexturePacker / Aseprite 导出的 frames 哈希 + frameTags。
   - 导出时关掉“旋转帧”。
   - 锚点写脚底中心。
3. 在 `anim/index.json` 的 `chars` 里加 `"balanced": {"json": "balanced/balanced.json"}`（不写 placeholder）。只要该角色有真素材，默认就启用。
4. 占位素材 `anim/placeholder/` 可以留着，默认不会启用。也可以用 `python3 tools/animfw_src/make_placeholder.py` 重新生成。
5. 改 `tools/animfw_src/` 下的源后要重建：先删掉旧的 release_animfw，再按 §1 重跑。脚本不会覆盖已有目录。只改素材或 JSON 的话，不用重建 index.html。

占位素材：
- balanced 用网格写法，6 个状态齐全。
- brawler 用 Aseprite 哈希 + 裁边，故意缺 hit/stand。
- 帧上印着“状态名 i/n 1x|2x”，品红十字标出锚点。
- ranger、engineer 等其余角色都没有素材，用来测回退。

## 6. 自测（4257 预览 + 4258 房间中继；Chrome SwiftShader；URL 都带 ?nosplash=1）
测试期间把 `lbsrv_build/_server/site/after` 临时指向 release_animfw，另加了 `site/base → release_vfx2`。测完已恢复成 after → release_lbsrv，删掉了 base，4257 /after/ 返回 200，内容 md5 = release_lbsrv 的 a46b282b；4258 返回 200。
脚本：`animfw_build/tools/selftest.py <errors|single|fallback|coop|fps|sizes>`。结果写到 logs/selftest_*.json，截图写到 shots/。

| 组 | 结果 |
|---|---|
| errors | base 默认、animfw 默认、?animfw=1、?animfw=1&vfxq=low：pageerror 0 / console.error 0 / 404 0；animfw 默认 on=false |
| single | 2x 高档、1x 低档（URL 方式）、1x 低档（localStorage 方式）：stand / walk / hit / death 都按要求出现，res 分别是 2 / 1 / 1；hit 播完回到 stand；death 停在第 5 帧（最后一帧）；选角卡 balanced、brawler 出 canvas，ranger 没有；失败结算 death 第 5 帧；胜利结算（强制打到第 20 波）显示 victory；pageerror 0 |
| fallback | ranger 没有素材 → 走原版骨骼（游玩中 draws 不增长）；brawler 的 stand 用 walk 第 0 帧，缺 hit 时 fb=hit 回退原版；坏清单：brawler JSON 404 → failed，engineer 图集 404（2x→1x 都失败）→ failed，balanced 正常；?animfw=0 → on=false、mode=off；pageerror 0（只有预期的 3 个 404） |
| coop | 快照键 27 个、类型、rv 子键、p 行签名 `14:nsnnnnnnnnnnaa`（各 120 行样本）与基线完全一致；客机看到房主 walk / stand / hit / death（第 5 帧），房主看到自己的 death（尸体路径）；双方 pageerror 0 |
| fps（DPR2，390×844，每次 6 秒，2 轮） | base 59.8 / 60.1；animfw 默认 60.1 / 60.2；?animfw=1 60.1 / 60.1；?animfw=1 低档 60.1 / 60.1（p95 17.0–17.5ms）。全被 60Hz 垂直同步封顶，SwiftShader 下看不出差别；真机未核实 |
| sizes | 320×568、360×640、390×844、412×915、1280×720：标题布局在 base / after / after+animfw1 三者间逐项一致；结算页只多了 #afEndPose（替换 #auEndPose）；pageerror 0 |
| regress.py | 复制到 animfw_build/tools/regress_copy.py（只改了输出目录，避免覆盖 lbsrv_build 的日志），对 release_animfw 跑：**13/13 组通过**，96 项 OK，fails=0（lbdown 的 2 条 ERR_FAILED 来自排行榜断线测试，属预期）。日志：logs/regress_animfw.txt、regress/logs/regress_lbsrv.json |

## 7. 截图（shots/）
- 选角 idle：single_hi2x_title_idle.png、single_low1x_url_title_idle.png、single_low1x_ls_title_idle.png
- 局内 2x：single_hi2x_{stand,walk,hit,death}.png；低档 1x：single_low1x_url_*.png、single_low1x_ls_*.png
- 结算：single_end_victory.png、single_end_victory_pose.png、single_hi2x_end_defeat.png
- 回退：fallback_ranger_rig.png、fallback_brawler_stand_walk0.png、fallback_brawler_hit_rig.png、fallback_engineer_badimg_rig.png、fallback_badmanifest_title.png
- 联机：coop_guest_sees_host_{walk,stand,hit,death}.png、coop_host_sees_self_death.png、coop_{host,guest}_full.png
- 五尺寸：size_<m320|m360|m390|m412|d1280>_<base|after|after_animfw1>_<title|play|end>.png

## 8. 已知问题 / 限制
- 联机倒地时的“灵魂”仍由原版骨骼画（只替换了尸体）。
- 占位帧面向左时被整体镜像，所以帧上的文字是反的。真素材不受影响。
- 联机大厅的选角区没有接动画（只接了主选角卡 #charGrid）。
- 强制打到第 20 波的胜利测试里有 1 条 `400 /api/lb/run`：排行榜反作弊拒收了这局强制通关，与 animfw 无关。
- 只有原版 rig（PotatoGameRig）加载成功时才会走 rigDrawHero，animfw 才生效。
- 不支持旋转帧（rotated）。
- 标题背景里的演示角色也会走 animfw（槽位 0 的状态跟踪器会被它占用，进局后自动换成实际角色）。不影响画面。
- 帧率只在 SwiftShader 下测过，被垂直同步封顶，只能说明没有明显退化；真机帧率未核实。

animfw_build/_tmp_lbfix1/ 保留，作为可重放构建的中间基线（我自己建的，可以随时删掉后按 §1 重新生成）。
