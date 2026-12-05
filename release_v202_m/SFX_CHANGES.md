# SFX 第二版 (sfx2)：冲锋枪 / 炮台 / 远近距离 / 火箭筒 / 左轮收尾

- 基础版本：`release_sfx1` / `site-deploy-sfx1`（线上 index.html md5 `b58b5e2394224ddd6e0fc089e0337770`）
- 新版本：`release_sfx2/` 和 `site-deploy-sfx2/`，index.html md5 `8c852f157f9717388a1283c0ff1baf1c`（两边一致）
- **没有部署到任何地方**（没用 wrangler，也没传服务器）。要上线，需要你先确认，并且只更新自己的服务器。
- 跟 sfx1 的差别：音效图集 `sfx_sprite.ogg/.mp3` 在原 50.42 s 后面追加了新片段（旧事件偏移不变），`audio/sfx/ogg|mp3/` 里新增或覆盖了相关 `*_nK` 文件，以及 `index.html` 里 manifest 和下面列出的最小代码改动。命中、金币、升级等未改事件完全没动。
- 本说明放在 `sfx2_build/SFX_CHANGES.md`，并复制到 `release_sfx2/`；**不进入** `site-deploy-sfx2/`。

## 五项改动（牵手已批准「全做」）

### 1. 冲锋枪 `shot_smg`：AK-47 → 波波沙（PPSh）
比较了 Carl Gustav M45（G_31P）和 PPSh（P_30P）。PPSh 频谱重心约 3700 Hz（M45 约 3500，旧 AK 约 2770），更短更脆，更像冲锋枪。为避免 10 发/秒刺耳，做了 90 Hz 高通和 6 kHz 以上 −5 dB。截了 3 个近距离单发变体。
- 近：`PPSh/P_30P.wav` 于 0.964 / 4.382 / 8.238 s
- 远：`PPSh/P_16P.wav`（mid distance）于 0.287 / 5.246 / 9.042 s → `shot_smg_far`
- 短时响度约 −17.1 LUFS（峰值顶到 −1.5 dBFS，所以比目标略低；比旧 AK 的 −16.1 稍轻，连发更不累耳）

### 2. 炮台独立事件 `shot_turret`
扳手召唤的炮台不再共用 `shot_smg`。用 Ruger Mark III .22（比冲锋枪更轻、更细），和玩家的 PPSh 能分开。
- 近：`Ruger Mark III/R_35P.wav` 于 0.476 / 4.477 s，第 3 变体把第一发音高 ×1.04（包里只有 2 发近距离录音）
- 远：`Ruger Mark III/R_30P.wav`（mid）于 0.452 / 3.871 s，同样第 3 变体升调 → `shot_turret_far`
- 工程师冲刺「炮台过载齐射」也改为播 `shot_turret`（每座炮台一声，不是每颗子弹一声）

### 3. 联机远近距离
用户包里每把已用枪都做了 mid-distance 的 `*_far` 变体。激光、火箭、麻醉针、近战没有 mid 录音，用近声低通（约 2.2–2.5 kHz）再对齐到近声响度 −6 dB 来模拟。
- `shot_pistol_far`：`Smith & Wesson 642/V_22P.wav` mid，0.668 / 5.501 s（第 3 变体 ×1.03）
- `shot_shotgun_far`：`Nova/O_17P.wav` mid，0.689 / 3.703 s，录音里自带上膛，不再另接 Rack
- `shot_laser_far` / `shot_dart_far` / `shot_rocket_far` / `swing_*_far`：由对应近声低通模拟

**代码：**
- `SFX.shoot(kind, weaponId, { far, last })`：本地播近事件，`far: true` 播 `*_far`
- `SFX.playNet(slot, kind, last)`：客机用。`slot !== net.mySlot` 则走远距离
- 房主在 `fireWeapon` / 炮台开火时，按开枪者（`CB1_ATK` 或炮台 `own`）是否为本地玩家选择近/远，并把事件写入快照新字段 `sh`
- `sh` 是可选字段，格式 `[[slot, kind], ...]` 或 `[[slot, kind, 1], ...]`（最后一位表示左轮收尾）。每包最多 16 条。旧客机忽略未知字段，不改原有协议字段

### 4. 火箭筒 `shot_rocket`：叠低频冲击
在 sfx1 的 `shot_rocket_n1`（rubberduck `rocket_01`）底下叠 `1917/B_24P.wav` 于 1.304 s 的枪声，550 Hz 低通。选 1917 而不是 Mosin，是因为它本身低频更多、更有分量。响度仍对齐旧火箭 −15.9 LUFS。远距离为该新声的低通 −6 dB 版。

### 5. 左轮第 6 发 `shot_pistol_last`
游戏里左轮没有弹匣概念，所以按每 6 发触发一次。
- 近：sfx1 的 S&W 642 左轮近声 + `AK-47/C_31P.wav`（标注 last round）枪声后 0.08 s 起的机括/锁膛段，叠在 +0.11 s。不用整段 AK 枪声，避免左轮突然变成 AK 音色
- 远：S&W mid + 同一段 C_31P 机括 → `shot_pistol_last_far`

**与程序2（gaps/vfx1，打完 6 发一次倒出 6 颗壳）的合并接口：**
- 每把左轮实例用 `wInst.cyl` 计数。每次开火：`wInst.cyl = ((wInst.cyl || 0) % 6) + 1`，得到 1…6
- 当 `wInst.cyl === 6` 时播放 `shot_pistol_last`（远端则 `shot_pistol_last_far`）
- 特效请读同一个 `wInst.cyl`，在第 6 发后触发一次倒出 6 颗壳，不要另建一套计数，以免两套不同步
- 字段加在开火当时，不改存档格式；新建的武器没有 `cyl` 时按 0 开始

## 响度和编码
- 规格沿用 sfx1：32 kHz 单声道，Vorbis q1 / mp3 48k，峰值限幅 −1.5 dBFS
- 远距离事件比对应近声低约 6 dB
- 图集 ogg 299 KB → 398 KB，mp3 303 KB → 409 KB，时长 50.42 s → 69.71 s

## 代码改动（index.html，最小）
- `SFX`：增加 `GUNS.turret`、`GUNS_FAR`、`MELEE_FAR`；`shoot` 支持 `{far, last}`；新增 `playNet`
- 新增 `sfxOwnerInfo` / `sfxQueue`；`fireWeapon` 按开枪者选近/远，左轮维护 `wInst.cyl`
- 炮台自动开火和工程师齐射改为 `shot_turret`
- `net.pendingShots`；快照增加可选字段 `sh`；`handleClientSnapshot` 用 `SFX.playNet` 补播
- `__dbg` 暴露 `handleClientSnapshot`（测试用）

## 测试（无头 Chrome，`sfx2_build/test_result.json`：PASS）
- 页面加载 0 个报错。`/region` 404 与线上版在本地跑一样，已忽略
- 26 个事件（含全部 `*_far`、`shot_turret`、`shot_pistol_last`）每个变体都能播放，都在图集范围内；对应 ogg/mp3 全部 200 且能解码
- 实机：每把武器只触发自己的事件；炮台 → `shot_turret`（不再是 `shot_smg`）
- 左轮连续开火：第 6、12 发是 `shot_pistol_last`，其余是 `shot_pistol`
- `SFX.shoot(..., {far:true})` 和模拟客机快照 `sh`：队友/其他槽位走 `*_far`，本地槽位走近声

## 预览视频（1080×1920，仅本地，未发布）
`sfx2_build/videos/音效第二版对比.mp4`：约 59 秒，0.93 MB（低于 20 MB）。五项各先「现在」再「新」，中文字幕。

## 重新生成
`sfx2_build/tools/build_sfx2.py`（构建）→ `test_sfx2.py`（测试）→ `make_videos.py`（视频）
