# PROGRESS（程序2 bulletart 复测）

- 2026-12-03 12:45:49 北京时间 开始。前置检查已过：md5 bc311264…、重放一致（REPLAY_SAME）、diff -rq 仅 index.html + art/bullets/（50 PNG）。index.diff 168 行已读，未见问题。
- 工具从 gaps/animfw4e_titlefx2_retest/tools 复制 rt4t.py / summarize_t.py；rt4e.py 作参考副本。
- 站点别名目录 /tmp/ba_rt_site（只读软链：ba→release_bulletart，a4t2→release_animfw4e_titlefx2）。
- 2026-12-03 12:46:31 静态服务 4261 PID 3813851（http.server，不压缩）；回归矩阵 tools/run_rt.py 后台启动（BA/T2 交替 ×2 轮）。
- 2026-12-03 13:09:37 回归矩阵 8 组 + run_rest 全部跑完。冻结对比场景有树干扰，改 frozen_cmp.py（清树/掉落、子弹上移）重跑；新增 sim_seed.py 同种子模拟。
- 2026-12-03 13:19:15 BA slow15 r2 黑屏 35.9s（T2 30.6s）、帧数偏低，加第 3 轮 r3 相邻重跑判断是否噪声。
- 2026-12-03 13:29:48 关闭自己的 4261(3813851/3813850)、4262(3815314/3815313)。release md5 复核未变。
- 2026-12-03 13:31:05 补测：slow15 敌弹延长窗口、同种子模拟 S/S2、冻结对比 v2（清树）、矩阵 r3、标题/转场截图。写 README.md、logs/summary.md、logs/summary.json、拼图 *_1280.jpg。**全部完成**；自己的进程已全部关闭（无残留）。
