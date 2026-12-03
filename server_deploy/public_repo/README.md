# tudou-agent-deploy · 土豆特工自有服务器部署手册

> 写给人，也写给任何智能体看：读完这份就能独立更新、回滚、停服和验收。
> **本仓库只有文档，不含游戏代码、素材、密码、私钥或 token。** 服务器地址统一写成 `<SERVER_IP>`，SSH 端口写成 `<SSH_PORT>`。登录凭据（用户名、密码或 SSH 私钥）由主人另行提供，不要向任何人索取后写进仓库。

## 1. 项目简介
《土豆特工》是一个网页版多人生存射击游戏：单个 `index.html`，外加音频、骨骼动画、NPC、开屏图等静态文件，大约 7MB，手机竖屏和电脑都能玩。最多 4 人联机。联机采用**房主权威**：房主的浏览器跑游戏模拟，服务器只按 4 位房号转发 WebSocket 消息。

## 2. 架构
```
浏览器 ──HTTP──> nginx :80（或其他端口）
                   ├─ /            → /srv/potato/current/（静态文件）
                   ├─ /ws          → 127.0.0.1:8787（WebSocket 反代，联机中继）
                   └─ /region      → 127.0.0.1:8787（线路信息 JSON）
                 potato-relay.service（Node + ws，systemd 常驻）
```
- 客户端连接地址为 `ws(s)://<当前域名>/ws?room=NNNN&role=host|guest`，按页面协议自动选择 ws 或 wss。
- 中继协议：
  - 服务器发出 `_sys` 事件：`created`、`joined`、`peer-join`、`peer-leave`、`promoted`、`host_migrated`、`error`（错误码 `room_taken`、`room_not_found`、`room_full`）。
  - 房主发的消息转给客机，客机发的消息转给房主，转发时统一包成 `_data`。
  - `_ping` 回 `_pong`。房主可以发 `_resign` 或 `_kick`。
  - 房主断开时，房主身份交给最早加入的客机。
- 健康检查：`curl http://127.0.0.1:8787/healthz`（在服务器上执行），返回 `ok rooms=N`。

## 3. 服务器上的目录和服务
| 路径 / 名称 | 说明 |
|---|---|
| `/srv/potato/releases/<YYYYMMDD-HHMMSS>/` | 每次发布一份，`.md5` 文件记录 index.html 的 md5 |
| `/srv/potato/current` | 符号链接，指向当前版本，也是 nginx 的 root |
| `/srv/potato/previous` | 符号链接，指向上一版本，用于回滚 |
| `/srv/potato/relay/` | `server.js`、`package.json`、`node_modules/` |
| `potato-relay.service`（`/etc/systemd/system/`） | 联机中继，以系统用户 `potato` 运行，只监听 `127.0.0.1:8787` |
| `/etc/nginx/sites-available/potato` → `sites-enabled/potato` | 站点配置 |

系统要求：Ubuntu 22.04/24.04、nginx、Node.js ≥ 18。

## 4. 常用命令（SSH 登录服务器后执行，root 或 sudo）
```bash
# 状态
systemctl status potato-relay nginx --no-pager
journalctl -u potato-relay -n 100 --no-pager
readlink /srv/potato/current; cat /srv/potato/current/.md5

# 发布新版本（先把新的静态文件放到服务器，例如 /tmp/newsite/，入口是 index.html）
TS=$(date +%Y%m%d-%H%M%S)
mkdir -p /srv/potato/releases/$TS && cp -a /tmp/newsite/. /srv/potato/releases/$TS/
md5sum /srv/potato/releases/$TS/index.html | cut -c1-32 > /srv/potato/releases/$TS/.md5
chmod -R a+rX /srv/potato/releases/$TS
ln -sfn "$(readlink /srv/potato/current)" /srv/potato/previous
ln -sfn /srv/potato/releases/$TS /srv/potato/current
systemctl reload nginx

# 回滚（current 和 previous 互换）
P=$(readlink /srv/potato/previous); C=$(readlink /srv/potato/current)
ln -sfn "$P" /srv/potato/current; ln -sfn "$C" /srv/potato/previous; systemctl reload nginx

# 更新联机中继
cp server.js /srv/potato/relay/server.js && systemctl restart potato-relay   # 会断开进行中的房间

# 停服
systemctl stop potato-relay
rm /etc/nginx/sites-enabled/potato && systemctl reload nginx
# 恢复
ln -sfn /etc/nginx/sites-available/potato /etc/nginx/sites-enabled/potato && systemctl reload nginx
systemctl start potato-relay
```
从另一台机器推送新版本（不要把凭据写进命令历史或日志）：
`tar -C <站点目录> -czf - . | ssh -p <SSH_PORT> <USER>@<SERVER_IP> 'mkdir -p /tmp/newsite && tar -C /tmp/newsite -xzf -'`

## 5. nginx 站点要点
```nginx
map $http_upgrade $potato_conn_upgrade { default upgrade; '' close; }
server {
  listen 80;            # 80 被其他站点占用时改成 8080 等端口
  root /srv/potato/current; index index.html;
  location = /ws { proxy_pass http://127.0.0.1:8787; proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade; proxy_set_header Connection $potato_conn_upgrade;
    proxy_read_timeout 3600s; proxy_buffering off; }
  location = /region { proxy_pass http://127.0.0.1:8787; }
  location = / { add_header Cache-Control "no-cache"; try_files /index.html =404; }
  location / { try_files $uri $uri/ =404; }
}
```
改完配置后执行 `nginx -t && systemctl reload nginx`。

## 6. 验收方法
1. 在服务器上执行 `curl -s http://127.0.0.1:8787/healthz`，应返回 `ok rooms=…`；执行 `curl -s http://<SERVER_IP>/region`，应返回 JSON。
2. 用浏览器打开 `http://<SERVER_IP>/`，手机竖屏 390×844。依次是开屏海报、首页、「开始」，正常游玩到第 2 波，中间会出现商人和商店。
3. 联机：浏览器 A 依次点「联机」→「创建房间」，记下 4 位房号；浏览器 B 输入房号加入。A 点开始后，两边都进入第 1 波，互相能看到对方移动。
4. 打开开发者工具，Console 里不应有红色报错，Network 里不应有 4xx/5xx。
5. 自动化：可以用 Playwright 无头 Chrome 跑上面的流程。页面暴露了只读调试对象 `window.__dbg`（含 `state`、`game.wave`、`net.mode`、`net.roster`），可以用来判断进度。**验收时不要改游戏状态**，例如不要开无敌、不要跳波次。

## 7. 常见问题
- **联机进不了房 / 一直连接中**：检查 `systemctl status potato-relay`，以及 nginx 配置里 `/ws` 的 Upgrade 头。云厂商的安全组要放行站点端口。
- **提示 room_not_found**：房主还没建好房、房号输错，或者中继刚重启过。房间只存在内存里。
- **显示「不安全」**：目前是纯 HTTP、裸 IP。有域名后可以用 certbot 申请免费证书启用 HTTPS，客户端会自动改用 wss://，不需要改代码。
- **更新后玩家看到的还是旧版**：`/` 设了 no-cache，让玩家刷新一下。必要时检查 `readlink /srv/potato/current`。
- **端口冲突**：用 `ss -ltnp` 查看占用情况，不要停掉已有服务，给本站换一个端口即可。

## 8. 凭据与安全
- 服务器登录凭据由主人另行提供。智能体只能从主人指定的私密位置读取，不能打印凭据，也不能写进文件、日志或本仓库。
- 本仓库公开，任何提交前都要扫描，确认没有 IP、密码、私钥、token 或邮箱。

---
## English summary
Deployment runbook for "Tudou Agent", a browser-based co-op survival shooter. Static site (single `index.html` + assets, ~7 MB) is served by nginx from `/srv/potato/current` (symlink to a timestamped folder in `/srv/potato/releases/`; `/srv/potato/previous` enables rollback by swapping symlinks). Multiplayer is host-authoritative; a tiny Node.js WebSocket relay (`potato-relay.service`, systemd, `127.0.0.1:8787`) forwards messages per 4-digit room and is reverse-proxied by nginx at `/ws` (plus `/region`). Sections above give exact commands to release, roll back, update the relay, stop/start the service, and verify (healthz, 390×844 portrait play to wave 2, 2-player host/join, zero console errors). This repo contains documentation only — no game code, assets, or secrets. The server address is written as `<SERVER_IP>`; login credentials are provided separately by the owner.
