# cityfix 独立复测（程序2）

问题：城市榜（城际对抗）手动设好城市后，在「北京 集结中」点左上「返回」没反应。
被测 release_cityfix/index.html（dca1ef22…），基线 release_animfw4e_titlefx2（3f05d9cc…，线上版），补丁 tools/apply_cityfix_on_titlefx2.py（849a2e90…）。

结论（只说测到的事实，能否上线由牵手本人定）：
- 基线真实复现：触屏 0/10、电脑 0/10 回到大厅（返回走 go('near')，重载同一面板）。
- 修复版：触屏 10/10；电脑 8/10，没成功的 2 次都是「按住拖 ≥4px」，两版一样，原因是按钮里的图片被浏览器拖动，旧问题（证据见 logs/summary.md）。
- 面板其它返回、标签：无卡死、每点 1 次请求，无重复；两版只在根视图返回上有差别（符合补丁意图）。
- 回归：片头跳过不误开声音 0/12（两版）；rt4t 可点时间、黑屏时间和基线一致，rigMain 0、bone_after 0、pageerror 0。

目录：
- logs/summary.md / summary.json：汇总；logs/matrix_summary.md/json：rt4t 矩阵
- logs/repro_*、panel_*、leak_*、drag_probe_*：原始记录；logs/shots/：原图；logs/sheets/：拼图（每张有 _1280.jpg，<400KB）
- tools/：cf_back.py（复现/面板，自写）、drag_probe.py（拖动原因，自写）、rt4t.py/run_rt.py/summarize_t.py/sheet.py（复制自 bulletart_retest）、skip_tests.py（复制自 animfw4e_titlefx2_retest）、lb_server_copy.py（项目后端副本，作本地桩）、run_rest.sh
- 运行约束：未压缩静态服务 127.0.0.1:4261、本地后端 127.0.0.1:4262；timeout + flock /tmp/potato_browser.lock；非本机请求全拦截（0 次）；定位不授权；未部署、未改 release、未读 secrets。
