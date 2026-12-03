# 大厅流程改版 · 第 A 步（单人路径 + 视图状态机 + 返回栈）

依据：`design_lobby_flow/PLAN.md`（Q1–Q12 全按推荐）。本步只做单人路径；建房 / 加入 / 邀请链接 / 房间页 / 联机退出确认属 B 步。
产物目录 `release_lobbyflow/`（只此一个新目录；未改任何已有 release_* / site-* / stack_final 等；未部署、未 SSH、未 git push）。

## 构建
```
cd /workspace/share/uploaded_game
python3 tools/apply_lobbyflow_a_on_titlefx2.py --base release_animfw4e_titlefx2 --out release_lobbyflow
```
- 基线只认 `release_animfw4e_titlefx2/index.html` md5 `3f05d9cca10267349236b0c2c571cc22`；基线已含 CITYFIX / LOBBYFLOW 则拒绝。
- 脚本先复现 cityfix C1（城市榜根视图「返回」= 关面板），并校验「基线 + C1」与 `release_cityfix/index.html`（`dca1ef22dcd8ff65b4d5a6cc18f08d12`）逐字节相同；`--cityfix` 可换目录，目录不在则按内置期望行校验。
- 每个锚点必须恰好命中 1 次，否则退出且不写任何文件；`--out` 已存在拒绝；`--help` 不构建；三个源文件 md5 写死校验。
- 大块源：`tools/lobbyflow_src/`（lobbyflow.css / title_body.html / lobbyflow.js）。

## md5
| 文件 | md5 |
|---|---|
| release_lobbyflow/index.html | 6f4bc698d446a906fe52c479e0671416 |
| tools/apply_lobbyflow_a_on_titlefx2.py | c0d2005cfd71a664f04df26de9c3fde7 |
| tools/lobbyflow_src/lobbyflow.css | 8e90bda6bfe9dff5b472b7a454adc0f0 |
| tools/lobbyflow_src/lobbyflow.js | 4084f46542bf9a23db94c6759f70b9a9 |
| tools/lobbyflow_src/title_body.html | 489c701e43c7c18d2169bf6e1fe08110 |
| 基线 release_animfw4e_titlefx2 | 3f05d9cca10267349236b0c2c571cc22（未变） |
| release_cityfix / bulletart / bulletart2 | dca1ef22… / bc311264… / 7e865721…（未变） |

## 锚点（13 处，各恰好 1 次）
C1 城市榜返回（= cityfix）；H0 `#titleOverlay` 加 `data-view="home" data-sheet=""`；H1 去顶栏 4 个小按钮并开 `.lf-home`；H2 角色卡…底部按钮整段 → 大厅入口 + 选角页 + 设置半屏 + 联机半屏占位；H3 `guideCloseBtn` 文案「明白了」；**D1/D2 城市榜两处 `button.lb-back` 里的 `<img>` 加 `draggable="false"`（新增）**；S1 `</head>` 前插 `<style id="lobbyflow-css">`；J1/J2 `startBtn` 处理提成 `startSolo()`（函数体一字不改）+ 重新绑定；J3 ANIMFW `titleOn()`；J4 ANIMFW `tick()`；J5 主闭包末尾插 LOBBYFLOW 模块。
重放校验：/tmp 重放整目录与 release_lobbyflow 一致；反向替换全部 13 处后逐字节等于基线。

## Diff 摘要
完整 diff：`lobbyflow_build/logs/index.html.diff`（相对 titlefx2：11 个 hunk，约 +530 / −24 行）。
- HTML：顶栏 4 按钮删除；新增 HOME（城市榜横幅 `#lbEntry`、`#singleBtn`「单人游玩」+ 数字键提示 + `#lfTutBadge`「含新手教学」、`#openLobbyBtn`「建房联机」、`#cb1TaskBtn`（cb1InitUI 追加）、`#lfSettingsBtn`）；SELECT（`#lfBackBtn`、模式标签 `#lfModeTag`「本局重玩教学 ✕」、`#charGrid` / `#charDescBar` / `#diffRow` / `#startBtn`）；设置半屏 `#lfSheetSettings`（原 4 按钮 id 不变 + 「减少动态」）；`#lfSheetMode` 占位。
- JS（只此 4 处动已有代码）：`startSolo()`；`titleOn()` 加 `el.dataset.view === 'home'` → false；`tick()` 加 `title.dataset.view !== 'home'`；其余全在新增的 LOBBYFLOW 模块（视图/半屏、设置、重玩教学→选角、History API 返回栈、快捷键、动画联动、图片防拖）。
- 不动：联机网络逻辑/消息格式/存档字段、子弹/弹壳、TITLEFX、sfx/bgm/vfx_smoke/蛮牛、window.onload（含 `?room=`）、REV。不新增 overlay、不改 `setOverlay` id 列表；`state` 始终为 `'title'`。

## 防拖（德邦转来的程序2 复测要求）
1. D1/D2：城市榜 `button.lb-back > img` 加 `draggable="false"`；CSS `-webkit-user-drag:none; user-drag:none; user-select:none`。
2. 统一规则：`#titleOverlay button img, #titleOverlay .char-card img, #lbOverlay button img, .lb-back img`（CSS）；LOBBYFLOW 模块里 MutationObserver 给同范围 img 设 `draggable=false`（覆盖动态生成的角色卡头像、返回按钮等）。只关图片拖拽/选中，不改 `touch-action` / `overflow`，所以角色条触屏横滑不受影响。
3. 实测（`tools/drag_back.py`，logs/drag_*.json，shots/drag/）：

| 场景 | 站点 | 6px | 10px |
|---|---|---|---|
| 城市榜返回，电脑鼠标按下→横移→松手 | **lobbyflow** | 5/5 返回成功 | 5/5 |
| 同上（对照，只记录不改） | cityfix（/cf） | 0/5（dragstart=1，click=0） | 0/5 |
| 同上（对照） | titlefx2（/a4t2） | 0/5 | 0/5 |
| 选角页「‹ 返回」 | lobbyflow | 5/5 回到大厅 | 5/5 |
| 手机角色条触屏横滑（CDP touch，390×844） | lobbyflow | 10/10 次 scrollLeft 变化 >20px，0 次误改选中角色 | — |
旧问题在 titlefx2 / cityfix 上 100% 复现，lobbyflow 修复。

## 测试结果
环境：本机预览 4257/4258（`site/lf`→release_lobbyflow），Chrome headless（swiftshader），`/tmp/potato_browser.lock` 串行。脚本都在 `lobbyflow_build/tools/`，日志在 `logs/`，截图在 `shots/`。
- **功能 flow_test.py**：T1 单人全流程（m390 / d1280）、T2 设置半屏（m/d）、T3 教学标记（新手/老玩家/`tutorial=0/1`）、T4 返回栈与快捷键、T5 现有联机（本机中继建房/加入/全员出击/暂停退出）、T6 动画联动、T7 开场（触屏跳过 ×5、自然播完、邀请链接+开场）、T8 旋转：全部通过（T4 在第一轮里因测试自身竞态抛错，已修测试并单独重跑 fails=0，日志 `flow_lf_t4.json`）。
- **尺寸/截图 shots.py**：12 视口（390×844、390×667、360×640、320×568、414×896、926×500、926×428、844×390、667×375、1280×800、1366×768、1920×1080）× home/settings/select：无 <44px 可点元素、无裁切、无整页/卡片滚动、JS 0、404 0（`shots/final/`，`logs/shots_final.json`）。
- **城市榜返回探针 city_back_probe_lf.py**：鼠标 5/5、触屏 5/5，JS 错误 0（`logs/probe_lf_*.json`）。
- **regress 副本 regress_lobbyflow.py**：**96 个 OK，fails=0**（与 titlefx2 基线 regress4t2 的 96 OK 数一致），JS 错误 0（唯一两条 `net::ERR_FAILED` 控制台项出现在「排行榜服务不可用」降级用例里，属该用例的预期且被原脚本忽略表过滤）、404 0。第一次运行因 /before/ 老页面没有 `#singleBtn` 失败（测试副本问题，已改）；第二次因 wrangler 崩溃（`ERR_EMPTY_RESPONSE`）中断；`flock -o` 重启后第三次完整通过（`logs/run_regress_lf3.txt`，`regress/logs/regress_lbsrv.json`）。
- **T6 动画**：大厅 8s 内动画请求 **17 个**（titlefx2 基线 40 个），大厅可见角色卡画布 0（基线 9）；点「单人游玩」后 8s 内再请求 19 个，选角页 9 个画布全部可见且有像素；`state` 在大厅/选角/返回/建房联机入口全程为 `title`；JS 错误 0（`logs/flow_lf_t6.json`）。第一轮测得选角页 0 个请求是测试计数时机问题（点击前请求已发出），已改为点击前计数后重测。
- **可点击 / 黑屏（rt4t_lf.py，同机，`--splash --real-user`，ranger 无帽）**：

| 条件 | 站点 | 可点击 s | 黑屏 ms |
|---|---|---|---|
| 本地 ×3 | titlefx2 | 6.53 / 6.54 / 6.63 | 59 / 55 / 55 |
| 本地 ×3 | lobbyflow | 6.47 / 6.46 / 6.48 | 58 / 58 / 74 |
| slow15 ×1（`--play-ms 70000`） | titlefx2 | 17.44 | 32900 |
| slow15 ×1 | lobbyflow | 17.50 | 32315 |
不劣于基线（本地差在噪声内；slow15 只跑 1 次，样本少）。

### regress 副本相对 regress_cityfix.py 的改动（没有放宽任何断言）
`logs/regress_copy.diff`：① `ROOT`、输出目录改 lobbyflow；② `pick()`：角色卡现在在 SELECT 视图里，若页面有 `#singleBtn` 且不在选角视图，先点「单人游玩」再点卡（/before/ 老页面没有该按钮，照旧）；③ `copy_lobby`：期望文案「联机开房」→「建房联机」（PLAN 改名）。
其它测试副本：`city_back_probe_lf.py`（只改输出目录 + 多记录视图）；`rt4t_lf.py`（加站点 lf，lf 先点 `#singleBtn`；md5 运行时记录）。

## PLAN §8 验收表（通过 / 未通过 / 未核实；B/C 步项写「后续」）
| # | 结果 | 依据 / 备注 |
|---|---|---|
| 1 | 部分通过 | 落大厅、「含新手教学」角标通过（T3）；「不弹玩法说明」没有用清空存档单独断言（测试预置了 guide_seen）→ 该点**未核实** |
| 2 | 通过 | T3：全能土豆预选标「推荐」；regress 教学全流程、可跳过 |
| 3 | 通过 | T3 veteran：无角标、无教学提示 |
| 4 | 通过 | T2：重玩教学→选角，标签「本局重玩教学 ✕」，✕ 后第 1 波正常，不点则进教学；regress 覆盖完成/跳过清标记 |
| 5 | 通过 | T3 `tutorial=0/1` |
| 6 | 通过 | T1 角色/难度/开局；开局武器/天赋/帽子由 regress `existing`（既有单机）覆盖，`startSolo()` 函数体与原一致 |
| 7 | 后续（C 步） | `lastsel` 存档 C 步做；A 步默认全能土豆/普通，本页会话内保留选择（T8） |
| 8 | 通过 | T1：暂停→返回选角界面、结算→更换土豆特工均到选角（单人不确认）；再来一局不变 |
| 9 | 未核实 | 锁定角色点开始的提示由未改动的原处理产生，未单独断言 |
| 10–17 | 后续（B 步） | 建房半屏/选角（建房）/房间页。A 步：`#openLobbyBtn` 仍走原联机层，T5 验证现有开房/加入/全员出击可用 |
| 18–22 | 后续（B 步） | 加入路径；联机消息格式 A 步未改 |
| 23–27 | 后续（B 步） | `?room=` 属 B 步；A 步 T7 验证 `?room=` + 开场不报错、行为同旧 |
| 28 | 部分通过 | A 范围通过（T4：大厅不拦截、选角→大厅、局内返回=暂停；设置/声音/任务/城市榜逐层，popstate 逐层）；商店/升级/宝箱「忽略并提示一次」和说明层的返回**未单独测**；建房/加入/房间页确认属后续 |
| 29, 30 | 后续（B 步） | |
| 31–33, 35 | 后续 / 未核实 | 联机回流与 ROOMCAP 代码 A 步未碰；regress 联机用例覆盖主路径，未逐条按本表断言 |
| 34 | 后续（B 步，P5） | A 步联机暂停「返回选角界面」只回大厅，**不离房**（T5 记录 `net.mode`），修复属 B 步 |
| 36–38 | 后续 / 未核实 | 断线逻辑未改，未测 |
| 39 | 通过（红点逻辑未动） | regress 任务领取用例；选角页角色条红点未单独断言 → 该点未核实 |
| 40 | 通过 | 城市榜四种状态沿用原逻辑；返回逐层、根视图返回关面板：探针鼠标 5/5、触屏 5/5；防拖 6/10px 各 5/5 |
| 41 | 未核实 | 上周结算触发点未改，未测 |
| 42 | 通过 | 390×844、360×640、320×568、414×896：五个入口首屏、无 <44px；主按钮 min-height 54px、在下半屏（shots/final） |
| 43 | 通过 | 667×375、844×390、926×428、926×500：不裁切，开始按钮首屏 |
| 44 | 通过 | 1280×800、1366×768、1920×1080 无整页滚动，「开始战斗」首屏（P1） |
| 45 | 通过（A 范围） | T4：大厅 1/2/T/C/Esc；选角方向键/WASD/1-2-3/Enter/Esc；输入房号时快捷键不触发、Esc 不误关；局内 WASD/Esc 照旧 |
| 46 | 通过 | T8：844×390↔390×844↔1280×800↔390×667 选择不丢 |
| 47 | 通过 | T2：减少动态开关；`html.lf-rm` / `prefers-reduced-motion` 下半屏和页面切换只淡入淡出（CSS 检查 + 开关可用；未录制动画帧对比 → 视觉部分未核实） |
| 48 | 通过 | T6：见上；大厅不绘角色卡动画，选角页恢复 |
| 49 | 通过 | T7：触屏跳过 5/5 无穿透；自然播完 logo 落点有宽度、`INTRO.state==='done'`；邀请链接+开场不报错 |
| 50 | 通过 | 所有测试 JS 错误 0、404 0；T6 全程 `state==='title'` |
| **新增 防拖** | 通过 | 见上表：城市榜返回、选角返回 6/10px 各 5/5；触屏横滑 10/10；对照基线复现旧问题 |

## 对 PLAN 的偏差 / 需要知道的点
1. **ANIMFW 副作用（J3）**：大厅视图 `titleOn()` 返回 false，世界里英雄的预取走 `PF_STATES`（hit/death）而不是 `PF_TITLE`（walk/stand）。实测大厅 8s 动画请求 17 个（基线 40 个），选角页恢复请求并绘制；未发现开局黑屏变差。因 tick 在 `!tOn` 时停循环、只靠 `#titleOverlay` 的 class 变化重启，模块在切视图时顺带切换 class `lf-sel` 来触发 `kick()`。
2. **联机半屏是占位**（`#lfSheetMode`「（B 步实现）」）；「建房联机」按钮沿用原 `#openLobbyBtn` → 原 `lobbyOverlay` 行为，保证现有联机可用。
3. **房间页返回只提示**「在房间里请点「退出房间」离开」并停留（B 步做确认/离房）；联机暂停「返回选角界面」A 步落大厅但**不离房**（P5 的离房属 B 步）。
4. `#lobbyBackBtn` 文案未改（仍「返回单人选角」，实际回大厅）；改「取消」属 B 步。
5. 历史栈用「单守卫条目」模型（非 PLAN 写的每层 push 一条）：非根视图时 push 一条 `{lfGuard:1}`，popstate 逐层 `backOne()`，仍非根则补 push，到根且有守卫才 `history.back()` 释放。大厅根不拦截。顺序：保存图→声音→城市榜→任务→局内暂停/继续→商店/升级/宝箱忽略并提示→结算→玩法说明→联机层→半屏→选角→大厅。
6. 设置半屏里 `#paTitleSoundBtn` 文案由原声音代码控制（「声音/静音中」），CSS `::after` 追加「音量 / 背景音乐 / 震屏 / 特效 ›」提示。
7. 重玩教学：点后跳选角并显示「本局重玩教学 ✕」，✕ 删除 `sessionStorage.forceTutorialOnce`；「减少动态」复用已有 `#pauseReduceBtn` 的逻辑与存档字段（不新增存档字段）。
8. `lastsel` 存档字段 A 步**没有写**（PLAN 7.7 属 C 步）。
9. 键盘：选角页手机角色条一行时上下键 ±1，横屏 5 列 ±5，电脑 3×3 ±3（PLAN 未细写）。

## 未核实
- 微信 / 抖音内置浏览器、iOS 边缘滑动返回对 `pushState/popstate` 的真实表现；Chrome「跳过无交互历史条目」对守卫条目的影响（headless 里逐层返回正常）。
- 真机触屏手感（只用 CDP touch）；真机 / 低端机的角色条滚动流畅度；iOS Safari 的 `env(safe-area-inset-bottom)`。
- 减少动态的视觉效果（只验证开关与 CSS 规则）。
- PLAN 表中 1（不弹玩法说明）、9、31–33、35、36–38、39（选角红点）、41 未单独断言（见表）。
- 低速网络只测了 slow15 一次；本地可点击/黑屏每站点 3 次。
- 与程序2、其它 agent 共用机器和锁，计时受并发影响（对照同机交替跑）。

## B 步前置说明
- `window.onload` 的 `?room=` 目前仍直接 `joinFriendRoom`；B 步要改成 `ui = {view:'select', intent:{kind:'join', code}}` 并保留 `?room=` 不清除。
- `startSolo()` 已独立；B 步在 `#startBtn` 绑定处按 `intent.kind` 分派（host → `setOverlay('lobbyOverlay'); startHostRoom()`；join → `joinFriendRoom(code)`；edit → `sendMyCharMsg()`）。`sendMyCharMsg()` 需从两处发送点抽出，字段不变。
- 模块导出 `window.__lobbyflow`（`ui/view/sheet/root/guard/top/H/log/setView/setSheet/backOne`），`setSheet('mode')` 和 `#lfSheetMode` 已预留；`backOne()` 的 lobbyOverlay 分支、`wasCoop`（capture 阶段监听 `#quitBtn/#backTitleBtn`）是 B 步要改的接缝。
- 历史栈：B 步进入房间要加 `#room` 层与确认；离房后后退不得回到失效房间页（PLAN 29）。
- 联机退出 P5：确认 → `roomcapLeaveRoom()` + `resetNet()`，并改文案「退出并离开房间」。
- 选角页需要 intent 感知的难度行显隐（join 时隐藏）。

## 过程记录
`PROGRESS.md`。其中 14:44–15:31 我用 `flock … restart.sh` 重启预览，nohup 起的 wrangler/lb_server 继承了锁 fd，占锁约 45 分钟（程序2 的 rt4t 也在排队），已于 15:31 不持锁重启释放；之后重启一律 `flock -o`。预览 wrangler 在测试期间至少崩溃 2 次（libc abort / ERR_EMPTY_RESPONSE），每次重启后重跑受影响的用例。
