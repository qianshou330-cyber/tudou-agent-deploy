# release_bulletart2（T-17：慢网预加载 + 火箭双帧就绪）

基于 `release_bulletart`（index.md5 `bc31126453efc87d8ce6464d17e377c0`）的新目录，**未改任何已有 release_***（含 `release_bulletart`）。未部署。

测试时间均为 **Asia/Shanghai (UTC+8)**，2026-12-03 13:37 构建，13:52–14:17 测试。

## 构建

```bash
cd /workspace/share/uploaded_game
python3 tools/apply_bulletart2_on_bulletart.py --base release_bulletart --out release_bulletart2
```

| 文件 | md5 |
|---|---|
| `release_bulletart2/index.html` | `7e8657218d4308673f1f6a28002d55f0` |
| `tools/apply_bulletart2_on_bulletart.py` | `5a2a1a04c6b1c73e4a0b8947724e22ad` |
| `tools/bulletart2_src/bulletart.js` | `e9fa52e4b328cc5e989328b219181a76` |
| 基线 `release_bulletart/index.html`（构建后复核，未改） | `bc31126453efc87d8ce6464d17e377c0` |
| `site/after` → `release_lbsrv` | `a46b282bd57f8d2056f9d09be1644e71` |

补丁脚本约定：只认基线 `bc311264`；锚点精确匹配且仅一次；`--help` 不构建；`--out` 已存在拒绝覆盖。对 `/tmp` 重放结果为 `REPLAY_IDENTICAL`。只写目标目录的 `index.html`，`art/` 从基线拷贝不改。

预览别名：`lbsrv_build/_server/site/ba2` → `release_bulletart2`；`ba` 仍指向 `release_bulletart`；`after` 仍指向 `release_lbsrv`。4257 / 4258 两端口 `/after/` 均为 `a46b282b`，`/ba2/` 均为 `7e865721`。

## 改动说明

只替换 `BULLETART` IIFE，不改 `window.onload` 函数体（在其后 `addEventListener('load')` + `setTimeout(0)` 挂预加载）。`D` 尺寸表与基线对象字面量一致。`index.html` 体积 3834688 → 3839680（+4992 字节）。

**1. 预加载（解决慢网首次出现仍是旧画法很久）**

- 在 `window.onload` 之后、且 `titleReady()` 为真时才开始：`#startBtn` 已存在、无 `#splash`、无 `#tfxIntro`（与「可点击」同一谓词），避免抢首屏 / 片头带宽。
- `fetchPriority='low'`，并发 2；点「开始 / 联机开始」后暂停新请求（`startHeld`），直到 `state==='playing'` 再继续。进行中的游戏内加载仍用 `fetchPriority='high'`。
- 队列优先级：当前选角的开局武器（选角页 `selectedCharId` / `cb1Loadout` / `game.weapons`）→ 其余玩家弹 → 敌弹 → 弹壳。
- 按 `devicePixelRatio` 只取需要的 `@1x` 或 `@2x`（`%402x`）一档。

**2. 火箭双帧就绪（解决两帧先后到达来回闪）**

- `_f1/_f2`（T3 为 `t3_f1/t3_f2`）成对：`img()` / `draw()` / `ready()` 在两帧都 `ok` 之前返回 false，一直走旧画法。
- `ensure()` 会同时拉起配对的另一帧。就绪后只发生一次「旧 → 新」切换。

Diff：`bulletart2_build/logs/index.diff`（155 行，+102 / −12，三处 hunk 均在 BULLETART 模块内，约 L7525–7638）。

## 测法

与程序2 `gaps/bulletart_retest` 对齐：

- 首次出现：`ba2_visual.py`（nosplash，engineer，开局约 800ms 开火，`--enemy-ms 16000`），CDP 限速 slow15 = 150ms / 187500 B/s / 93750；mid12 = 60ms / 1500000 / 375000。
- 可点击 / 黑屏：`rt4t_ba2.py --splash --real-user`，ranger、无帽子。`clickable` = splash 消失且无 `#tfxIntro`；`black_ms` = `first_world_draw_ms + play_t0_ms - tStart_ms`。slow15 使用 `--play-ms 70000`（20s 窗口会在世界绘制前结束，`black_ms` 为 null，已弃用）。
- 火箭序列：`rocket_flicker.py` 逐帧记录绘制来源。
- 端口 4257，`/tmp/potato_browser.lock` 串行，Chrome `--no-sandbox --disable-dev-shm-usage --use-gl=swiftshader`。

## 1) 首次出现（nosplash，相对 t_play 的毫秒）

### slow15 修前（`/ba` = release_bulletart）

`logs/vis/V_ba_d2_slow15/`，2026-12-03 13:52:43。`req_before_start=0`，`oldFrames=1167/4407`，JS 错误 0，404 0。

| 资源 | old_first | old_last | new_first | old 帧数 |
|---|---:|---:|---:|---:|
| bullet_pistol | 972 | 4670 | — | 155 |
| bullet_pistol_t3 | 4704 | 8452 | — | 231 |
| bullet_smg | 8497 | 11986 | 12124 | 123 |
| bullet_shotgun | 16323 | 16554 | 16557 | 63 |
| rocket_f1 | 25254 | 25268 | — | 2 |
| rocket_t3_f1 | 27669 | 28056 | 28057 | 23 |
| rocket_t3_f2 | — | — | 27991 | 0 |
| ebullet_spitter | 59514 | 67480 | 68447 | 251 |
| ebullet_sniper | 59297 | 65580 | 67539 | 119 |
| ebullet_inferno | 59534 | 67747 | 67756 | 1197 |
| ebullet_boss | 58898 | 66963 | 66972 | 5300 |
| ebullet_boss_final | 59247 | 67248 | 67255 | 6344 |

与程序2 报告一致的现象：左轮窗口内一直旧画法（本机 old_last 4.67s；程序2 记 11.8s，窗口/开火时机不同）；敌弹旧画法持续约 8–9s（spitter 9.0s，sniper 8.3s）；火箭 T3 出现 f2 先到（27991 已新）而 f1 仍旧到 28056 的错帧闪。

### slow15 修后（`/ba2`）

`logs/vis/V_ba2_d2_slow15/`，13:54:56。`req_before_start=14`，`req_at_play=18`，`oldFrames=0/4398`，`miss=0`，`pre=23`，`holdN=1`，结束时 25 key 全 ready。JS 0，404 0。

所有列出的玩家弹 / 敌弹 / 弹壳：`old_frames=0`，第一次出现即为新图（pistol `new_first=1028`；敌弹约 59s 随自然出怪出现，已经是新图）。火箭序列只有 `new:f1` → `new:t3_f1`（切武器，不是闪）。

### mid12 / local 修后

| 条件 | req_before / at_play | oldFrames | pistol new_first | 错误 / 404 |
|---|---|---|---:|---|
| mid12 `V_ba2_d2_mid12` | 25 / 25 | 0 / 3929 | 1024 | 0 / 0 |
| local `V_ba2_d2_local` | 25 / 25 | 0 / 1789 | 1020 | 0 / 0 |

火箭序列均为 `new:f1` → `new:t3_f1`，无旧帧。

## 2) 火箭慢网是否来回闪

`rocket_flicker.py`，flicker 判定为出现「新 → 旧」回退则为真。

| 目录 / 条件 | 序列摘要 | flicker |
|---|---|---|
| ba / slow15 | 全程 `old`（213 帧，图一直没到） | False（未切到新，故无「来回」，但是旧问题） |
| ba2 / slow15 | 21 帧 T1 `old`（55.308s 起）→ 此后只在 `new:t3_f1` / `new:t3_f2` 间交替，不再回到 old | False |
| ba2 / mid12 | 全程新图：`f1/f2` 再切到 `t3_f1/f2` | False |

ba2 slow15 符合「旧…旧 → 新…新」只切换一次。T1 前 21 帧仍是旧画法，是因为该用例 `preStart=54013`、开打前只完成 2/4 请求，T1 配对尚未齐；配对逻辑正确地继续画旧，直到 T3 两帧都齐才切新。视觉用例（开打前已预载 14–18 张）里 T1 火箭第一次出现就是新图、0 旧帧。

## 3) 可点击时间与黑屏时长

程序2 对 BA 的基线（其环境端口 4261，片头有播）：local 可点击 6.49 / 6.52 / 6.46 s，黑屏 61 / 114 / 69 ms；slow15 可点击 25.88 / 25.86 / 25.87 s，黑屏 30517 / 35892（离群）/ 30599 ms。

本机（4257）同样脚本 `--splash --real-user`、ranger、无帽子：

### local（可与程序2 直接比）

| 构建 | 可点击 s | black_ms | pageerror | 子弹请求 |
|---|---:|---:|---:|---:|
| ba | 6.48 | 61 | 0 | 2 |
| ba2 | 6.53 | 62 | 0 | 25 |
| ba2 r2 | 6.44 | 70 | 0 | 25 |

未变差（与程序2 ~6.5s / ~60ms 同量级）。ba2 的 25 次子弹请求发生在可点击之后。

### slow15（`--play-ms 70000`）

**片头在 ba 与 ba2 上均为 `tfx.intro.state=skip, reason=notready`**（`splashOut` ≈ 10723–10798 ms）。因此本机可点击约 17.5s（splash 消失即算可点），**不能与程序2 的 25.9s（片头有播）直接对比**。ba 与 ba2 都跳过，不是本补丁引入。

| 构建 | 可点击 s | black_ms | load_event_s | clicked_before_load | pageerror |
|---|---:|---:|---:|---|---:|
| ba | 17.47 | 32701 | 50.43 | True | 0 |
| ba2 r1 | 17.45 | 28844 | 46.61 | True | 0 |
| ba2 r2 | 17.52 | 38277 | 56.13 | True | 0 |

- 可点击：ba2 与同机 ba 持平（差 < 0.1s），未变差。
- 黑屏：`black_ms` 基本等于 `load_event` 到点击的间隔（三点都是 `clicked_before_load=True`，世界首绘紧挨着 `load`）。预加载挂在 `load` **之后**，不会推迟可点击，也不会推迟 `load` / 黑屏。r1 比 ba 短；r2 的 38.3s 是 `load_event` 抖动（程序2 同样有 35.9s 离群）。不能把 r2 解释成本补丁拖慢黑屏。
- 同条件 25.9s / 30.6s 对照：**未核实**（本机 4257 片头 notready；未改测法去强行播放片头）。

20s 窗口的 slow15 跑次（ba 17.49、ba2 17.56 / 17.48）可点击同样约 17.5s，但 `black_ms=null`（play 窗口短于世界首绘），不参与黑屏比较。

### mid12（仅 ba2）

| 跑次 | 可点击 s | black_ms | 子弹请求 | pageerror |
|---|---:|---:|---:|---:|
| ba2（短窗） | 8.42 | 37 | 25 | 0 |
| ba2 `--play-ms 25000` | 8.47 | 28 | 25 | 0 |

本机未跑 ba / mid12 对照；黑屏远小于 30s 量级。

原始 JSON：`bulletart2_build/logs/m/BA*_70s*.json`、`BA2_B_local_*.json`、`BA2_B_mid12_*25s.json`。

## 4) 其他测试

- **regress** `regress_ba2.py`（`/ba2`）：`n_fail=0`，`fail=[]`。联机房主/客机、教程、商店、帽子、任务、榜单等检查均过。`logs/regress/logs/regress_lbsrv.json`，时间 14:14:01。`errors.lbdown` 有两条 `console.error: Failed to load resource: net::ERR_FAILED`（未计入 fail）；是否基线也有 **未核实**（未用 ba 复跑整份 regress）。
- **联机快回** `coop_ba2.py`：`n_fail=0`，房主/客机 JS 错误空，开打后 `req=25 ok=25 miss=0 pre=25 readyPistol=true`，绘制 `bullet_smg` / `bullet_pistol`。`logs/coop_ba2.json`，截图 `shots/coop_ba2_guest.png`。
- 上述 visual / rt4t / rocket / coop：**JS pageerror = 0，404 = 0**。
- 未跑 40 局平衡（按要求）。

## 未核实项

- 真机、微信内置浏览器、抖音内置浏览器：未测。
- 本机 4257 上 slow15 片头 `notready` 跳过，无法按程序2 的 25.9s / 30.6s 同条件对比可点击与黑屏；同机 ba 对照显示未变差，但与程序2 数字本身不可直接比。
- regress 的 `lbdown` 两条 `ERR_FAILED` 是否基线也有：未用 ba 对照。
- 旧房主 + 新客机的归类猜测、快照朝向字段：按德邦要求不改。
- 未部署。

## 路径

- 构建产物：`/workspace/share/uploaded_game/release_bulletart2/`
- 补丁：`tools/apply_bulletart2_on_bulletart.py`，源模块 `tools/bulletart2_src/bulletart.js`
- 文档与日志：`bulletart2_build/`（本 README、`logs/index.diff`、`logs/vis/`、`logs/m/`、`logs/rocket_*.json`、`logs/coop_ba2.json`、`regress/`、`shots/`）
