# 土豆特工 · Cloudflare 中继 30 房间排队（cf_roomcap）

> **未发布。** 只在本机用 `wrangler dev --local`（wrangler 3.114.17 / miniflare 3.20250718.3，装在 `cf_roomcap/node_modules`，devDependency，非全局）跑过。
> 没有执行 wrangler deploy / publish / pages deploy / login，没用任何 Cloudflare 账号或令牌，没读 /home/box/secrets，没用 R2，没开付费项。
> 上线须牵手本人点头。

## 一、文件
| 文件 | 说明 |
|---|---|
| `cf_roomcap/room.js` | 由 `relay/room.js` 复制后修改：房间 DO 接入排队 + 新增单例计数对象 `RoomGate` |
| `cf_roomcap/wrangler.toml` | 由 `relay/wrangler.toml` 复制后修改：新增 `GATE` 绑定、`[vars]`、migration `v2` |
| `cf_roomcap/package.json` / `package-lock.json` | 只为本地装 wrangler 3.114.17（devDependency） |
| `tools/cf_roomcap_relay_test.mjs` | 由 `tools/roomcap_relay_test.mjs` 复制改写：原 31 项 + CF 新增 10 项，自起/自关 wrangler dev |
| `tools/cf_roomcap_e2e_queue.py` / `tools/cf_roomcap_e2e.sh` | 浏览器排队演示 + 录屏（客户端副本放 /tmp/cf_roomcap_site） |
| `tools/cf_roomcap_filler.mjs` | 由 `tools/roomcap_filler.mjs` 复制，加 20s `_ping`（模拟房主） |

原件一字未动（`logs/originals_md5_before.txt` / `originals_md5_after.txt`）：
`relay/room.js 59dcbc71…`、`relay/wrangler.toml df07c9a4…`、`functions/ws.js 252fdcba…`、`functions/region.js 62bf3605…`、`functions/_lib/region.js e0949ffd…`、根 `wrangler.toml b654b081…`。
stack_final/、release_*、已有 tools/ 脚本都没写。客户端（stack_final/4_save_album，88ddf2db）**不用改**，协议**没改**。

## 二、线上调用链（只读代码得出）
Pages `potatobro-allin` 的 `/ws` → `functions/ws.js` → 绑定 `ROOMS`（script_name=`potatobro-rooms`）→ `RoomDurableObject.fetch`。
所以排队逻辑放在 Worker `potatobro-rooms` 的房间 DO 里，Pages 项目、`functions/`、客户端都不用动；上线只需重新发布这个 Worker（带新 migration）。

## 三、设计
- **单例计数对象 `RoomGate`**（`env.GATE.idFromName("gate")`，首次创建带 `locationHint: "apac"`）。保存：在用名额 `active{room→{gen,openedAt,leaseUntil}}`、排队队列 `queue[{room,qid,queuedAt}]`、计数器。整块存在本对象的 SQLite 存储（key `state`），每次变更都写。
- **开房**：房间 DO 先在本地判断房号是否被占（已有房主、有排队连接、或正有一个房主在申请 → `room_taken`），再 RPC `gate.acquire(room,qid)`：
  - 有空位 → 发名额（带递增的 `gen`），房间 DO 把 `{room,gen}` 存在自己的存储里，照旧发 `created`；
  - 满 → 进队列，房间 DO 用可休眠 WebSocket 接住连接（标签 `queued`、`q:<qid>`），发 `_sys queued{room,ahead,pos,cap,active,queued}`。
- **名次推送**：队列一变（加入、取消、断开、放人），计数对象逐个 RPC 房间 DO 的 `gateQueuePos`，由房间 DO 推给排队的人。带全局递增序号，房间 DO 丢弃过期的旧名次（防乱序）。
- **放人**：名额释放后 `pump()` 按先后取队首，**先把名额记到他名下**（防并发超发），再 RPC `gatePromote(qid,gen)`；房间 DO 把排队连接转成房主并发 `created`（字段与原来完全一致）。如果那人已经走了，退回名额继续放下一位。
- **释放**（`gate.release(room,gen,reason)`，`gen` 不匹配就忽略，所以重复/迟到的释放不会误删新房间）：
  1. `ended`：最后一个成员正常离开；
  2. `dropped`：最后一个成员异常断开（1006），或**心跳超时**——成员连续 `STALE_MS`（默认 65s，真实客户端每 20s 发一次 `_ping`）一条消息都没有；
  3. `idle`：`ROOM_IDLE_MS`（默认 10 分钟）内没有任何非心跳消息 → 发 `room_expired`、以 4006 关闭。
  2 和 3 由房间 DO 的 alarm 检查；活动时间节流记在 WebSocket 附件里（休眠后还在，不写存储）。
- **取消 / 掉线**：`_queue_cancel` → `queue_cancelled` + 4007；排队连接断开 → 移出队列；`cancelled` 只记主动取消，同 Node 版。
- **并发**：计数对象每个方法里「读状态→判断→改状态→写存储」之间没有 await，DO 单线程保证原子；通知房间 DO 都在改完状态之后。房间 DO 在申请返回前就收到的放人/名次通知先记在 `pendingQ` 里，接住连接后补上。
- **重启 / 被回收**：计数对象从存储恢复后，第一次处理任何请求前先 **reconcile**：逐个问记录在案的房间 DO（`gateProbe(gen)`：名额对得上且房里有人？）和排队者（`gateQueueProbe(qid)`），回收没人的名额、清掉不存在的排队，再放人。
- **租约**：每个名额 `leaseUntil = now + LEASE_MS`（默认 5 分钟），到期由计数对象 alarm 向房间 DO 核对，在就续期、不在就按 `dropped` 回收，兜住「房间 DO 没来得及归还」的情况。
- **计数对象不可用**时房间照常开（不挡人，与改动前一样）。
- **单人模式**不连中继，不受限。
- 统计接口 `GET /stats` 只在本地 `--var ROOMCAP_STATS:1` 时存在；线上 Worker `workers_dev=false` 且无路由，本来也访问不到。

### 配置（`[vars]`，本地可用 `--var` 覆盖）
| 变量 | 默认 | Node 版对应 |
|---|---|---|
| `MAX_ROOMS` | 30 | `MAX_ROOMS` |
| `ROOM_IDLE_MS` | 600000 | `ROOM_IDLE_MS` |
| `STALE_MS` | 65000 | `HEARTBEAT_MS`×2（Node 用协议层 ping） |
| `LEASE_MS` | 300000 | 无（Node 单进程不需要） |
| `GATE_HINT` | apac | 无 |

## 四、与 Node 中继对照
| 行为 | Node（relay_roomcap/node/server.js 4419027c） | CF（cf_roomcap/room.js） |
|---|---|---|
| 上限 / 排队 / 名次字段 | 同 | 同（`queued{room,ahead,pos,cap,active,queued}`） |
| 排队号对他人占用（room_taken / room_not_found） | 同 | 同 |
| 加入已有房间不受限、回房不占新名额 | 同 | 同 |
| 房主转交优先最早 `_room_back`，`start` 清零 | 同 | 同（记在附件里） |
| 三种释放 + 计数器 | ended/dropped/idle | 同 |
| 断线判定 | 服务端协议层 ping，2×HEARTBEAT_MS | DO 发不了协议层 ping → 靠客户端已有的 `_ping`（20s），`STALE_MS`=65s 无消息判断线；关闭码 1000 + reason `heartbeat_timeout`（workerd 服务端只允许 1000/3000–4999，不新增关闭码） |
| 排队者卡死（半开连接） | ping 发现，约 2×15s | 排队客户端不发 `_ping`，只能等运行时发现断开；最坏是轮到他时开出一间空房，10 分钟后按 idle 回收 |
| 重启 | 内存，全丢 | 存储恢复 + reconcile，计数正确 |
| 全局计数位置 | 进程内 | 单例计数对象（一个地区），开房多一次跨 DO 往返 |
| 名次推送顺序 | 同步 | 异步 RPC + 序号去重 |
| `/stats` | 本机 | 仅本地 `ROOMCAP_STATS=1` |

## 五、测试结果（全部本地，端口 4261 静态、4262 wrangler dev、4263 wrangler 调试口）
| 测试 | 结果 | 日志 |
|---|---|---|
| `tools/cf_roomcap_relay_test.mjs`：原 31 项 + CF 新增 10 项（排队者不被空闲回收、有好友的空房回收、心跳超时、租约续期不误回收、重启后连接全断、**重启后计数正确**（恢复 30+3 → 核对后 0/0）、**并发抢第 30 间**（10 个同时 → 恰好 1 个开成、9 个排队名次 0..8）、并发释放 3 间、全关后归零、单人/非房间请求照常） | **41/41** | `logs/cf_relay_test.log/json`、`logs/wrangler_relaytest_*.log` |
| 浏览器 `tools/cf_roomcap_e2e.sh`（客户端 stack_final/4_save_album 的 /tmp 副本，md5 不变 88ddf2db；390×844） | 13/13，页面 0 JS 报错 | `logs/cf_e2e_queue.log/json`、`logs/wrangler_e2e.log` |
| wrangler 日志 Uncaught / TypeError | 0 | 同上 |
| 对照：原 Node 版 `tools/roomcap_relay_test.mjs` 重跑 | 31/31 | `logs/node_relay_baseline.log` |

测试副本改动说明：CF 测试客户端每 300ms 发 `_ping`（模拟真实客户端心跳，`STALE_MS`=1200）；第 8 项「不回 pong」改为「客户端卡死：不读包也不发心跳」；本地 workerd 在服务端先关时不主动断 TCP，Chrome 实测约 2s 后自己断开并照常触发 `onclose(code)`，Node 测试客户端照此在 CLOSING 2s 后断开。

## 六、录屏与截图
- `video/cf_queue_demo_390x844.mp4`（约 30s）：服务端先占满 30 间 → 第 31 个玩家「前面还有 0 人」→ 释放一间自动进房 → 再排「前面还有 2 人」→1→0→进房 → 取消排队 → 满员时单人照常开局。顶部黑条是测试脚本加的说明字幕，不是游戏内容。
- `shots/cf01…cf07`。

## 七、本地运行
```bash
cd /workspace/share/uploaded_game/cf_roomcap
npm install            # 只装 devDependency wrangler 3.114.17（已装好）
WRANGLER_SEND_METRICS=false ./node_modules/.bin/wrangler dev --local --config wrangler.toml \
  --name potatobro-rooms-cfrc-local --ip 127.0.0.1 --port 4262 --inspector-port 4263 \
  --persist-to /tmp/cf_roomcap_state --var ROOMCAP_STATS:1
# 另开：node tools/roomcap_devserver.mjs /tmp/cf_roomcap_site 4261 4262   （静态 + 把 /ws、/stats 转到 4262）
# 自动测试：node tools/cf_roomcap_relay_test.mjs      浏览器演示：tools/cf_roomcap_e2e.sh
```
`--name` 用本地专用名，避免在本机 wrangler 注册表里和别人的本地 worker 撞名。

## 八、已知风险
1. **需要新的 migration**：`[[migrations]] tag="v2" new_sqlite_classes=["RoomGate"]`，发布 `potatobro-rooms` 时会创建计数对象类；房间 DO 类继承 `DurableObject`（RPC 需要），不改类名、不改存储，旧 v1 不受影响。发布会断开当时所有房间连接（Worker 更新时 DO 重启），挑没人玩的时候。
2. 本地 workerd 最高只支持兼容日期 2025-07-18（配置写的 2025-11-30 会回退），线上会按 2025-11-30 跑；没在线上验证过。
3. 免费档请求量：每间活跃房的 alarm 约每 65s 一次、计数对象每 5 分钟核对一次，30 间满载约每天 4–5 万次 DO 请求（另加 WebSocket 消息按 20:1 计），接近免费档 10 万/天的一半，需要上线后看用量。
4. 计数对象只在一个地区（apac），海外开房多一段往返延迟。
5. 排队者半开连接见对照表；最坏多占一间 10 分钟。
6. `functions/ws.js` 没在本地跑（本地用 devserver 直接转给 Worker 的默认入口），但它只转发请求，未改。
7. 只在 Chrome 手机模拟里测过，没在真机 / 微信里测。
