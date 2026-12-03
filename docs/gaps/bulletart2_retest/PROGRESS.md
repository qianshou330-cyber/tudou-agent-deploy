# PROGRESS（程序2 bulletart2 独立复测）

- 2026-12-03 14:51:18 北京时间 开始。前置：md5 被测 7e865721… ✅、基线 bc311264… ✅、补丁 5a2a1a04… ✅、线上副本 3f05d9cc… ✅；/tmp/ba2_replay 重放产物 md5 一致、diff -rq 无差异（REPLAY_SAME）；release_bulletart vs release_bulletart2 diff -rq 只有 index.html。index.diff（logs/index.diff，132 行）只改 BULLETART 模块（L7528–7714）。
- 工具从 gaps/bulletart_retest/tools 全部复制（ba_visual/rt4t/run_rt/coop_rt/relay_local/sim_seed/frozen_cmp/title_wave/sheet/summarize_*），加站点 ba2；rt4t 加全量请求记录 netall 和 __bulletart.st。
- 站点目录 /tmp/ba2_rt_site（软链 ba / ba2 / a4t2）。
- 静态 4261：PID 4033567（timeout）/4033568（http.server），不压缩。
- 回归矩阵 tools/run_rt.py PID 4033573（setsid，可续跑：已有 json 跳过）：T2/BA/B2 三版交替，local 3 轮、slow15 4 轮，每轮换起始顺序。矩阵跑时不并行其它浏览器任务（避免负载干扰时间）。
- 2026-12-03 14:54:11 队列 tools/run_rest.sh PID 4035659（setsid，等矩阵结束才开始，可续跑）：慢网首次出现 ba2/ba 相邻 2 轮 + 敌弹长窗 + DPR1/3、本地/回退、冻结、同种子、标题转场、联机四配对。
- 本地联机中继 tools/relay_local.py 127.0.0.1:4262（静态 /tmp/ba2_rt_site + /ws），PID 见下行。
- 注意：开跑时锁被其他代理的 flow_test.py 占用（不是我的进程，没动），矩阵第一组在排队。
4035895 4035896 
- 2026-12-03 15:05:03 锁被其他代理长任务（flow_test.py，timeout 2400）占着，原来的 timeout 包在 flock 外会把排队时间也算进去 → 关掉自己的 run_rt/run_rest（PID 4033573/4035659 及子进程），改成 flock 里面再 timeout，重启：run_rt PID 4042611，run_rest PID 4042625。
- 2026-12-03 15:17:45 发现 /tmp/potato_browser.lock 被别人的常驻服务继承持有：PID 4029243（wrangler dev --port 4258）和 4029333（lbsrv_build/server/lb_server.py），都不是我的进程（从别人的 flock 脚本里启动、继承了锁的 fd），所以锁一直不释放；我的矩阵和另一个 batch1.sh 都在排队。不动别人的进程，先等。
- 2026-12-03 15:39:22 锁 15:29 左右释放（别人重启了服务）。T2 local r1 15:30 完成（rc=0，1519s 里含排队）。之后矩阵与别人的 batch1.sh 轮流拿锁（串行，不并发）。
- 2026-12-03 16:09:50 矩阵进度：local r1/r2 三版完成，slow15 r1 三版 + BA/B2 r2 完成；目前全部 rigMain 0 / bone_after 0 / pageerror 0，slow15 可点 25.88–25.94s、黑屏 30.46–30.61s，无离群。
- 2026-12-03 16:29:46 回归矩阵 ALL DONE（16:26，21 组齐：三版 local 3 轮、slow15 4 轮，无 stalled）。已汇总 logs/matrix_summary.md/json、logs/preload_net.md/json。run_rest 队列 16:26 开始：V_ba2_d2_slow15 完成，V_ba_d2_slow15 在跑。
- 2026-12-03 16:35:08 首批结果：V_ba2_d2_slow15 旧画法 0/3946 帧、火箭 N→O 0；相邻 V_ba_d2_slow15 旧画法 1125/3901、火箭 N→O 2。矩阵真实开屏 slow15：BA miss 14–15，B2 miss 0（四轮）。
