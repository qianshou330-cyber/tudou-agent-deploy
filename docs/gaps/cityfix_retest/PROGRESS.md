# PROGRESS（程序2 cityfix 复测）

- 2026-12-03 14:16:53 北京时间 开始。md5：cityfix dca1ef22 ✅ 基线 3f05d9cc ✅ 脚本 849a2e90 ✅；临时目录重放 md5 一致 REPLAY_SAME；diff -rq 只有 index.html；diff 只 1 行（18890，card.onclick 返回分支加 near/global/tier/prov/prog → back()）。
- 工具复制：rt4t.py/run_rt.py/summarize_t.py/sheet.py（bulletart_retest）、skip_tests.py（animfw4e_titlefx2_retest）；后端用项目自带 lbsrv_build/server/lb_server.py 的副本 tools/lb_server_copy.py（原件 md5 fdd62acc），只听 127.0.0.1:4262，DB /tmp/cf_lb/lb.db，LB_SECRET 为本次随机生成的一次性值（不读 secrets）。
- 进程：静态 4261 PID 3970872/3970868；lb 4262 PID 3970873/3970869。
- 2026-12-03 14:27:29 矩阵 CF/T2 ×2 轮跑完；冒烟 repro a4t2 touch 1 次复现（返回不关）。run_rest.sh 后台：repro×4、panel×4、skip leak×2。
- 14:40 run_rest.sh 全部完成（repro×4、panel×4、leak×2）。
- 14:45 drag_probe（cf、a4t2）：拖 ≥4px 触发 dragstart 无 click；img draggable=false 后正常。
- 14:47 拼图 logs/sheets/01–07；summary.md/json、matrix_summary 写好。
- 14:50 已关自己的进程 3970872/3970868/3970873/3970869（run_rest 3984365 已自行结束），4261–4265 无监听；收尾 md5 复核一致。完成。
