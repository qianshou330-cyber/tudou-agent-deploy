# T-38 Boss / 精英怪动作（Godot 烘焙）——release_bossanim

基线：**release_gfx2hitfx**（线上 20261202-174124，index md5 a219a18fbe68c44c812ba8f5c1fb52d6）→ 输出 **release_bossanim_live/**。旧的 release_bossanim/（基于 merge1）保留不动。**未部署。**

重放：`python3 tools/apply_bossanim.py --src release_gfx2hitfx --out release_bossanim_live`

## md5
| 文件 | md5 |
|---|---|
| release_bossanim/index.html | c1232581ce51e1ad4f4135bac4093892 |
| tools/apply_bossanim.py | f12400941c5e1716e816892e9e5b87d4 |
| tools/bossanim_src/bossanim.js | d254b2d475ecf1946a7916770609719c |
| bossanim_build/video/bossanim_compare.mp4（7.0MB，29s） | e8c1127cc094c0b050ac220005f5f1d2 |

重放：`python3 tools/apply_bossanim.py`（默认 --src release_merge1，9 个锚点各须命中 1 次，否则报错退出；禁止写入 release_godotfx*/charanim*/animfw/merge1/vfx2fix）。素材 2.7MB 复制到 release_bossanim/bossanim/。

## 本批范围（盘点见 notes/INVENTORY.md）
- boss_mid 机械屠夫霸主（第 10 波，所有人遇到的第一个 Boss；扇形弹代码与 boss/boss_final 共用，下一批可直接推）
- inferno 熔岩精英（唯一有远程技能的精英）
- 下一批：boss_final → boss；bruiser 无技能不需要前摇

## 演出
- 出场：落点地面红圈逐渐收紧 + 阴影 → 从天而降（下落 2 帧）→ 落地压扁回弹 8 帧 + 尘土 → 怒吼 10 帧（仅「特效：高」）
- 蓄力：按冷却进度 12 帧——身体压低前倾、发抖，橙色发光+描边光圈，胸口能量球汇聚
- 前摇：地上画出真实的弹道通道（boss_mid 按难度 7/9/11 条，0.26rad 间隔；inferno 3 条 ±0.28），由空到满填充；Boss 0.70s、熔岩 0.60s，**结束帧就是原来开火的那一帧**
- 开火：6 帧释放（闪光+冲击环）
- 不改任何数值、冷却、发射时机、判定；快照字段不变

## 画质 / 回退
- 特效高：2x 图集 + 怒吼；特效低：1x 图集、不放怒吼；地面通道两档都画
- ?bossanim=0 或 ?vfx=0 关闭；素材加载失败自动回原版画法
- 旧的房主端虚线三角对已接管的两种怪关闭，其他怪保持原样

## 自测（无头 Chrome，DPR2）
见下方「结果」，原始数据在 logs/。

## 性能排查（高档 2x）
| 步骤 | 现象 / 对照 | 结论与改法 |
|---|---|---|
| 1 | worst4 render：base 2ms、balow 2ms、ba(2x) 31–36ms；baoff 1.9、ba1x 2.8 | 只有 2x 图集出问题 |
| 2 | 受击闪白每次都走临时画布（还在 Boss 432 / 熔岩 296 两种尺寸间来回重建） | 按（帧,颜色）LRU 缓存着色（1x 分辨率，≤64 张）。复测仍 22–35ms → 不是主因 |
| 3 | ba(切帧) 2.6ms vs banoslice 29.0ms | **根因：每次从 2x 大图集（最大 1776×1296）里取一小块画**。改成加载后切成单帧 ImageBitmap |
| 4 | render 恢复 2–3ms，但 fps 仍低约 5；nolanes ≈ base、nobody ≈ ba | 地面通道填充量：熔岩目标不在射程时一直停在蓄力帧+通道；每条通道两层整条贴图 |
| 5 | | 熔岩只在目标进射程+40 时才蓄力/画通道（也避免“画了不打”）；通道每帧只画镜头内、最多 3 组（Boss 优先）；每像素一层（已填 fill / 未填 line）；裁掉贴图上下透明边 |
| 6 | 高档仍偶发长帧 | 熔岩 2x 帧切时缩到 200px（屏幕上约 186 设备像素） |
