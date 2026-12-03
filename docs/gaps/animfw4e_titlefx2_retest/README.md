# animfw4e_titlefx2 小复测（程序2）
- 对象：release_animfw4e_titlefx2/index.html md5 3f05d9cca10267349236b0c2c571cc22；对照 release_animfw4e_titlefx 8e3f387f、4e bb276bb7（只读，未改）。
- 服务：自起 http.server 4261（无压缩），已关闭。浏览器均在 timeout+flock /tmp/potato_browser.lock 下；webdriver=false。
- 工具 tools/：rt4t.py（+a4t2）、summarize_t.py、skip_tests.py（leak/btn/fade/hold）、video_t.py、run_t2.py（矩阵队列）、run_tests.sh。
- 结果：logs/summary.md、logs/summary.json、logs/{leak,btn,fade,hold}_{a4t,a4t2}.json、logs/m/、logs/shots/。
- 拼图（png + 1280 宽 <400KB 的 *_1280.jpg）：logs/shots/sheet_leak_old_vs_new、sheet_btn_new、sheet_btn_skip_old_vs_new、sheet_fade_hold、sheet_firstPlayingDrawSprite_hero、sheet_blackHUD_T2_vs_T1、video_sheet_v1_title_skip_wave1_play。
- 视频：video/v1_title_skip_wave1_play.mp4。
- 结论见 logs/summary.md。不判上线；真机/微信未核实。
