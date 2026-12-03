# release_lbsrv：排行榜后台 + 联机教学补齐 + vfx1

程序，北京时间 2026-12-02。**没有部署**，没登录自有服务器，没读 `/home/box/secrets/deploy_server_key`，没用 Cloudflare。

## 结论

**vfx1 已合入。**

最终前端：`release_lbsrv/index.html` md5 **`a46b282bd57f8d2056f9d09be1644e71`**。  
`anim_upgrade/skills-fx-ingame.js` md5 **`b147606cfd2c926d97158c855401aacc`**（与程序2 定稿 `release_vfx1` 相同）。

## 合并顺序（可重放）

```
release_sfx2           8c852f157f9717388a1283c0ff1baf1c   已上线音效第二版
  + retention_art  →   release_ra_sfx2      378403800ebd05c0332e1ce0bb052a44
  + tutlb          →   release_tutlb        a2fbd3e3306cde28e10ff4b1384a5d20   02:17 已上线
  + apply_lbsrv.py →   lbsrv_build/pre_vfx  e65075ab66511fbebc125d27cfec32a6
  + apply_merge_vfx1.py（重放 vfx1 相对 sfx2 的 10 个锚点，OWN_CYL=false）
                   →   release_lbsrv        a46b282bd57f8d2056f9d09be1644e71
```

重放命令（`--help` 不会构建）：

```
cd /workspace/share/uploaded_game
python3 tools/apply_lbsrv.py --base release_tutlb --out lbsrv_build/pre_vfx
python3 tools/apply_merge_vfx1.py --src lbsrv_build/pre_vfx --out release_lbsrv
```

没有改程序2 的 `tools/apply_vfx1.py`、`release_vfx1/`、`gaps/vfx1/`。他的脚本 `--out` 只允许 vfx1 目录，且 BASES 目前只有 sfx1/sfx2，所以另写了 `tools/apply_merge_vfx1.py`（副本在 `lbsrv_build/tools/`）。选择「把 vfx1 锚点重放到 tutlb/lbsrv 链上」更干净：vfx1 定稿没有帽子和教学层，反过来重放 tutlb+lbsrv+RETART 会丢美术。

## 给程序2 的 BASES 建议（只告知，不改他的脚本）

若他以后要把 `apply_vfx1.py` 直接打在中间产物上，可把下列 md5 加进 BASES（OWN_CYL=false，均在 sfx2 线上）：

- `release_ra_sfx2` `378403800ebd05c0332e1ce0bb052a44`
- `release_tutlb` `a2fbd3e3306cde28e10ff4b1384a5d20`
- `lbsrv_build/pre_vfx` `e65075ab66511fbebc125d27cfec32a6`

**不要**把最终 `release_lbsrv` `a46b282bd57f8d2056f9d09be1644e71` 当作 `--src`：里面已经有 `[VFX1]`，再打会报错。

## 在 vfx1 定稿 c4316eb21063b70c3b254b7dc0db3999 上的文本试套

已先核对文件 md5 就是 `c4316eb2…`。日志：`logs/anchor_trial_vfx1.json`。

- tutlb 的 8 个锚点：**全部恰好 1 次**。
- lbsrv 新增锚点：共用的 `char` / 快照发送 4 处恰好 1 次；替换模拟数据块、教学 hostWant、结算提交、入口降级、tutlb 独有注释等为 **0 次**（vfx1 还没有 tutlb 层，属预期）。
- pre_vfx 上 vfx1 的 10 个锚点：**全部恰好 1 次**，然后写入 release_lbsrv。

## 这一版改了什么

- 前端 `LbApi.kind = 'net'`，走同源 `/api/lb/`。去掉对外「模拟数据」。本省 / 进步页签默认关闭（`?lbbatch2=1` 才打开，方便以后接第二批）。
- 接口不可用时标题入口和弹层显示「排行榜暂不可用」，不挡开局；提交失败会写入本地队列（最多 8 条）稍后重试。客机不提交成绩。
- 联机教学：客机在已有 `type:'char'` 上附带可选 `ttNeed`。只要房间里有人需要，房主跑教学第 1 波。快照用可选字段 **`tt`**（`tu` 已被临时炮台占用）。老房主忽略未知字段；老房主不认时客机**不会**把教学标成已完成。
- 后端：`lbsrv_build/server/lb_server.py`，Python 3 标准库 + SQLite WAL。部署说明见 `DEPLOY.md`。

## vfx1 清单对照（合并版里实测）

按 `gaps/vfx1/README.md`（本批是枪口冒烟 + 抛壳；「爆破引信火星」写在他 PLAN 第 9 项，本批没有，不是没合入）：

| 项 | 结果 |
|---|---|
| `window.__vfx1` / 默认开启 | 有，`on=true` |
| 6 把枪都冒烟 | smg/pistol/shotgun/laser/rocket/watch 开火后烟 +1 或 +2（霰弹两团） |
| 冲锋枪 / 左轮 / 霰弹有壳；激光、火箭、手表不抛壳 | 能量武器壳增量 0 |
| 霰弹壳延后 0.40s | 开火时 `pending=1`，等待后落入 shells |
| 左轮第 6 发倒出 6 颗（读 `wInst.cyl`） | `st.revolverDumps=1`，等待后 shells 到 9 |
| `?vfx=0` 关闭 | `on=false`，计数为 0 |
| 390×844 与 1280 冒烟/抛壳 | 都有；0 个 JS 错误 |

## 自测

- 后端：`logs/test_api.json`，失败 0。含多客户端/并发提交、runId 去重、客机模式拒绝、波次/时长/击杀区间、45 秒间隔、每小时 8 次、IP 与新 ID 限频、周切换后上周数据仍在、周贡献上限 300000、杀进程重启后 runs 不变、备份恢复、日志不含原始 IP 和密钥。
- 前端+联机+教学+既有内容：`logs/regress_lbsrv.json`（第一次全量）+ `logs/regress_vfx1_rerun.json`（vfx 测试公式修正后复测）→ 汇总 `logs/regress_lbsrv_final.json`，**失败 0**。390×844 与 1280，0 个 JS 错误。
- 联机：双方新版老玩家不进教学；双方新版且需要教学时房主跑第 1 波、客机跟随 `tt` 且 `_sawHostTut`；**客机新版 + 房主老版（/before/ = 线上 tutlb）** 时客机 `combat` 仍为 false。
- 截图：`lbsrv_build/shots/`。

本地预览（程序端口）：4258 是 wrangler（静态 + `/ws` 房间），4257 是 `lb_server.py`（`/api/lb/` + 反代到 4258）。`lbsrv_build/_server/restart.sh`。不要杀 8788/8794/8801 和程序2 的 4261–4269。

## 推断 / 未核实

- 仓库里没有可再分发的离线 IP 库，suggest-city 返回 `available:false, reason:no_offline_ip_db`，只用手选。`LB_GEO_DB` 钩子留了，未实现。
- `cities.json` 是地级及以上公开名称的手选表，台湾仅台北占位，不是完整区划。
- 本机 wrangler 除 4258 外还会自己开本地检查器端口，这是 wrangler 的惯常行为，不是对外服务。
- 性能数字来自无 GPU 的 headless Chrome，只可相对参考。
- 现有自有服务器的 web 根路径、证书、反代细节「待德邦总管按现有配置填」，见 DEPLOY.md，此处不臆造。

## 文件

- 前端脚本：`tools/apply_lbsrv.py`、`tools/apply_merge_vfx1.py`（`lbsrv_build/tools/` 下有副本）
- 后端：`lbsrv_build/server/`（`lb_server.py`、`cities.json`、`lb.env.example`、`tudou-lbsrv.service`、`nginx-lbsrv.conf.example`、`backup.sh`、`cron.example`）
- 部署说明：`lbsrv_build/DEPLOY.md`
