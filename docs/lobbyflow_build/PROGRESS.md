# 大厅改版 A 步 进度（release_lobbyflow）

- [x] 14:25 读完 PLAN.md、线框 W1/W3/W6 + PC 版、现状截图。建目录 lobbyflow_build/、tools/lobbyflow_src/。
- [x] 14:30 读代码完毕，确定方案（详见下）：
  - HTML：H0 #titleOverlay 加 data-view/data-sheet；H1 去掉 .title-top-utils，开 .lf-home/.lf-home-brand；H2 charGrid…title-actions 整段换成「大厅 actions + 选角页 .lf-select + 设置半屏/联机半屏占位（#titleOverlay 内、.screen-card 外）」；H3 guideCloseBtn 文案「明白了」。
  - CSS：</head> 前插 <style id="lobbyflow-css">（tools/lobbyflow_src/lobbyflow.css）。
  - JS：J1/J2 startBtn 处理提成 startSolo()；J3 titleOn() 大厅视图返回 false；J4 ANIMFW tick() tOn 加 view!=='home'；J5 主闭包末尾（`// ===== end anim_upgrade hooks =====\n\n})();`）前插 LOBBYFLOW 模块（tools/lobbyflow_src/lobbyflow.js）；C1 = cityfix 同一处替换。
  - 视图切换时同时 toggle class lf-sel → 触发 ANIMFW 已有的 class MutationObserver → kick()，不改 ANIMFW。
  - 返回栈：单个 guard 条目模型（非根界面时保证有 1 条 guard；popstate 时退一层，仍非根则再补 guard；回到根时 history.back() 吃掉 guard）。
  - regress：复制 cityfix_build/tools/regress_cityfix.py → lobbyflow_build/tools/regress_lobbyflow.py，ROOT=/lf；预计必须改：copy_lobby 文案（联机开房→建房联机）、pick() 需先进选角页（角色卡在大厅不可见）。
- [x] 14:34 源文件 + 补丁脚本 v0 写好，构建到 lobbyflow_build/wip（迭代用，site/lf→wip），首轮截图 m390/d1280/l926 正常；修 PC 网格 span2、手机角色条武器行。
- [x] 14:41 写好 lobbyflow_build/tools/shots.py（11 个视口，量尺寸/裁切/滚动）与 flow_test.py（T1–T8 功能自测），开始调试。

## 2026-12-03 15:08 
- T1（m390/d1280 单人全流程）fails=0（tap 先滚动到可见）。
- 14:44 wrangler 崩溃（libc abort），用 restart.sh（持锁）重启；两端口 /lf/ 417acdc6、/after/ a46b282b。
- 新建测试副本：tools/regress_lobbyflow.py（2 处改动，diff 在 logs/regress_copy.diff）、tools/city_back_probe_lf.py（仅改输出目录+多记录 lf 视图）、tools/rt4t_lf.py（加站点 lf，lf 先点 #singleBtn）。
- 浏览器锁被程序2 rt4t 长时间占用，T2/T3 排队中。

## 2026-12-03 15:14 续跑（被中断后）
- 新增需求：按钮内 img 防拖。改动：补丁脚本加 D1/D2（城市榜两处 lb-back 的 img 加 draggable="false"）；lobbyflow.css 末尾加防拖规则（#titleOverlay button img / .char-card img / #lbOverlay button img / .lb-back img：-webkit-user-drag:none; user-select:none）；lobbyflow.js 加 NODRAG（MutationObserver 给上述范围 img 统一设 draggable=false，不改 touch-action/overflow）。
- 重建 wip_151256，index md5 6f4bc698d446a906fe52c479e0671416，两端口 /lf/ 已生效。
- 新测试 tools/drag_back.py（城市榜返回 6/10px × 5、选角返回 6/10px × 5、触屏横滑角色条 10 次；cf/a4t2 只做城市榜对照）。
- tools/batch1.sh 一次持锁：T2–T8 + drag lf/cf/a4t2 + 城市榜探针 lf 鼠标/触屏各 5。排队等锁中。

## 2026-12-03 15:30 锁泄漏（我的问题，已解除）
- 14:44 我用 `flock /tmp/potato_browser.lock ./restart.sh` 重启预览，nohup 起的 wrangler 4258 和 lb_server 继承了锁的 fd，锁一直被占着（约 14:45–15:31，程序2 的 rt4t 和我自己的测试都在排队）。
- 15:31 不持锁直接执行 restart.sh 重启这两个进程（只动本预览自己的进程），锁已释放，程序2 的 rt4t 已拿到锁开始跑。两端口 /lf/ 6f4bc698、/after/ a46b282b 正常。
- 以后重启一律用 `flock -o`（执行前关闭锁 fd，子进程不继承）。

## 2026-12-03 15:42 batch1 结果 + 最终构建
- batch1（15:30–15:41，release 前 wip md5 6f4bc698）：T2 m/d、T3、T5（本机中继建房/加入/全员出击/暂停退出）、T7（触屏跳过 5 次无穿透 / 自然播完 / 邀请链接）、T8 全通过；T6 动画请求 lf 大厅 8s 17 个 vs a4t2 40 个；T4 桌面全部 OK 后在「大厅根后退离开页面」那步测试自身竞态抛错（离开页面导致 evaluate 上下文销毁＝预期行为），已改 flow_test.back() 吞掉这一种异常，batch2 重跑 T4。
- 拖拽返回：lf 城市榜 6/10px 各 5 次 10/10、选角返回 10/10、触屏横滑 10/10 滚动且 0 次误选；对照 cf 0/10、a4t2 0/10（全部 dragstart=1 / click=0，旧问题复现）。
- 城市榜返回探针 lf：鼠标 5/5、触屏 5/5，JS 错误 0。
- 最终构建 release_lobbyflow，index md5 6f4bc698d446a906fe52c479e0671416（与测过的 wip 一致）；site/lf → release_lobbyflow；两端口 /after/ a46b282b；wip_* 已删。
- batch2（T4 重跑 + 12 视口截图 + regress 副本 + rt4t lf/a4t2 本地×3 + slow15×1）排队。

## 2026-12-03 16:00 batch2 结果
- T4 重跑 fails=0；最终截图 12 视口（含新增 926×428）home/settings/select 全部：无 <44px 可点元素、无裁切、无整页/卡片滚动、JS 0、404 0（shots/final/，logs/run_shots_final.txt）。
- 可点击/黑屏（同机，--splash --real-user，ranger）：本地 a4t2 6.53/6.54/6.63s vs lf 6.47/6.46/6.48s；黑屏 a4t2 59/55/55ms vs lf 58/58/74ms；slow15 a4t2 17.44s/32900ms vs lf 17.5s/32315ms。不劣于基线。
- regress 第一次：/before/ 老房主页面没有 #singleBtn，我在 pick() 加的进入选角对它不适用 → 改为「有 #singleBtn 才点」（仍是改动1）；第二次在 lbbatch2 处遇 wrangler 再次崩溃（ERR_EMPTY_RESPONSE）。用 flock -o 重启（不泄漏锁），batch3 重跑 regress + T6（T6 改为点击前计数并检查画布有像素）。
- 16:02 重放校验：/tmp 重放与 release_lobbyflow 整目录一致(index 6f4bc698)；--help 不构建；--out 已存在拒绝；--base 非 titlefx2 拒绝；反向替换全部锚点(C1+D1D2+H0-H3+S1+J1-J5=13 处)后逐字节等于基线 3f05d9cc；cf/ba/ba2/titlefx2 index md5 未变；两端口 /after/ a46b282b，after→release_lbsrv。
- 16:04 README.md 草稿已写（@@REGRESS@@ @@T6@@ @@SCRIPT_MD5@@ 待填）。
- 16:05 batch3 完成：regress 副本 96 OK fails=0（JS 0/404 0）；T6 重测通过（大厅 17 请求 vs 基线 40，选角 19，9 画布有像素）。README.md 已补全。两端口 /after/ a46b282b，/lf/ 6f4bc698。待出最终报告。


# B 步（联机路径）

## 2026-12-03 16:07 开始
- 基线 release_lobbyflow 6f4bc698；产物 release_lobbyflow_b；脚本 tools/apply_lobbyflow_b_on_lobbyflow.py；源 tools/lobbyflow_b_src/；文档 lobbyflow_build/b/；预览 site/lfb。
- 德邦补充：#lobbyBackBtn 文案与实际去向一致。
- 16:13 写完 B 源（tools/lobbyflow_b_src/：lobbyflow_b.js=A 模块+B、mode_sheet.html、lobbyflow_b.css）与补丁脚本（12 处锚点 B1–B12），首个 wip md5 cd58c35c，site/lfb 已生效。
- B 测试：tb1 全过；tb2 因 helper 在面板已开时再点 #openLobbyBtn 被遮罩挡住→helper 改为面板已开则直接用（测试脚本修正，非产品问题）。
- tb3 全过（reload 等 readyState complete）；tb4/tb5 全过（tb4 改用 MutationObserver 记录 netStatusText 全部文案，避免 500ms 采样漏掉 12/12；tb5 期望按 PLAN 34「取消=继续游戏」修正，并加回 back→暂停→back→继续 两步）。
- 16:40 B README 草稿 b/README.md（@@ 待填）。A 步 flow_test 拷成 b/tools/flow_test_a_on_b.py（只改输出目录到 b/）跑 t1m/t1d/t2m/t2d/t3/t6/t7/t8；regress 副本 b/tools/regress_lobbyflow_b.py（改动 B1：ROOT→/lfb、输出→b/regress）+ shots_b.py 排队中（锁被他人的 ba_visual 占用，等待）。
- 16:50 A 步 flow_test 在 lfb：t1m/t1d/t2m/t2d/t3/t6/t7/t8 全部 OK，仅 t7_invite_link_with_intro_no_error 按 A 期望（邀请直接进联机层）失败——B 步有意改为落选角页(加入)，同次记录 errors=[]、view=select，由 tb3_invite_with_intro 覆盖。开场跳过 ×5 未退化。
