# 土豆特工 · 自有服务器部署（内部说明）

> 状态（2026-12-01 12:27 北京时间）：**未部署**。部署包和脚本都已备好，并在盒子上本地验收通过。服务器 SSH 登录被拒（root 用密码登录 2 次失败，rot 1 次失败），等主人确认正确的密码或登录方式后再执行。
> 本文件不含任何密码。登录信息只放在 `/home/box/secrets/deploy_server.env`（权限 600）。专用私钥计划放在 `/home/box/secrets/deploy_server_key`（600），bootstrap 时生成。

## 架构
- **静态站**：`release_shop/`（index.html md5 `9ff8adbfb239248df298c85f9831be29`，约 7MB，不含 `_merge/`、`shots/`、`preview.html`、`*.md`）。由 nginx 托管。
- **联机服务**：游戏是房主权威，服务器只负责转发消息。原来跑在 Cloudflare Durable Object 上（`relay/room.js`），这里改写成 Node 版 `relay-node/server.js`（依赖 `ws`），协议和原来一致：`/ws?room=NNNN&role=host|guest`，包括 `_sys` 的 created、joined、peer-join、peer-leave、promoted、host_migrated、error 事件，以及 `_ping/_pong`、`_data`、`_resign`、`_kick`，每房最多 4 人，房主离开时自动移交。另有 `/region`（固定返回 `apac`，标签「自有服务器」）和 `/healthz`。
- nginx 把 `/ws` 和 `/region` 反代到 `127.0.0.1:8787`。WebSocket 升级头已配置，超时设为 1 小时。
- 客户端按页面协议自动选 `ws://` 或 `wss://`，所以纯 HTTP 下也能联机。

## 服务器上的布局（install/release 后）
| 路径 / 名称 | 作用 |
|---|---|
| `/srv/potato/releases/<时间戳>/` | 每次发布的静态文件，里面的 `.md5` 记录 index.html 的 md5 |
| `/srv/potato/current` → 当前版本 | nginx 的 root |
| `/srv/potato/previous` → 上一版本 | 用于回滚 |
| `/srv/potato/relay/` | server.js、package.json、node_modules |
| `/etc/systemd/system/potato-relay.service` | 联机服务，以 `potato` 系统用户运行，只监听 127.0.0.1:8787 |
| `/etc/nginx/sites-available/potato`（链接到 sites-enabled） | 站点配置，默认监听 80；80 被占用时用 `LISTEN=8080` |

不会修改服务器的密码和 sshd 配置，也不会动已有站点。如果已有 default 站点占用 80，就改用其他端口。

## 操作（都在盒子上，进入 `server_deploy/` 目录执行）
```bash
./deploy.sh bootstrap   # 首次：用 env 里的密码登录一次，生成 ed25519 密钥并加入 authorized_keys
./deploy.sh probe       # 只读查看：系统、内存、磁盘、端口、服务、防火墙
./deploy.sh install     # 首次：安装 nginx/nodejs，部署联机服务和站点（端口冲突时：LISTEN=8080 ./deploy.sh install）
./deploy.sh release     # 发布 release_shop（换版本：SRC=/path/to/site ./deploy.sh release）
./deploy.sh rollback    # current 和 previous 互换
python3 verify_server.py http://<服务器>[:端口] /workspace/share/uploaded_game/server_deploy/shots 2   # 验收
```
停服（在服务器上执行）：`systemctl stop potato-relay; rm /etc/nginx/sites-enabled/potato; systemctl reload nginx`。
恢复：重新建立 sites-enabled 链接，`systemctl start potato-relay`，然后 reload nginx。
查看日志：`journalctl -u potato-relay -f`。

## 验收方法（verify_server.py）
脚本不开调试加速，只读取 `window.__dbg` 的状态，不修改游戏。
- 390×844 竖屏手机视口：开屏 → 首页 → 开始 → 正常游玩，打到第 2 波（中间进一次商店）。
- 2 人联机：一边建房，一边输入房号加入，开局后采样 6 次位置，确认双方波次一致。
- 统计 console error、pageerror 和 HTTP 4xx/5xx 的数量，结果写到 `shots/report.json`。

**盒子本地验收结果**（nginx + Node 中继，配置与服务器相同，地址 http://127.0.0.1:8090）：单人打到第 2 波；联机房间 3443 建房和加入都成功，双方都在第 1 波，位置一致；solo、host、guest 三个页面报错均为 0，坏响应均为 0。截图在 `shots/local_box_test/`。这还**不是**服务器上的验收。

## 已知风险
- 纯 HTTP：游戏本身没用到需要安全上下文的 API（WebSocket 走 ws:// 没问题）。不过部分浏览器会在地址栏显示「不安全」。微信内置浏览器打开裸 IP 的 HTTP 链接可能会弹拦截提示（推断）。另外，如果以后从 HTTPS 页面嵌入本站，会被当作混合内容拦截。
- 房间都在内存里，重启联机服务后进行中的房间会断开。
- 服务器在国内的话，可能要求 ICP 备案才能长期用 80 端口对外提供服务（推断）。
