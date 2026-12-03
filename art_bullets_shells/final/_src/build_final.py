import os, json, shutil
import numpy as np
from PIL import Image
import sprites as S
OUT = '..'
L = []   # (name, Art, group, cn, old, use)
def add(name, art, grp, cn, old, use, anchor_dx=0.0, **kw):
    L.append(dict(name=name, art=art, grp=grp, cn=cn, old=old, use=use, adx=anchor_dx, **kw))
W = [('smg', '冲锋枪·曳光弹', 'SMG 子弹', S.smg), ('pistol', '左轮·穿透弹', '左轮子弹（穿透1）', S.pistol),
     ('shotgun', '霰弹·弹丸', '霰弹 5 连发每发一颗', S.shotgun), ('watch', '麻醉手表·麻醉针', '麻醉手表（命中减速）', S.watch)]
for w, cn, use, fn in W:
    add(f'bullet_{w}', fn(False), '玩家', cn, 'bullet_pellet（T1/T2）', use + '，T1/T2', t3_of=f'bullet_{w}_t3')
    add(f'bullet_{w}_t3', fn(True), '玩家', cn + ' · T3', 'bullet_heavy（T3）', use + '，T3（tier≥3）', is_t3=True)
for t3 in (False, True):
    for fr in (1, 2):
        nm = 'bullet_rocket' + ('_t3' if t3 else '') + f'_f{fr}'
        add(nm, S.rocket(t3, fr), '玩家', '火箭筒·火箭弹' + (' · T3' if t3 else '') + f' · 尾焰帧{fr}', 'bullet_heavy（T3）' if t3 else 'bullet_pellet（T1/T2）',
            '火箭筒' + ('，T3' if t3 else '，T1/T2') + '；与另一帧交替播放', is_t3=t3, frame=fr)
for t, nm in ((1, '银'), (2, '蓝'), (3, '金')):
    add(f'bullet_laser_t{t}', S.laser(t), '玩家', f'激光束 · {nm}（等级 {t}）', '代码画线 + bullet_energy', '激光枪；颜色=武器等级 1/2/≥3', anchor_dx=5.0)
add('bullet_turret', S.turret(False), '玩家', '炮台弹（绿）', 'bullet_pellet（r=5）', '工程师炮台（cb1Turret，颜色 #34d399）')
add('bullet_turret_cyan', S.turret(True), '玩家', '炮台过载弹（青）', 'bullet_pellet（r=5）', '炮台过载齐射（cb1Turret，颜色 #22d3ee）')
add('ebullet_spitter', S.spitter(), '敌人', '吐酸怪·酸液弹', '红圆（代码，#f43f5e）', 'spitter，r=6，速度 235')
add('ebullet_sniper', S.sniper(), '敌人', '狙击怪·狙击矛', '红圆（代码）', 'sniper，r=6，速度 420；需按飞行方向旋转', rotate=True)
add('ebullet_inferno', S.inferno(), '敌人', '炼狱怪·火球', '红圆（代码）', 'inferno，3 连扇形，r=7.5，速度 265')
add('ebullet_boss', S.boss(), 'Boss', 'Boss·荆棘魔球（刺已收短）', '红圆（代码）', 'boss / boss_mid 扇形弹，r=7，速度 240')
add('ebullet_boss_final', S.boss_final(), 'Boss', '终极母皇·虚空弹', '红圆（代码）', 'boss_final 12 向环形弹，r=7.5，速度 235')
add('shell_smg', S.shell_smg(), '弹壳', '弹壳·冲锋枪', 'VFX1 SPR.smg（代码预渲染）/ bullet_shell', 'SMG 抛壳', shell=True)
add('shell_pistol', S.shell_pistol(), '弹壳', '弹壳·左轮', 'VFX1 SPR.pistol / bullet_shell', '左轮抛壳（一次倒 6 个）', shell=True)
add('shell_shotgun', S.shell_shotgun(), '弹壳', '弹壳·霰弹', 'VFX1 SPR.shotgun / bullet_shell', '霰弹抛壳', shell=True)
meta = {}
for it in L:
    a = it['art']; n = it['name']
    im1 = a.out(1); im2 = a.out(2)
    assert im2.shape[0] == 2 * im1.shape[0] and im2.shape[1] == 2 * im1.shape[1]
    Image.fromarray(im1).save(f'{OUT}/{n}.png'); Image.fromarray(im2).save(f'{OUT}/{n}@2x.png')
    cw, ch = a.cw, a.ch; ax = cw / 2 + it['adx']; ay = ch / 2
    m = dict(file=f'{n}.png', file2x=f'{n}@2x.png', group=it['grp'], cn=it['cn'], old=it['old'], use=it['use'],
             canvas_1x=[cw, ch], canvas_2x=[cw * 2, ch * 2], visible_1x=list(a.bounds()),
             anchor_px_1x=[ax, ay], anchor_px_2x=[ax * 2, ay * 2], anchor_norm=[round(ax / cw, 5), 0.5],
             display_css_px=[cw, ch])
    for k in ('t3_of', 'is_t3', 'frame', 'rotate', 'shell'):
        if k in it: m[k] = it[k]
    meta[n] = m
json.dump(meta, open(f'{OUT}/sprites.json', 'w'), ensure_ascii=False, indent=1)
print(len(meta), 'sprites')
