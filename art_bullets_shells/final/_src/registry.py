import sprites as S
# id, 中文名, 分组, 构造, 旧抓图键(old_cap pos 名), 旧资源/绘制, 旧游戏内尺寸文字, 用途
R = [
 dict(id='bullet_smg', cn='冲锋枪 · 曳光弹', grp='玩家', fn=lambda t3=False: S.smg(t3), t3=True, old='smg', old_res='bullet_pellet（64² webp，按 r×3.4 画成 15.3 px 方框）', old_size='15.3×15.3 方框，可见椭圆约 12×6', use='SMG 子弹（T1/T2；T3 用 _t3）', wcolor='#fbbf24'),
 dict(id='bullet_pistol', cn='左轮手枪 · 穿透弹', grp='玩家', fn=lambda t3=False: S.pistol(t3), t3=True, old='pistol', old_res='bullet_pellet（与 SMG 同一张）', old_size='15.3×15.3 方框，可见约 12×6', use='左轮子弹（穿透 1）', wcolor='#60a5fa'),
 dict(id='bullet_shotgun', cn='霰弹枪 · 弹丸', grp='玩家', fn=lambda t3=False: S.shotgun(t3), t3=True, old='shotgun', old_res='bullet_pellet（同一张）', old_size='15.3×15.3 方框，可见约 12×6', use='霰弹 5 连发，每发一颗', wcolor='#fb923c'),
 dict(id='bullet_rocket', cn='火箭筒 · 火箭弹', grp='玩家', fn=lambda t3=False: S.rocket(t3), t3=True, old='rocket', old_res='bullet_pellet（同一张，火箭没有专属图）', old_size='15.3×15.3 方框，可见约 12×6', use='火箭筒（命中爆炸溅射）', wcolor='#fb923c'),
 dict(id='bullet_watch', cn='麻醉手表 · 麻醉针', grp='玩家', fn=lambda t3=False: S.watch(t3), t3=True, old='watch', old_res='bullet_pellet（同一张）', old_size='15.3×15.3 方框，可见约 12×6', use='麻醉手表（命中减速 50%）', wcolor='#38bdf8'),
 dict(id='bullet_laser', cn='激光枪 · 激光束', grp='玩家', fn=None, t3=False, old='laser', old_res='代码画线（黑 10 / 彩 6.5 / 白 2.5）+ bullet_energy 16 px', old_size='约 40×10（线 −20→+10 含圆头）', use='激光枪（颜色随等级：银/蓝/金）', wcolor='#38bdf8'),
 dict(id='bullet_turret', cn='炮台弹（绿）/ 过载弹（青）', grp='玩家', fn=lambda t3=False: S.turret(False), t3=False, old='turret', old_res='bullet_pellet（r=5 → 17 px）', old_size='17×17 方框，可见约 13×7', use='工程师炮台弹；青色=炮台过载齐射', wcolor='#34d399'),
 dict(id='ebullet_spitter', cn='吐酸怪 · 酸液弹', grp='敌人', fn=lambda t3=False: S.spitter(), t3=False, old='spitter', old_res='代码画圆 r+1=7，粗描边 2.6', old_size='直径约 16.6', use='spitter（速度 235，r=6）', wcolor='#f43f5e'),
 dict(id='ebullet_sniper', cn='狙击怪 · 狙击矛', grp='敌人', fn=lambda t3=False: S.sniper(), t3=False, old='sniper', old_res='代码画圆（与酸液弹同款）', old_size='直径约 16.6', use='sniper（速度 420，r=6，需按飞行方向旋转）', wcolor='#a855f7'),
 dict(id='ebullet_inferno', cn='炼狱怪 · 火球', grp='敌人', fn=lambda t3=False: S.inferno(), t3=False, old='inferno', old_res='代码画圆 r+1=8.5', old_size='直径约 19.6', use='inferno（3 连扇形，速度 265，r=7.5）', wcolor='#e11d48'),
 dict(id='ebullet_boss', cn='Boss · 荆棘魔球', grp='Boss', fn=lambda t3=False: S.boss(), t3=False, old='boss', old_res='代码画圆 r+1=8', old_size='直径约 18.6', use='boss / boss_mid 扇形弹（速度 240，r=7）', wcolor='#c026d3'),
 dict(id='ebullet_boss_final', cn='终极母皇 · 虚空弹', grp='Boss', fn=lambda t3=False: S.boss_final(), t3=False, old='boss_final', old_res='代码画圆 r+1=8.5', old_size='直径约 19.6', use='boss_final 12 向环形弹（速度 235，r=7.5）', wcolor='#8b5cf6'),
 dict(id='shell_smg', cn='弹壳 · 冲锋枪', grp='弹壳', fn=lambda t3=False: S.shell_smg(), t3=False, old=None, old_res='VFX1 预渲染 SPR.smg（代码 roundRect）；兜底 bullet_shell', old_size='7×3 + 描边 ≈ 9×5', use='SMG 抛壳（小而细长，落地后淡出）', wcolor='#fbbf24'),
 dict(id='shell_pistol', cn='弹壳 · 左轮', grp='弹壳', fn=lambda t3=False: S.shell_pistol(), t3=False, old=None, old_res='VFX1 预渲染 SPR.pistol', old_size='8.5×3.4 + 描边 ≈ 10.5×5.4', use='左轮抛壳（一次倒 6 个）', wcolor='#fb9a17'),
 dict(id='shell_shotgun', cn='弹壳 · 霰弹', grp='弹壳', fn=lambda t3=False: S.shell_shotgun(), t3=False, old=None, old_res='VFX1 预渲染 SPR.shotgun', old_size='10×4.6 + 描边 ≈ 12×6.6', use='霰弹抛壳（粗短红壳，黄铜底）', wcolor='#ef4444'),
]
