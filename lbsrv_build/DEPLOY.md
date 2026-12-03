# 城市排行榜后端部署说明

程序不登录自有服务器、不读部署密钥、不部署前端。下列由**德邦总管**在征得用户同意后执行。

仓库里没有服务器地址、没有密钥。路径和端口按现有机器改，不要把公网 IP 写回仓库或聊天。

## 合并顺序与产物

```
release_sfx2          md5 8c852f157f9717388a1283c0ff1baf1c   （线上音效第二版）
  + retention_art  →  release_ra_sfx2     378403800ebd05c0332e1ce0bb052a44
  + tutlb          →  release_tutlb       a2fbd3e3306cde28e10ff4b1384a5d20  （已于 02:17 上线）
  + apply_lbsrv.py →  lbsrv_build/pre_vfx e65075ab66511fbebc125d27cfec32a6
  + apply_merge_vfx1.py（重放程序2 的 vfx1 锚点，不改他的脚本）
                   →  release_lbsrv       a46b282bd57f8d2056f9d09be1644e71
```

**vfx1 已合入。** skills-fx-ingame.js 的 md5 应与定稿 `b147606cfd2c926d97158c855401aacc` 相同。

重放：

```
cd /workspace/share/uploaded_game
python3 tools/apply_lbsrv.py --base release_tutlb --out lbsrv_build/pre_vfx
python3 tools/apply_merge_vfx1.py --src lbsrv_build/pre_vfx --out release_lbsrv
```

`--help` 不会构建。

## 后端（Python 3 标准库，零额外依赖）

文件在 `lbsrv_build/server/`：

| 文件 | 作用 |
|---|---|
| `lb_server.py` | API + 可选静态站 |
| `cities.json` | 手选城市名单（地级及以上公开名称，无分数） |
| `lb.env.example` | 环境变量模板，复制到 `/etc/tudou-lbsrv.env` |
| `tudou-lbsrv.service` | systemd，`Restart=always` |
| `nginx-lbsrv.conf.example` | 同源 `/api/lb/` 反代片段 |
| `backup.sh` + `cron.example` | 每日 WAL checkpoint 后复制，默认保留 14 天 |

依赖：**仅 Python 3 + 标准库 sqlite3 / http.server**。无需 pip、无需 Node、不用 Cloudflare、不用 R2。

建议步骤（路径按现有习惯调整）：

1. 建系统用户和目录，把 `lb_server.py`、`cities.json`、`backup.sh` 放到例如 `/opt/tudou-lbsrv/`。
2. 复制 `lb.env.example` 为 `/etc/tudou-lbsrv.env`，填写 `LB_SECRET`（长随机串）、`LB_DB`、`LB_PORT`。`LB_ALLOW_TEST=0`。不要把该文件提交回仓库。
3. 安装 `tudou-lbsrv.service`，`systemctl enable --now tudou-lbsrv`。
4. 在**现有** web 反代里加上 `/api/lb/` 到本机端口（见 nginx 示例）。现有站点怎么托管前端、证书和根路径：**待德邦总管按现有配置填**，此处不臆造。
5. 前端发布 `release_lbsrv/`（仍由德邦总管部署，程序不发布）。
6. 加上每日备份 cron。
7. 若要用 IP 粗略推断城市：自行取得符合许可证的离线库，填 `LB_GEO_DB`。**本仓库不带 IP 库**（GeoLite2 / IP2Location LITE 等不可随意再分发）。未配置时接口返回「请手动选择」，不会编造定位。

## 重启后如何确认数据还在

```
# 服务起来
systemctl status tudou-lbsrv
# 健康检查（把端口换成配置值）
curl -sS http://127.0.0.1:PORT/api/lb/health
# 应返回 {"ok": true, "week": "...", "runs": N}，N 与重启前一致。
```

备份恢复：停服务，把某个 `leaderboard-YYYYMMDD.db` 复制回 `LB_DB` 路径，再启动，再打 health 看 `runs`。

## 接口摘要

- `GET /api/lb/health`
- `GET /api/lb/cities?q=`
- `GET /api/lb/suggest-city`（无离线库时 `available: false`）
- `GET /api/lb/profile?playerId=`
- `POST /api/lb/consent` `{playerId, consent, later}`
- `POST /api/lb/city` `{playerId, cityId}`
- `GET /api/lb/board?playerId=&week=&tab=`
- `GET /api/lb/week-settle?playerId=`
- `POST /api/lb/run` 只接受 `mode=solo|coop_host`；服务端按波次/击杀/难度/人数重算分数；`runId` 去重。

防刷：分数区间、最短时长、击杀上限、每周 300000 上限、45 秒间隔、每小时 8 / 每天 30、IP 与网段哈希后的 10 分钟限频。原始 IP 不入库、不写日志。

## 不要做的事

- 不要把服务器 IP、密钥、密码写进仓库、日志、群或工单。
- 不要开通 Cloudflare D1/KV/R2。
- 程序和程序2 都不部署。
