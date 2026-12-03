# 4e+titlefx 冒烟复测汇总（对局 = 绘制当时 state==playing；ms 相对 play 第 0 帧；可点/dcl/load 单位 s）

| 组 | 可点s | 开屏移除s | 开场动画 | 黑屏(点开始→世界开画)ms | 第1波转场 | dcl s | load s | tStart ms | play_t0 ms | title骨 | playing rigMain | last_bone | first_sprite | 首帧精灵 | 角色对 | bone_after | neither(前/后) | 1x/2x帧 | 首2x | 世界开画 | selAbort | png/中断 | pageerror | 卡片回跳 | wall s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| T1_B_local_w600_ranger_none | 6.4 | 2.78 | done 4.11s | 65 | shown 1 ready True | 0.37 | 0.42 | 7087 | 7152 | 3 | 0 | — | 0 | ranger/stand_2x.png | True | 0 | 0(0/0) | 0/1184 | 0 | 0 | 0 | 25/0 | 0 | 0 | 27.8 |
| T1_B_slow15_w300_ranger_none | 25.87 | 25.87 | skip/notready | 30775 | shown 0 ready True | 25.87 | 57.0 | 26268 | 26280 | 0 | 0 | — | 30763 | ranger/stand_2x.png | True | 0 | 1825(1824/1) | 0/2338 | 30763 | 30763 | 0 | 6/0 | 0 | 0 | 97.0 |
| T2_B_local_w600_ranger_none | 6.48 | 2.78 | done 4.19s | 57 | shown 1 ready True | 0.41 | 0.46 | 7213 | 7270 | 6 | 0 | — | 0 | ranger/stand_2x.png | True | 0 | 0(0/0) | 0/1184 | 0 | 0 | 0 | 25/0 | 0 | 0 | 27.7 |
| T2_B_slow15_w300_ranger_none | 25.84 | 25.84 | skip/notready | 30672 | shown 0 ready True | 25.89 | 56.95 | 26300 | 26313 | 0 | 0 | — | 30659 | ranger/stand_2x.png | True | 0 | 1821(1820/1) | 0/2349 | 30659 | 30659 | 0 | 6/0 | 0 | 0 | 97.2 |

RS15：

## 结论（程序2 独立复测；截图/视频抽帧本人用 Read 亲看）
- 被测 md5 3f05d9cca10267349236b0c2c571cc22（跑前、跑后一致）；对照 8e3f387f、4e bb276bb7 未改。diff -rq titlefx titlefx2：只有 index.html 不同；index.html diff 35 行，全在开场脚本（fingers 计数、pointer/touch/mouse/click 吃事件、finish() 不再立刻 pointerEvents:none、淡出期 document 捕获层吞事件、手指未抬则等抬手再拆遮罩并多留 50ms），与程序的 intro.js.diff 一致。
- 口径：webdriver=false（init 脚本）；local 真实开屏；390×844 DPR2 触屏；未压缩服务 4261。联机开房：WebSocket 换桩 + context.route 拦截非 127.0.0.1 请求（实际只打开房间界面，没有发请求）；全屏：requestFullscreen 只计数。

### 1. 触屏点「跳过 ›」（leak，各 12 次：tap/快点15ms/按住0.4s/按住1.2s/拖25px再抬/拖90px再抬 各 2 次）
| 版本 | 弹出声音设置 | click 到达声音按钮 |
|---|---|---|
| 8e3f387f（旧） | **8/12**（tap、快点、长按0.4、长按1.2 全部复现；两种拖动不产生 click，0） | 8/12 |
| 3f05d9cc（修复） | **0/12** | 0/12 |
截图拼图 sheet_leak_old_vs_new（上旧下新）。

### 2. 开场结束后第一下（btn：自然播完 / 触屏点跳过 × 立即（≈52–76ms）/ +80ms（≈129–147ms）× 7 控件；每个新开页面）
- 修复版 28/28 全部第一下就生效：声音→声音设置；玩法说明→玩法说明；全屏→requestFullscreen 被调用 1 次+「已请求全屏模式」提示（无头浏览器无实际全屏，只记调用）；开始战斗→进入对局；联机开房→联机房间界面（没有请求发出）；特工任务→任务面板；角色卡片→选中「神枪土豆」。第一下到达时刻距开场结束 52–76ms（asap）。
- 旧版：自然播完 14/14 正常；点跳过后 14 次里 14 次都被穿透弹出的声音设置遮住（除声音/卡片外目标没触发）——这是已知问题，不是「吃第一下」。
- **修复版的副作用（需决定）**：开场淡出期间（点跳过后约 0.33s，自然播完前最后约 0.5s）点击会被吞掉（遮罩保持可接收事件）。旧版此时点击会穿到标题页。实测 fade：在淡出中点「玩法说明」，旧版自然播完 2/2 打开、新版 0/2；跳过后 120ms：旧版 0/2（被穿透的声音弹窗盖住）、新版 0/2（被吞）。开场结束（state=done）后的第一下不受影响。
- 手指不抬：修复版点跳过后手指一直按住，开场层保持（state 仍为 playing，但已淡成透明）直到抬手，抬手后约 124ms 拆除，抬手 300ms 后点玩法说明正常打开；旧版立刻 done 但抬手后 click 落到声音设置。淡出中按下并按住 0.5s（遮罩被拆）再抬：旧版打开了玩法说明（按下时穿透），新版没有冒出点击；两指同时（一指跳过一指压声音位置）两版都不弹声音设置。pageerror 全 0。

### 3. 对局矩阵（真实开屏，webdriver=false，含开场）
| 组 | 可点 s | 开场 | 黑屏 ms | 首帧 | rigMain | bone_after | pageerror |
|---|---|---|---|---|---|---|---|
| T2 修复版 B_local_w600 ranger_none | 6.48（开屏移除 2.78） | 播完 4.19s | 57 | ranger/stand_2x ✓ | 0 | 0 | 0 |
| T1 8e3f387f B_local_w600 ranger_none（相邻对照） | 6.40（2.78） | 播完 4.11s | 65 | ranger/stand_2x ✓ | 0 | 0 | 0 |
| T2 修复版 B_slow15_w300 ranger_none | 25.84 | 不播（notready） | 30672（load 56.95s） | ranger/stand_2x ✓（30659ms） | 0 | 0 | 0 |
| T1 8e3f387f B_slow15_w300 ranger_none | 25.87 | 不播 | 30775（load 57.00s） | ranger/stand_2x ✓ | 0 | 0 | 0 |
- 可点时间和黑屏时长与 8e3f387f 相同（local +0.08s 在噪声内）。wall 28/97s、load 非 0，无 stalled。selAbort 0、中断 png 0。首帧主角裁切拼图 sheet_firstPlayingDrawSprite_hero：Godot 序列帧黄土豆+牛仔帽，枪为叠层。

### 4. 视频 ①（video/v1_title_skip_wave1_play.mp4）
- 28.80s，2,406,824 B，h264，390×844，25fps，720 帧（ffprobe）。内容：开屏 → 开场动画 → 约 2.1s 触屏点「跳过 ›」→ 标题页（无声音设置弹窗，录制中断言 overlays=[titleOverlay]）→ 选神枪土豆 → 开始 → 第 1 波横幅 → 走动、追敌受击（hp 18→6）。拼图 logs/shots/video_sheet_v1_title_skip_wave1_play.png（+_1280.jpg）。触点在录屏里不可见。

### 判定（仅检测范围）
- 跳过穿透：修复 ✓（旧 8/12 → 新 0/12）。开场结束后的 7 个控件第一下都不被吃 ✓。对局矩阵 ✓。
- 需要决定：淡出期（约 0.33–0.5s）的点击被吞；点跳过后手指不抬时遮罩保留到抬手。不判上线；真机/微信未核实。
