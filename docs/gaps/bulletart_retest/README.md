# bulletart 独立复测（程序2）

**结论（只说实测，不判断能不能上线）**
- 前置：md5、重放、目录差异、diff 审阅都过了。
- 判定、数值、同种子模拟都和基线一致。
- ?bulletart=0 完全回退。
- 联机 4 种配对都能进局、不报错，客机子弹方向正确。
- 回归矩阵 3 轮都过了（rigMain 0、bone_after 0、pageerror 0）。
- 实测问题：
  - 慢网下每种子弹第一次出现先画旧画法再切新图：敌弹约 9–10s，左轮/冲锋 >3.5s。
  - 火箭两帧分开加载，会新旧交替闪：本地约 90ms，slow15 约 1.5s。
  - 满载快照每包约 +700B（+23%）。
- 真手机 / 微信：未核实。

详细结果在 **logs/summary.md**，数据在 logs/summary.json。

## 拼图（1280 宽 jpg，都 <400KB）
- logs/shots/sheet_frozen_1280.jpg：冻结场景。基线 / ?bulletart=0 / 新图。
- logs/shots/sheet_vis_d2_zoom_1280.jpg：真实对局逐把武器（DPR2）。
- logs/shots/dpr123_cmp_1280.jpg：DPR1/2/3（行）× 麻醉表T3 / 火箭T3 / 过载青（列）。
- logs/shots/sheet_slow15_old_vs_local_1280.jpg：**问题 1 的证据**，slow15 下还在画旧画法。
- logs/shots/sheet_coop_1280.jpg：联机 4 种配对的客机 / 房主截图。
- logs/shots/sheet_titlewave_1280.jpg：标题页和波次转场，新版 vs 基线。

## 工具（tools/）
- rt4t.py：从 animfw4e_titlefx2_retest 复制，加了 ba 站点，记录 art/bullets 请求。
- run_rt.py：矩阵队列，可以续跑。
- summarize_t.py：矩阵汇总。
- ba_visual.py：真实对局子弹画面 + 首次出现检测。
- frozen_cmp.py：冻结场景对比。
- png_check.py：PNG 离线检查。
- sim_seed.py：同种子模拟。
- relay_local.py：本地联机中继，按 relay/room.js 移植，只监听 127.0.0.1。
- coop_rt.py：联机测试。
- title_wave.py：标题页和转场截图。
- sheet.py：拼图。
- summarize_ba.py：生成 summary.json。
- run_rest.sh：后续测试队列。

每个浏览器步骤都是 `timeout` + `flock /tmp/potato_browser.lock`。端口只用了 4261 / 4262，已经关掉。
