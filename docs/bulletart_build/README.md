# 子弹 / 弹壳新切图接入 release_bulletart

日期：2026-12-03（北京时间）。未部署，未交程序2，未 SSH，未 git push，未读 /home/box/secrets。

## md5
| 文件 | md5 |
|---|---|
| release_bulletart/index.html | `bc31126453efc87d8ce6464d17e377c0` |
| tools/apply_bulletart_on_titlefx2.py | `1330ab1a9abd0cac198a655cb5eeede9` |
| tools/bulletart_src/bulletart.js（脚本锁定 SRC_MD5） | `8d04358f82a0c2cce6b7719440c60568` |
| 素材整组（50 张 PNG，脚本锁定 ASSET_SET_MD5） | `4813d505c17ccc8cf06fe18fb8c58a8f` |
| 基线 release_animfw4e_titlefx2/index.html（未改） | `3f05d9cca10267349236b0c2c571cc22` |

其它未动：release_animfw4e bb276bb7、release_bossanim_live 85088e2b、release_lbsrv a46b282b。

## 构建
```
cd /workspace/share/uploaded_game && python3 tools/apply_bulletart_on_titlefx2.py --base release_animfw4e_titlefx2 --out release_bulletart
```
- 基线只认 3f05d9cc（喂 bb276bb7 被拒，见 logs/build_replay.txt）；基线已有 BULLETART 也拒绝；`--help` 不构建；`--out` 已存在拒绝。
- 素材核对：sprites.json 25 项，逐张读 PNG 头：@1x = canvas_1x，@2x 严格 2 倍；除激光外锚点都是画布中心；激光必须是 48×20 @ (29,10)。不符就退出。
- 重放：构建到 /tmp 与 release_bulletart `diff -r` 完全一致（REPLAY_IDENTICAL）。
- 产物 = 基线原样复制 + `art/bullets/`（50 张 PNG）+ 改过的 index.html。`diff -rq` 只差 index.html 和 art/（logs/dir_diff.txt）。

## 改动点（锚点 B1–B19，各命中 1 次；完整 diff：logs/index.diff）
| 锚点 | 内容 |
|---|---|
| B1 | VFX1 之前插入 `BULLETART` 模块（主闭包内）：尺寸 / 锚点表由 sprites.json 生成；懒加载；DPR≥1.5 用 `%402x`，失败退 @1x，再失败标坏 → 调用处回退旧画法；`?bulletart=0` 关闭；`window.__bulletart` 调试 |
| B2 | `SHELL_DIM` 三款改 [16,10]；另存 `SHELL_DIM_SPR`（旧尺寸）给“图没好时回退旧 SPR”用 |
| B3/B4 | VFX1 `_drawShell`：先用 `shell_<kind>`（画 -10,-7,20,14），没好回退 `SPR[kind]` + 旧尺寸 |
| B5 | fireWeapon 子弹加 `wid: def.id` |
| B6–B10 | 敌弹加 `ek`：spitter / sniper / inferno / boss_final（12 向环）/ boss（boss、boss_mid、母皇的扇形） |
| B11 | 激光：`bullet_laser_t1/t2/t3`（等级 1/2/≥3），按锚点 (29,10) 画 = 居中再左移 5px；没好回退原画线 + bullet_energy |
| B12 | 其它玩家弹 / 炮台弹：`pKey(hostWid(b), tier, t)`；T2/T3 拖尾代码在前面保留不动；没好回退 drawHandSprite → 椭圆 |
| B13 | 敌弹：按 `ek` 选图，只有 sniper `rotate(atan2(vy,vx))` |
| B14 | VFX 关闭时 `game.shells` 兜底先画 `shell_pistol` |
| B15–B17 | 客机：同一套图；`BULLETART.prep(sn)` 给老房主快照估朝向 |
| B18 | 快照 `sn.b` = `[x,y,color,r,tier, wid, ang]`（前 5 项不变）；炮台弹 wid='turret' / 'turret2'，未知 0 |
| B19 | 快照 `sn.eb` = `[x,y,r, ek]`，狙击 `[x,y,r,'sniper', ang]` |

选图规则：tier≥3 用 `_t3`；火箭 `bullet_rocket(_t3)_f{floor(t*12)%2+1}`（t = render 里的 game.animTime）；炮台按 cb1Turret + 颜色（#22d3ee → cyan，其余绿）。判定半径、伤害、速度、Math.random 消耗都不变；sfx/bgm/vfx_smoke/蛮牛、window.onload 主循环、REV、ANIMFW、TITLEFX 都没碰。

老房主回退（快照没有新字段）：
- 玩家弹：r=6 → 激光（按 tier 选色）；颜色 #fbbf24 smg、#60a5fa pistol、#fb923c 霰弹（火箭同色同半径，只能当霰弹画）、#38bdf8 watch、#34d399 / #22d3ee 炮台。朝向用上一帧快照里同色最近的子弹估，估不出就朝右。
- 敌弹：只有半径（快照没速度）：≤6 吐酸（狙击也按它画、不转）、7 Boss 扇形、7.5 炼狱火球（母皇环也按它画）。

## 体积
- index.html：3,826,443 → 3,834,688 B（+8,245 B）。
- 新增素材 art/bullets/ 50 张共 88,388 B（@1x 25,139 / @2x 63,249）。首包不含任何子弹图：标题页请求 0 张；进局后只取实际要画的那几张（例：只用冲锋枪 @2x 一张 1,328 B；全部 22 种子弹 @2x 共 61,120 B）。
- 联机快照：同一橱窗（15 颗玩家弹 + 6 颗敌弹）下单包均值 新房主 1,300–1,330 B，老房主 1,080 B（约 +250 B/包，25 Hz 时约 +6 KB/s/客机）。满载 48+36 颗时的增量按字段长度估算约 +1 KB/包，未实测（未核实）。

## 测试（4257，别名 site/ba → release_bulletart；/tmp/potato_browser.lock；headless Chrome --no-sandbox --disable-dev-shm-usage --use-gl=swiftshader）
| 项 | 结果 | 日志 |
|---|---|---|
| (a) regress（regress_copy4t2 副本，ROOT=/ba） | **fails=0，96 OK**（与 4t2 相同 96 项） | logs/regress_ba.txt |
| (b) 单人各武器 T1/T3 自然开火 + 橱窗 | 22 种子弹 drawImage 参数都 = (−ax, −ay, w@1x, h@1x)；m390 DPR2 全部 @2x（naturalWidth = 2×），d1280 DPR1 全部 @1x；激光 dx = −29（居中 −24 再左移 5）；火箭 25 次换帧平均 83.3 ms（12 fps）；pistol/smg/shotgun/rocket/laser/watch × T1/T3 都只画对应 key，T3 用 _t3、激光 t1/t3；炮台绿 bullet_turret、冲刺齐射青 bullet_turret_cyan | logs/sp_ba.txt / sp_ba.json |
| (c) 敌弹自然发射 | spitter 6 / sniper 6 / inferno 7.5 / boss 7 / boss_final 7.5 都带 ek，半径不变；sniper 画时旋转 = 速度角（2.09），其它敌弹旋转恒 0 | 同上 |
| (d) 弹壳 | VFX 开：smg/pistol/shotgun 各画 shell_smg/pistol/shotgun，参数 (−10,−7,20,14)；`?vfx=0`：三把枪都走 game.shells 兜底画 shell_pistol (−10,−7,20,14)（pistol 用例有 25 次 smg 残壳是开局自带冲锋枪的壳在淡出） | 同上 |
| 加载失败 | 拦掉 art/bullets/**：新图 0 次，全部走旧画法，pageerror 0（44 条 console 是被拦请求的 ERR_FAILED，预期） | 同上 |
| `?bulletart=0` | 子弹图请求 0 | 同上 |
| (e) 联机 S1 新房主+新客机 | 客机画出全部 22 种子弹图，参数正确、全 @2x；朝向按 b[6]（T3 0.5 / T1 0 / 狙击 0 和 0.6 / Boss 0）；实战开火客机子弹朝向约 −2.5 rad | logs/coop_ba.txt / coop_ba.json |
| (e) S2 老房主 a4t2 + 新客机 | 快照 b 5 项、eb 3 项；客机按回退画 16 种（不出现火箭 / 狙击 / 母皇图，原因见上）；实战开火朝向靠上一帧估出约 −2.6 rad；0 报错 | 同上 |
| (e) S3 新房主 + 老客机 a4t2 | 老客机收到 7 项 b 照常 playing，0 报错 | 同上 |
| (f) JS 错误 | 所有页面 pageerror 0、console.error 0（除上面故意拦截那组） | 各 json |
| (g) 404 | 0 个 ≥400 响应 | 各 json |

after 检查：site/after → release_lbsrv；4257 / 4258 的 /after/ 都是 a46b282b。别名 ba 留在预览站点目录。

## 截图（shots/）
- cmp_showcase_before_after.png：同一橱窗 a4t2（旧）vs bulletart（新），洋红短线 = 子弹坐标（看激光左移 5px）
- showcase_ba_m390_zoom.png：22 种子弹 / 敌弹一屏（含狙击 0 与 0.6 rad）
- cmp_natural_fire.png：自然开火 pistol/rocket/laser T1·T3 + 炮台青
- nat_enemies.png：敌弹自然发射（boss 扇形、母皇 12 环、炼狱、吐酸、狙击）
- cmp_shells.png：三款弹壳 + ?vfx=0 兜底
- coop_S1_guest.png / coop_S2_oldhost_guest.png：客机画面（新房主 / 老房主）
- showcase_ba_blocked_zoom.png：图片加载失败时回退旧画法

## 发现的问题 / 需美术或德邦拍板
1. **客机朝向（需求外加了字段）**：新切图朝右、细长，客机快照原来没有速度，不给朝向客机上全都朝右。所以 sn.b 末尾在武器 id 后又加了 `[6]` 朝向，狙击矛 sn.eb 加 `[4]` 朝向。需求只写了“加武器 id / 种类”，请确认可以。
2. **老房主回退有三处分不出来**：火箭和霰弹同色同半径 → 都画霰弹弹丸；狙击和吐酸都是 r=6，快照没速度 → 都画吐酸弹、不转；母皇环和炼狱都是 r=7.5 → 都画炼狱火球。MANIFEST 说“按半径+速度”，客机拿不到速度。老房主只在新旧版本混着用时出现。
3. **快照变大**：约 +250 B/包（橱窗），满载约 +1 KB/包（估算，未核实）。原注释写的目标是“单包 <1KB”，这个快照现在已经超过了。要压缩可以改成数字武器码或少一位小数，没改。
4. **首次出现会闪一下**：懒加载，每种图第一次出现那一两帧还是旧画法，图到了再换（本地看不出；弱网未测）。
5. 切图本身没发现问题：尺寸、2 倍、锚点、激光 (29,10) 都和 sprites.json / MANIFEST 一致。

## 未核实
- 真机、微信内置浏览器没测（只测了 headless Chrome m390 DPR2 和 1280 DPR1）。
- 弱网（1.5M/12M 限速）首帧闪图没测；满载快照字节数没实测。
- 没跑 40 局平衡、循环赛、selftest 全套；这次没跑 rt4e 骨骼帧组（这次没动 ANIMFW）。
