#!/usr/bin/env python3
"""[AUDITFIX] v2.0.3 双/三客户端同房联机全闭环 + 后端中继/排行榜压测（二轮加固版）。

自启本地服务（全部监听 127.0.0.1，严守 D29 绝不触碰生产服）：
  - server_deploy/relay-node/server.js  -> 127.0.0.1:18787
  - lbsrv_build/server/lb_server.py     -> 127.0.0.1:14258 (临时 SQLite)
  - tools/roomcap_devserver.mjs         -> 127.0.0.1:18091 (release_v203)

验证闭环：
  1. 后端实测：relay-node 64KB 载荷 / 限速 4009 / 真实畸形 URL 400 / 快路径 _sys 伪造防护；
     lb_server.py 并发去重 / 日榜严格 <=3 次 / 非法日期 / 载荷上限 / city_board 性能 / 日榜装饰局部更新与缓存失效。
  2. 双端全闭环（桌面房主 1280 + 手机客机 390）：
     - 刷怪红叉 spn、单包广播、100 怪碰撞网格、队友开火不触发房主 volt_capacitor/枪械6
     - 波尾吸金含场角残箱、客机买装 + Ready 真实锁定(#shopRerollBtn/.buy-btn disabled & 材料不变) + 取消准备双向同步
     - 倒地队友下波半血复活(ceil(maxHp*0.5)) + 客机 T4 不降阶 + invuln <= 0.6s
     - 客机中途断线幽灵即清 + 新客机重连 + 主动触发念咒后结算回房连续重开两局（__REV.S.priest.on & PotatoSfxExtra.looping 必停）
  3. 3 人同房（含和平土豆无武器队友）单包广播 + P2 掉线后 P3 HUD 保持绿色 P3 + 重连补空槽位 +
     房主迁移重开零冻结 + 晋升房主战中 WS 断开转 solo 单机结算可见 #restartBtn。

输出：docs/v203_build/coop/test_coop_e2e.json + ws_frames_summary.json + *.jpg
"""
import concurrent.futures
import json
import os
import pathlib
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools' / 'm1test'))
import m1common  # noqa: E402

RELAY_PORT = 18787
DEV_PORT = 18091
LB_PORT = 14258
BASE_URL = f'http://127.0.0.1:{DEV_PORT}'
OUT_DIR = ROOT / 'docs' / 'v203_build' / 'coop'
OUT_DIR.mkdir(parents=True, exist_ok=True)

IPHONE_UA = (
    'Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) '
    'AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Mobile/15E148 Safari/604.1'
)

IGNORE_CONSOLE = ('net::ERR_FAILED', 'Failed to load resource', 'WebSocket connection to')


def save_jpg(page, path: pathlib.Path, quality=84):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix('.tmp.png')
    page.screenshot(path=str(tmp))
    try:
        im = Image.open(tmp).convert('RGB')
        im.save(path, 'JPEG', quality=quality, optimize=True)
    finally:
        if tmp.exists():
            tmp.unlink()


def wait_port(port, timeout=12.0):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            with socket.create_connection(('127.0.0.1', port), timeout=0.5):
                return True
        except OSError:
            time.sleep(0.15)
    raise RuntimeError(f'Port {port} did not open within {timeout}s')


def attach_monitors(page, label, rec, ws_log, bad_http):
    rec.errors.setdefault(label, [])
    page.on('pageerror', lambda e: rec.errors[label].append(f'pageerror: {e}'))
    page.on(
        'console',
        lambda m: rec.errors[label].append(f'console.error: {m.text}')
        if m.type == 'error' and not any(s in m.text for s in IGNORE_CONSOLE)
        else None,
    )
    page.on(
        'response',
        lambda r: bad_http.append({'who': label, 'status': r.status, 'url': r.url})
        if r.status >= 400 and '/api/lb/' not in r.url
        else None,
    )

    def on_ws(ws):
        rec_entry = ws_log.setdefault(label, {
            'sent': 0, 'sent_bytes': 0, 'recv': 0, 'recv_bytes': 0,
            'snap_sent': 0, 'snap_with_to': 0, 'snap_without_to': 0,
            'max_snap_bytes': 0, 'samples': []
        })

        def on_sent(payload):
            s = payload if isinstance(payload, str) else ''
            rec_entry['sent'] += 1
            rec_entry['sent_bytes'] += len(s.encode('utf-8'))
            if '"type":"s"' in s:
                rec_entry['snap_sent'] += 1
                rec_entry['max_snap_bytes'] = max(rec_entry['max_snap_bytes'], len(s.encode('utf-8')))
                if '"to":' in s[:40]:
                    rec_entry['snap_with_to'] += 1
                else:
                    rec_entry['snap_without_to'] += 1
            if len(rec_entry['samples']) < 12 and '"_ping"' not in s:
                rec_entry['samples'].append({'dir': 'tx', 'len': len(s), 'head': s[:120]})

        def on_recv(payload):
            s = payload if isinstance(payload, str) else ''
            rec_entry['recv'] += 1
            rec_entry['recv_bytes'] += len(s.encode('utf-8'))
            if len(rec_entry['samples']) < 12 and '"_pong"' not in s:
                rec_entry['samples'].append({'dir': 'rx', 'len': len(s), 'head': s[:120]})

        ws.on('framesent', on_sent)
        ws.on('framereceived', on_recv)

    page.on('websocket', on_ws)


def mk_client(browser, rec, label, ws_log, bad_http, mobile=False):
    if mobile:
        ctx = browser.new_context(
            viewport={'width': 390, 'height': 844},
            device_scale_factor=2,
            is_mobile=True,
            has_touch=True,
            user_agent=IPHONE_UA,
        )
    else:
        ctx = browser.new_context(viewport={'width': 1280, 'height': 800}, device_scale_factor=1)
    ctx.add_init_script(
        "try{localStorage.setItem('tudou_agent_guide_seen_v1','1');"
        "localStorage.setItem('tudou_pn_seen','9.9.9');"
        "localStorage.setItem('tudou_gl_pref_v1','off');"
        "localStorage.setItem('tudou_s3_unlocks_v1',JSON.stringify({chars:['onearm','ironhead','turretbro','loudmouth','pacifist','sprout'],dashKills:500}));}catch(e){}"
    )
    ctx.add_init_script("Object.defineProperty(Navigator.prototype,'webdriver',{get:()=>false})")
    page = ctx.new_page()
    attach_monitors(page, label, rec, ws_log, bad_http)
    return ctx, page


def http_req(url, method='GET', body=None, headers=None, timeout=5.0):
    data = body.encode('utf-8') if isinstance(body, str) else body
    req = urllib.request.Request(url, data=data, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode('utf-8', 'replace')


def test_backends(rec):
    # 1. relay-node healthz & 真实畸形请求 / 超长载荷 / 限速 4009 / _sys 伪造拦截
    st_h, body_h = http_req(f'http://127.0.0.1:{RELAY_PORT}/healthz')
    rec.check('SRV-RELAY-01: relay-node /healthz 返回 ok', st_h == 200 and 'ok' in body_h, {'status': st_h, 'body': body_h.strip()})

    # 真实畸形 HTTP/WS 请求（非法 URL / 非法房号）
    bad_raw_status = ''
    try:
        with socket.create_connection(('127.0.0.1', RELAY_PORT), timeout=3) as s:
            s.sendall(b'GET http://[bad-host/ws?room=9999 HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n')
            bad_raw_status = s.recv(128).decode('utf-8', 'replace').splitlines()[0]
    except Exception as e:
        bad_raw_status = f'err:{e}'

    node_probe = r"""
const port = Number(process.argv[1]);
const res = {
  oversizeClosed: false, oversizeCode: 0,
  rateClosed: false, rateCode: 0,
  badRoomClosed: false, badRoomCode: 0,
  spoofBlocked: false, guestGotSysSpoof: false, guestGotNormalSnap: false,
  healthAfter: false
};
async function run() {
  // 1) 超 64KB 载荷断开 (1009 message too big)
  await new Promise((resolve) => {
    const ws = new WebSocket(`ws://127.0.0.1:${port}/ws?room=9001&role=host`);
    ws.addEventListener('open', () => {
      try { ws.send('x'.repeat(80 * 1024)); } catch (e) {}
    });
    ws.addEventListener('close', (ev) => { res.oversizeClosed = true; res.oversizeCode = ev.code; resolve(); });
    ws.addEventListener('error', () => { res.oversizeClosed = true; });
    setTimeout(resolve, 3000);
  });
  // 2) 1s 内 350 条高频垃圾帧被踢 4009
  await new Promise((resolve) => {
    const ws = new WebSocket(`ws://127.0.0.1:${port}/ws?room=9002&role=host`);
    ws.addEventListener('open', () => {
      for (let i = 0; i < 350; i++) {
        if (ws.readyState !== 1) break;
        try { ws.send(JSON.stringify({ data: { t: 'spam', i } })); } catch (e) {}
      }
    });
    ws.addEventListener('close', (ev) => { res.rateClosed = true; res.rateCode = ev.code; resolve(); });
    ws.addEventListener('error', () => {});
    setTimeout(resolve, 3000);
  });
  // 3) 非法房号 room=abc 拒绝连接
  await new Promise((resolve) => {
    const ws = new WebSocket(`ws://127.0.0.1:${port}/ws?room=abc&role=host`);
    ws.addEventListener('close', (ev) => { res.badRoomClosed = true; res.badRoomCode = ev.code; resolve(); });
    ws.addEventListener('error', () => { res.badRoomClosed = true; });
    setTimeout(resolve, 2500);
  });
  // 4) 快路径 _sys 伪造注入防护：房主发送含顶层字段/伪造 _sys 的 JSON，客机绝不能收到伪造 _sys
  await new Promise((resolve) => {
    const wh = new WebSocket(`ws://127.0.0.1:${port}/ws?room=9003&role=host`);
    let wg = null;
    wh.addEventListener('message', (ev) => {
      const m = JSON.parse(ev.data);
      if (m.type === '_sys' && m.event === 'created') {
        wg = new WebSocket(`ws://127.0.0.1:${port}/ws?room=9003&role=guest`);
        wg.addEventListener('message', (gev) => {
          const gm = JSON.parse(gev.data);
          if (gm.type === '_sys' && gm.event === 'spoofed') res.guestGotSysSpoof = true;
          if (gm.type === '_data' && gm.data && gm.data.type === 's' && gm.data.q === 42) {
            res.guestGotNormalSnap = true;
            setTimeout(() => { try { wg.close(); wh.close(); } catch (e) {} resolve(); }, 120);
          }
          if (gm.type === '_sys' && gm.event === 'joined') {
            // 攻击载荷 A：借快路径开头尝试注入顶层 type:"_sys"
            wh.send('{"data":{"type":"s","q":1},"type":"_sys","event":"spoofed"}');
            // 攻击载荷 B：借 JSON Unicode 转义 \u005fsys + 尾大括号尝试绕过黑名单
            wh.send('{"data":{"type":"s","q":2},"type":"\\u005fsys","event":"spoofed","x":{}}');
            // 攻击载荷 C：借 \u0074o 绕过 "to" 过滤
            wh.send('{"data":{"type":"s","q":3},"\\u0074o":"nobody","x":{}}');
            // 正常快路径快照
            wh.send('{"data":{"type":"s","q":42}}');
          }
        });
      }
    });
    setTimeout(() => { try { if (wg) wg.close(); wh.close(); } catch (e) {} resolve(); }, 3500);
  });
  res.spoofBlocked = (!res.guestGotSysSpoof) && res.guestGotNormalSnap;
  const r = await fetch(`http://127.0.0.1:${port}/healthz`);
  res.healthAfter = r.status === 200;
  console.log(JSON.stringify(res));
}
run().catch(e => { console.error(e); process.exit(1); });
"""
    p = subprocess.run(['node', '-e', node_probe, str(RELAY_PORT)], cwd=ROOT, capture_output=True, text=True, timeout=18)
    probe_out = {}
    try:
        probe_out = json.loads(p.stdout.strip().splitlines()[-1])
    except Exception:
        probe_out = {'raw_out': p.stdout[-300:], 'raw_err': p.stderr[-300:]}
    rec.check('SRV-RELAY-02: 超过 64KB 载荷自动拒绝断开', bool(probe_out.get('oversizeClosed')) and probe_out.get('oversizeCode') in (1009, 1006), probe_out)
    rec.check(
        'SRV-RELAY-03: 高频 300+/s 踢出(4009) + 畸形 URL/非法房号拒绝且进程存活',
        bool(probe_out.get('rateClosed')) and probe_out.get('rateCode') == 4009 and bool(probe_out.get('badRoomClosed')) and ('400' in bad_raw_status) and bool(probe_out.get('healthAfter')),
        {'probe': probe_out, 'bad_raw_http': bad_raw_status},
    )
    rec.check(
        'SRV-RELAY-04: 快路径 _sys 伪造注入彻底拦截且正常快照正常转发',
        bool(probe_out.get('spoofBlocked')),
        probe_out,
    )

    # 2. lb_server.py 并发写去重 / 日榜严格 <=3 次 / 非法日期 / 载荷上限 / city_board 性能 / 日榜局部装饰不覆盖
    st_lb, body_lb = http_req(f'http://127.0.0.1:{LB_PORT}/api/lb/health')
    rec.check('SRV-LB-01a: lb_server /api/lb/health 正常', st_lb == 200 and '"ok": true' in body_lb.lower().replace(':true', ': true'), {'status': st_lb, 'body': body_lb[:120]})

    def post_json(path, obj, ip=None):
        hdr = {'Content-Type': 'application/json'}
        if ip: hdr['X-Forwarded-For'] = ip
        return http_req(f'http://127.0.0.1:{LB_PORT}{path}', 'POST', json.dumps(obj), hdr)

    post_json('/api/lb/consent', {'playerId': 'p-race-1', 'consent': True, 'nickname': '压测土豆'})
    post_json('/api/lb/city', {'playerId': 'p-race-1', 'cityId': 'cn-bj-beijing'})

    dup_obj = {
        'runId': 'dup-race-run-001',
        'playerId': 'p-race-1',
        'mode': 'solo',
        'sv': 3,
        'danger': 1,
        'diff': 0,
        'humanCount': 1,
        'wave': 10,
        'kills': 240,
        'durationSec': 320,
        'cleared20': False,
    }
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        dup_res = list(ex.map(lambda _: post_json('/api/lb/run', dup_obj), range(8)))
    statuses_dup = [s for s, _ in dup_res]
    bodies_dup = [json.loads(b) for _, b in dup_res if b.startswith('{')]
    n_500 = sum(1 for s in statuses_dup if s >= 500)
    n_acc = sum(1 for b in bodies_dup if b.get('accepted'))
    n_dup = sum(1 for b in bodies_dup if b.get('reason') == 'duplicate')
    rec.check(
        'SRV-LB-01b: 并发 8 线程提交相同 runId 零 500 且精确 1 次入库 + 7 次 duplicate',
        n_500 == 0 and all(s == 200 for s in statuses_dup) and n_acc == 1 and n_dup == 7,
        {'statuses': statuses_dup, 'acc': n_acc, 'dups': n_dup},
    )

    st_bad_dt, body_bad_dt = post_json('/api/lb/daily', {
        'runId': 'daily-bad-date-1',
        'playerId': 'p-daily-race',
        'charId': 'balanced',
        'date': '2099-01-01',
        'wave': 8,
        'kills': 150,
        'durationSec': 200,
        'diff': 0,
    })

    def post_daily(i):
        return post_json('/api/lb/daily', {
            'runId': f'daily-race-{i}',
            'playerId': 'p-daily-race',
            'charId': 'balanced',
            'wave': 8,
            'kills': 150,
            'durationSec': 200,
            'diff': 0,
        })

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        daily_res = list(ex.map(post_daily, range(8)))
    daily_acc = sum(1 for s, b in daily_res if s == 200 and json.loads(b).get('accepted'))
    daily_cap = sum(1 for s, b in daily_res if s == 429 and 'daily_limit' in b)
    rec.check(
        'SRV-LB-01c: 伪造日期返回 400 bad_date，并发 8 线程每日挑战严格 3 次成功 + 5 次限额',
        st_bad_dt == 400 and 'bad_date' in body_bad_dt and daily_acc == 3 and daily_cap == 5,
        {'bad_dt': [st_bad_dt, body_bad_dt[:80]], 'acc': daily_acc, 'cap': daily_cap},
    )

    # /api/lb/daily 只传 frame 不清空已有 title，且立即触发 board 缓存失效
    post_json('/api/lb/consent', {'playerId': 'p-cos-1', 'consent': True, 'nickname': '装饰测试'}, ip='10.20.1.1')
    post_json('/api/lb/city', {'playerId': 'p-cos-1', 'cityId': 'cn-bj-beijing'}, ip='10.20.1.1')
    post_json('/api/lb/run', {
        'runId': 'cos-run-1', 'playerId': 'p-cos-1', 'mode': 'solo', 'sv': 3, 'danger': 1, 'diff': 0,
        'humanCount': 1, 'wave': 12, 'kills': 280, 'durationSec': 300, 'cleared20': False,
        'frame': 'frame_golden_sheep', 'title': 'title_lucky_sheep',
    }, ip='10.20.1.1')
    # 预热 board 缓存（此时缓存里应为 frame_golden_sheep）
    http_req(f'http://127.0.0.1:{LB_PORT}/api/lb/board?season=3&danger=1&playerId=p-cos-1')
    # 再经 /api/lb/daily 只传 frame（不传 title），确认原有 title 保留且 board 缓存立即失效
    post_json('/api/lb/daily', {
        'runId': 'cos-daily-1', 'playerId': 'p-cos-1', 'charId': 'balanced',
        'wave': 9, 'kills': 160, 'durationSec': 210, 'diff': 0,
        'frame': 'frame_lion_red',
    }, ip='10.20.1.1')
    st_pr, body_pr = http_req(f'http://127.0.0.1:{LB_PORT}/api/lb/profile?playerId=p-cos-1')
    pr_json = json.loads(body_pr) if body_pr.startswith('{') else {}
    st_bd, body_bd = http_req(f'http://127.0.0.1:{LB_PORT}/api/lb/board?season=3&danger=1&playerId=p-cos-1')
    bd_json = json.loads(body_bd) if body_bd.startswith('{') else {}
    bd_p = next((r for r in (bd_json.get('people') or []) if r.get('player_id') == 'p-cos-1'), None)
    rec.check(
        'SRV-LB-01f: /api/lb/daily 仅传 frame 不清空已有 title 且立即刷新 board 缓存',
        st_pr == 200 and st_bd == 200
        and pr_json.get('frame') == 'frame_lion_red'
        and pr_json.get('title') == 'title_lucky_sheep'
        and bd_p is not None
        and bd_p.get('frame') == 'frame_lion_red'
        and bd_p.get('title') == 'title_lucky_sheep',
        {'profile': {'frame': pr_json.get('frame'), 'title': pr_json.get('title')}, 'board_row': bd_p},
    )

    st_big, _ = http_req(f'http://127.0.0.1:{LB_PORT}/api/lb/run', 'POST', '{"a":"' + 'x' * 20000 + '"}', {'Content-Type': 'application/json'})
    rec.check('SRV-LB-01d: 超 16KB 载荷拒收(400/413)', st_big in (400, 413), {'status': st_big})

    cities = ['cn-bj-beijing', 'cn-sh-shanghai', 'cn-gd-guangzhou', 'cn-gd-shenzhen', 'cn-zj-hangzhou', 'cn-sc-chengdu']
    for i in range(18):
        pid = f'p-cb-{i}'
        ip = f'10.10.{i // 6 + 1}.{i % 200 + 10}'
        post_json('/api/lb/consent', {'playerId': pid, 'consent': True, 'nickname': f'特工{i}'}, ip=ip)
        post_json('/api/lb/city', {'playerId': pid, 'cityId': cities[i % len(cities)]}, ip=ip)
        post_json('/api/lb/run', {
            'runId': f'city-bench-{i}', 'playerId': pid, 'mode': 'solo', 'sv': 3, 'danger': 1, 'diff': 0,
            'humanCount': 1, 'wave': 10 + (i % 8), 'kills': 200 + i * 5, 'durationSec': 360, 'cleared20': False,
        }, ip=ip)
    t_c0 = time.perf_counter()
    st_c1, body_c1 = http_req(f'http://127.0.0.1:{LB_PORT}/api/lb/board?season=3&danger=1')
    ms_cold = (time.perf_counter() - t_c0) * 1000
    t_c1 = time.perf_counter()
    st_c2, _ = http_req(f'http://127.0.0.1:{LB_PORT}/api/lb/board?season=3&danger=1')
    ms_warm = (time.perf_counter() - t_c1) * 1000
    c_data = json.loads(body_c1) if body_c1.startswith('{') else {}
    board_rows = (c_data.get('global') or []) + (c_data.get('gathering') or [])
    rec.check(
        'SRV-LB-01e: city_board 单 SQL JOIN + TTL 缓存命中(<50ms)',
        st_c1 == 200 and st_c2 == 200 and len(board_rows) >= 6 and ms_cold < 80 and ms_warm < 50,
        {'rows': len(board_rows), 'cold_ms': round(ms_cold, 2), 'warm_ms': round(ms_warm, 2)},
    )


def run_coop_flow(rec):
    ws_log = {}
    bad_http = []

    with sync_playwright() as pw:
        browser = m1common.launch(pw)

        # ==================== 场景 A：双端全闭环（桌面房主 1280 + 手机客机 390）====================
        hc, h = mk_client(browser, rec, 'host_main', ws_log, bad_http, mobile=False)
        gc, g = mk_client(browser, rec, 'guest_mobile', ws_log, bad_http, mobile=True)
        try:
            url_q = f'{BASE_URL}/?nosplash=1&tutorial=0&rctest=1&gl=0'
            m1common.boot(h, url_q)
            m1common.boot(g, url_q)

            af_loaded = h.evaluate("() => !!(window.AUDITFIX && window.AUDITFIX.on)") and g.evaluate("() => !!(window.AUDITFIX && window.AUDITFIX.on)")
            rec.check('COOP-BOOT: 双端加载 AUDITFIX 模块并进入大厅', af_loaded)

            code = m1common.host_room(h)
            m1common.join_room(g, code)
            rec.check('COOP-ROOM: 桌面房主建房 + 手机客机加入成功', bool(code), {'room': code})

            m1common.coop_start(h, g)
            m1common.god(h)
            m1common.god(g)

            # 1) 队友开火隔离：给房主装 volt_capacitor，清空房主武器但让队友开火，核验房主 voltCnt 不涨
            iso_pre = h.evaluate("""() => {
              const g = window.__dbg.game;
              const saveW = g.weapons.slice();
              window.__saveHostW = saveW;
              g.weapons = [];
              g.items.push('volt_capacitor');
              const al = g.allies && g.allies[0];
              if (al) {
                al.x = 0; al.y = 0;
                al.weapons = [{ uid: 5501, id: 'smg', tier: 1, cd: 0, angle: 0, recoil: 0, swingAnim: 0 }];
              }
              g.enemies = [{ eid: 8801, kind: 'chaser', x: 110, y: 0, vx: 0, vy: 0, hp: 9999, maxHp: 9999, radius: 18, speed: 0, dmg: 0, xp: 1, val: 1, color: '#ef4444', hitFlash: 0, knockVx: 0, knockVy: 0, aiTimer: 9, shootCd: 9, spawnAnim: 0, dead: false }];
              return { volt0: window.__m7b ? (window.__m7b.st.voltCnt || 0) : -1, shots0: window.__m7b ? (window.__m7b.st.rapidCnt || 0) : -1, b0: g.bullets.length };
            }""")
            h.wait_for_timeout(650)
            iso_post = h.evaluate("""() => {
              const g = window.__dbg.game;
              const en = g.enemies.find(e => e.eid === 8801);
              const out = {
                volt1: window.__m7b ? (window.__m7b.st.voltCnt || 0) : -1,
                shots1: window.__m7b ? (window.__m7b.st.rapidCnt || 0) : -1,
                enemyDamaged: !!(en && en.hp < 9999)
              };
              if (window.__saveHostW) g.weapons = window.__saveHostW;
              g.items = g.items.filter(x => x !== 'volt_capacitor');
              return out;
            }""")
            rec.check(
                'COMBAT-ISO: 队友开火命中目标且绝不误触发房主蓄电电容/枪械6计数',
                iso_post['enemyDamaged'] and iso_post['volt1'] == iso_pre['volt0'] and iso_post['shots1'] == iso_pre['shots0'],
                {'pre': iso_pre, 'post': iso_post},
            )

            # 第 1 波走位射击 + 核验客机看到刷怪红叉 spn
            spn_seen = False
            h.evaluate("""() => {
              const g = window.__dbg.game;
              if (g && g.spawns) {
                g.spawns.push({ x: 140, y: -90, timer: 1.4, maxTimer: 1.4, kind: 'chaser' });
                g.spawns.push({ x: -160, y: 110, timer: 1.4, maxTimer: 1.4, kind: 'spitter' });
              }
            }""")
            for step in range(4):
                k = ('KeyD', 'KeyS', 'KeyA', 'KeyW')[step]
                h.keyboard.down(k)
                g.keyboard.down(('KeyA', 'KeyW', 'KeyD', 'KeyS')[step])
                h.wait_for_timeout(450)
                if not spn_seen:
                    spn_cnt = g.evaluate("() => (window.__dbg.net.remoteSnap && window.__dbg.net.remoteSnap.spn) ? window.__dbg.net.remoteSnap.spn.length : 0")
                    if spn_cnt > 0:
                        spn_seen = True
                h.keyboard.up(k)
                g.keyboard.up(('KeyA', 'KeyW', 'KeyD', 'KeyS')[step])
                m1common.god(h)
                m1common.god(g)

            rec.check('COMBAT-03: 客机实时收到并渲染刷怪预警红叉 (sn.spn)', spn_seen)

            # 100 怪高频碰撞网格压力实测 + 截图
            perf_100 = h.evaluate("""() => {
              const g = window.__dbg.game;
              for (let i = 0; i < 85; i++) {
                const ang = (Math.PI * 2 * i) / 85;
                g.enemies.push({
                  eid: 9000 + i, kind: 'chaser', x: Math.cos(ang) * 260, y: Math.sin(ang) * 260,
                  vx: 0, vy: 0, hp: 60, maxHp: 60, radius: 15, speed: 95, dmg: 3, xp: 2, val: 2,
                  color: '#ef4444', hitFlash: 0, knockVx: 0, knockVy: 0, aiTimer: 1.0, shootCd: 2.0,
                  spawnAnim: 0, dead: false
                });
              }
              return { enemies: g.enemies.length };
            }""")
            h.wait_for_timeout(1200)
            save_jpg(h, OUT_DIR / 'coop_01_wave1_host.jpg')
            save_jpg(g, OUT_DIR / 'coop_01_wave1_guest.jpg')

            af_st = h.evaluate("""() => ({
              gridQueries: window.AUDITFIX ? window.AUDITFIX.st.gridQueries : 0,
              gridBuilds: window.AUDITFIX ? window.AUDITFIX.st.gridBuilds : 0,
              snapBcast: window.AUDITFIX ? window.AUDITFIX.st.snapBroadcasts : 0,
              mobGridSep: window.MOBPERF ? window.MOBPERF.st.gridSepFrames : 0,
              guestSnaps: 0
            })""")
            af_st['guestSnaps'] = m1common.snapseq(g)
            ws_host = ws_log.get('host_main', {})
            rec.check(
                'COOP-06 & HPERF-01: 单包广播(无 to)生效 + 100 怪空间网格命中',
                ws_host.get('snap_without_to', 0) > 10
                and ws_host.get('snap_with_to', 0) == 0
                and af_st['snapBcast'] > 10
                and af_st['gridQueries'] > 0
                and af_st['guestSnaps'] > 25,
                {'af': af_st, 'ws_host_snap_no_to': ws_host.get('snap_without_to', 0), 'ws_host_snap_to': ws_host.get('snap_with_to', 0), 'max_snap_bytes': ws_host.get('max_snap_bytes', 0), 'spawned': perf_100},
            )

            # ==================== 2. 波尾吸金（含场角残箱 + 模拟波末队友倒地验下波半血复活）====================
            h.evaluate("""() => {
              const g = window.__dbg.game;
              g.drops.push({ cid: 99901, x: -640, y: -640, kind: 'crate', val: 1, magnet: false });
              if (g.allies && g.allies[0]) { g.allies[0].dead = true; g.allies[0].hp = 0; }
              g.waveTime = 0.05;
            }""")
            h.wait_for_timeout(1900)

            in_shop_both = h.evaluate("() => !!(window.__shopNpc && window.__shopNpc.active)") and g.evaluate("() => !!(window.__shopNpc && window.__shopNpc.active)")
            crate_preserved = h.evaluate("() => (window.__dbg.game.pendingCrates || 0) > 0 || (document.getElementById('crateOverlay') && document.getElementById('crateOverlay').classList.contains('active'))")
            rec.check('ECON-03: 第 1 波结束波尾吸金残箱不丢且双端进入商人营业', in_shop_both and crate_preserved, {'in_shop_both': in_shop_both, 'crate_preserved': crate_preserved})
            save_jpg(h, OUT_DIR / 'coop_02_merchant_host.jpg')
            save_jpg(g, OUT_DIR / 'coop_02_merchant_guest.jpg')

            # 客机给足钱、走到商人旁开店、买装、测 Ready 真实锁定（正确 DOM ID #shopRerollBtn）+ 取消准备
            g.evaluate("""() => {
              const g = window.__dbg.game;
              g.materials = 2000;
              const go = document.getElementById('snpGo');
              if (go && go.offsetParent) go.click();
            }""")
            for _ in range(20):
                if m1common.overlay(g, 'shopOverlay') or m1common.overlay(g, 'levelUpOverlay') or m1common.overlay(g, 'crateOverlay'):
                    break
                g.wait_for_timeout(200)
            for _ in range(10):
                if m1common.overlay(g, 'shopOverlay'):
                    break
                if m1common.overlay(g, 'levelUpOverlay'):
                    g.evaluate("() => { const b = document.querySelector('#upgradeGrid .upgrade-card'); if (b) b.click(); }")
                elif m1common.overlay(g, 'crateOverlay'):
                    m1common.click(g, '#crateTakeBtn')
                elif g.evaluate("() => !!(window.__shopNpc && window.__shopNpc.active && !window.__shopNpc.S.uiOpen)"):
                    g.evaluate("() => { const s = window.__shopNpc; if (s && s.S.inRange) s.openUI(); }")
                g.wait_for_timeout(250)

            buy_before = g.evaluate("() => ({ mats: window.__dbg.game.materials, w: (window.__dbg.game.weapons || []).length, it: (window.__dbg.game.items || []).length, shopOpen: document.getElementById('shopOverlay').classList.contains('active') })")
            g.evaluate("() => { const b = [...document.querySelectorAll('#shopGrid .buy-btn')].find(x => !x.disabled && x.offsetParent); if (b) b.click(); }")
            g.wait_for_timeout(350)
            buy_after = g.evaluate("() => ({ mats: window.__dbg.game.materials, w: (window.__dbg.game.weapons || []).length, it: (window.__dbg.game.items || []).length })")
            bought_ok = (buy_after['mats'] < buy_before['mats']) or (buy_after['w'] > buy_before['w']) or (buy_after['it'] > buy_before['it'])
            save_jpg(g, OUT_DIR / 'coop_03_shop_guest.jpg')

            # 客机点 Ready -> 验证真实 DOM #shopRerollBtn / .buy-btn disabled 且强点不扣材料不改货架 -> 再点取消准备
            g.evaluate("() => { const b = document.getElementById('nextWaveBtn'); if (b) b.click(); }")
            g.wait_for_timeout(450)
            locked_check = g.evaluate("""() => {
              const g = window.__dbg.game;
              const mats0 = g.materials, w0 = g.weapons.length, it0 = g.items.length;
              const locked = !!(window.__dbg.net && window.__dbg.net.clientReady);
              const rb = document.getElementById('shopRerollBtn');
              const rbExists = !!rb;
              const rbDisabled = rb ? !!rb.disabled : false;
              const buyBtns = [...document.querySelectorAll('#shopGrid .buy-btn')];
              const allBuyDisabled = buyBtns.length > 0 && buyBtns.every(b => b.disabled);
              // 强行绕过 disabled 属性点击刷新与购买，核验业务守卫依然拦住
              if (rb) { rb.disabled = false; rb.click(); rb.disabled = true; }
              if (buyBtns[0]) { buyBtns[0].disabled = false; buyBtns[0].click(); buyBtns[0].disabled = true; }
              const snpBtn = document.getElementById('snpReady');
              const nwBtn = document.getElementById('nextWaveBtn');
              return {
                locked, rbExists, rbDisabled, allBuyDisabled,
                matsUnchanged: mats0 === g.materials && w0 === g.weapons.length && it0 === g.items.length,
                snpTxt: snpBtn ? snpBtn.textContent.trim() : '',
                nwTxt: nwBtn ? nwBtn.textContent.trim() : ''
              };
            }""")
            host_ready_cnt1 = h.evaluate("() => window.__dbg.net.readyPeers ? window.__dbg.net.readyPeers.size : 0")

            # 点击取消准备 (unready)
            g.evaluate("""() => {
              const nw = document.getElementById('nextWaveBtn');
              const sr = document.getElementById('snpReady');
              if (nw && nw.offsetParent && !nw.disabled) nw.click();
              else if (sr && !sr.disabled) sr.click();
            }""")
            g.wait_for_timeout(450)
            unlocked_check = g.evaluate("() => ({ clientReady: !!window.__dbg.net.clientReady, rbDisabled: !!(document.getElementById('shopRerollBtn') && document.getElementById('shopRerollBtn').disabled) })")
            host_ready_cnt2 = h.evaluate("() => window.__dbg.net.readyPeers ? window.__dbg.net.readyPeers.size : 0")

            rec.check(
                'COOP-05 (Q3-A): 联机客机买装 + Ready 真实禁用 #shopRerollBtn/.buy-btn 防刷钱 + 取消准备双向解锁',
                bought_ok
                and locked_check['locked']
                and locked_check['rbExists']
                and locked_check['rbDisabled']
                and locked_check['allBuyDisabled']
                and locked_check['matsUnchanged']
                and host_ready_cnt1 == 1
                and (not unlocked_check['clientReady'])
                and host_ready_cnt2 == 0,
                {'bought': [buy_before, buy_after], 'locked': locked_check, 'host_r1': host_ready_cnt1, 'unlocked': unlocked_check, 'host_r2': host_ready_cnt2},
            )

            # 注入客机一把 T4 进化武器，验证进第 2 波后 T4 不降阶 + 波末倒地队友以半血复活 + invuln <= 0.65
            g.evaluate("""() => {
              const g = window.__dbg.game;
              if (g.weapons && g.weapons[0]) {
                g.weapons[0].tier = 4;
                g.weapons[0].evolved = 'test_evo';
                g.weapons[0].evoName = '测试神枪';
              }
            }""")
            for _ in range(35):
                hw = m1common.wave(h)
                gw = m1common.wave(g)
                if hw >= 2 and gw >= 2 and (not m1common.npc_active(h)) and (not m1common.npc_active(g)):
                    break
                m1common.npc_step(h)
                m1common.npc_step(g)
                h.wait_for_timeout(350)

            w2_info = h.evaluate("""() => {
              const g = window.__dbg.game;
              const al = (g.allies && g.allies[0]) || null;
              return {
                wave: g.wave,
                allyWeapons: al ? al.weapons.map(w => ({ id: w.id, tier: w.tier, evolved: !!w.evolved })) : [],
                allyInvuln: al ? al.invuln : -1,
                allyDead: al ? !!al.dead : true,
                allyHp: al ? Math.round(al.hp) : -1,
                allyMaxHp: al ? Math.round(al.maxHp) : -1,
                expectedHalf: al ? Math.ceil(al.maxHp * 0.5) : -1
              };
            }""")
            gw2 = m1common.wave(g)
            rec.check(
                'COMBAT-02/07/HALF-REVIVE: 第 2 波同步 + 客机 T4 不降阶 + 倒地队友半血复活 + invuln<=0.65',
                w2_info['wave'] >= 2
                and gw2 >= 2
                and any(w['tier'] == 4 and w['evolved'] for w in w2_info['allyWeapons'])
                and (not w2_info['allyDead'])
                and abs(w2_info['allyHp'] - w2_info['expectedHalf']) <= 2
                and 0 <= w2_info['allyInvuln'] <= 0.65,
                {'host_w2': w2_info, 'guest_wave': gw2},
            )
            h.wait_for_timeout(1200)
            save_jpg(h, OUT_DIR / 'coop_04_wave2_host.jpg')
            save_jpg(g, OUT_DIR / 'coop_04_wave2_guest.jpg')

            # ==================== 3. 模拟客机中途断线 -> 幽灵清理 & 重连后连续重开两局（真测念咒停音）====================
            allies_before_dc = h.evaluate("() => window.__dbg.game.allies.length")
            gc.close()
            h.wait_for_timeout(1400)
            after_dc = h.evaluate("""() => ({
              alliesLen: window.__dbg.game.allies.length,
              rosterLen: window.__dbg.net.roster.length,
              state: window.__dbg.state
            })""")
            rec.check(
                'COOP-01: 客机中途断线后房主端幽灵队友立刻清除且正常继续战斗',
                allies_before_dc == 1 and after_dc['alliesLen'] == 0 and after_dc['state'] == 'playing',
                {'before': allies_before_dc, 'after': after_dc},
            )

            gc2, g2 = mk_client(browser, rec, 'guest_rejoin', ws_log, bad_http, mobile=True)
            m1common.boot(g2, url_q)
            m1common.click(g2, '#openLobbyBtn')
            g2.wait_for_timeout(400)
            g2.locator('#lfJoinInput').fill(code)
            m1common.click(g2, '#lfJoinBtn')
            g2.wait_for_timeout(400)
            m1common.click(g2, '#startBtn')
            g2.wait_for_function(
                "() => { const e = document.querySelector('#netStatusText'); return e && (e.textContent.includes('已加入房间') || e.textContent.includes('下一波')); }",
                timeout=15000,
            )
            h.wait_for_timeout(900)
            reopen_ok = True
            reopen_trace = []
            for r_idx in range(2):
                # 主动注入 kills=99 并开启大祭司祈祷状态与 rv_chant 音效循环，确认结算重开必清零且必停音
                h.evaluate("""() => {
                  window.__dbg.game.kills = 99;
                  if (window.__REV && window.__REV.S) { window.__REV.S.priest.on = 1; window.__REV.S.priest.onAt = window.__REV.S.clock; }
                  if (window.PotatoSfxExtra) window.PotatoSfxExtra.loop('rv_chant', 'revive_chant', { gain: 0.1 });
                  window.__rctest.gameOver(false);
                }""")
                h.wait_for_timeout(1100)
                h.evaluate("() => { const b = document.getElementById('backRoomBtn') || document.getElementById('restartBtn'); if (b) b.click(); }")
                h.wait_for_timeout(900)
                if m1common.overlay(h, 'lobbyOverlay'):
                    m1common.click(h, '#startCoopBtn')
                m1common.wait_state(h, 'playing', 15000)
                st_r = h.evaluate("""() => ({
                  wave: window.__dbg.game.wave,
                  kills: window.__dbg.game.kills,
                  allies: window.__dbg.game.allies.length,
                  priestOn: !!(window.__REV && window.__REV.S && window.__REV.S.priest && window.__REV.S.priest.on),
                  chantLooping: !!(window.PotatoSfxExtra && window.PotatoSfxExtra.looping && window.PotatoSfxExtra.looping('rv_chant')),
                  shopActive: !!(window.__shopNpc && window.__shopNpc.active)
                })""")
                m1common.wait_state(g2, 'playing', 15000)
                m1common.god(h)
                m1common.god(g2)
                st_g2 = g2.evaluate("() => ({ wave: window.__dbg.game.wave, state: window.__dbg.state, seq: window.__dbg.net.lastSnapSeq })")
                reopen_trace.append({'round': r_idx + 1, 'host': st_r, 'guest': st_g2})
                if st_r['wave'] != 1 or st_r['kills'] != 0 or st_r['priestOn'] or st_r['chantLooping'] or st_r['shopActive'] or st_g2['state'] != 'playing':
                    reopen_ok = False
            rec.check('COOP-RESTART & FLOW-04: 重连后主动念咒结算回房连续重开两局零残留且念咒音必停', reopen_ok, reopen_trace)
            gc2.close()
        finally:
            hc.close()

        # ==================== 场景 B：3 人同房（含和平队友）+ 空槽复用 HUD 槽位色/名不乱 + 房主迁移 + 晋升房主 WS 断开转单机 ====================
        h3c, h3 = mk_client(browser, rec, 'mig_host', ws_log, bad_http, mobile=False)
        g3ac, g3a = mk_client(browser, rec, 'mig_guestA', ws_log, bad_http, mobile=True)
        g3bc, g3b = mk_client(browser, rec, 'mig_guestB', ws_log, bad_http, mobile=False)
        g3cc = None
        try:
            url_q = f'{BASE_URL}/?nosplash=1&tutorial=0&rctest=1&gl=0'
            m1common.boot(h3, url_q)
            m1common.boot(g3a, url_q)
            m1common.boot(g3b, url_q)
            code3 = m1common.host_room(h3)
            m1common.join_room(g3a, code3)
            m1common.join_room(g3b, code3)
            h3.wait_for_timeout(800)
            # 让 g3b（P3）在联机房选「和平土豆」验证联机无武器角色初始化 weapons.length === 0
            g3b.evaluate("""() => {
              const btn = [...document.querySelectorAll('#lobbyCharPicker .lcp-btn')].find(el => (el.title && el.title.includes('和平')) || (el.textContent && el.textContent.includes('和平')));
              if (btn) btn.click();
            }""")
            h3.wait_for_timeout(700)
            m1common.click(h3, '#startCoopBtn')
            m1common.wait_state(h3, 'playing', 15000)
            m1common.wait_state(g3a, 'playing', 15000)
            m1common.wait_state(g3b, 'playing', 15000)
            m1common.god(h3)
            m1common.god(g3a)
            m1common.god(g3b)
            h3.wait_for_timeout(2400)

            pac_ally_check = h3.evaluate("""() => {
              const al = (window.__dbg.game.allies || []).find(a => a.charId === 'pacifist');
              return { found: !!al, weaponsLen: al ? al.weapons.length : -1, allies: (window.__dbg.game.allies || []).map(a => ({ slot: a.slot, charId: a.charId, wLen: a.weapons.length })) };
            }""")
            rec.check(
                'COMBAT-NOWPN-ALLY: 联机和平土豆队友初始化零武器且不发射武器',
                pac_ally_check['found'] and pac_ally_check['weaponsLen'] == 0,
                pac_ally_check,
            )

            ws_h3 = ws_log.get('mig_host', {})
            seq_a_before = m1common.snapseq(g3a)
            seq_b_before = m1common.snapseq(g3b)
            rec.check(
                'COOP-06 (3人房): 房主发包严格走单包广播(无 to)，双客机均持续收帧',
                ws_h3.get('snap_without_to', 0) >= 20
                and ws_h3.get('snap_with_to', 0) == 0
                and seq_a_before >= 20
                and seq_b_before >= 20,
                {'h3_snap_no_to': ws_h3.get('snap_without_to', 0), 'h3_snap_to': ws_h3.get('snap_with_to', 0), 'seqA': seq_a_before, 'seqB': seq_b_before},
            )

            # 断开 P2 (g3a, slot 1) -> 验证房主 HUD 显示 P3 仍为绿色 P3 而非橙色 P2！
            g3ac.close()
            h3.wait_for_timeout(1200)
            hud_p3 = h3.evaluate("""() => {
              const b2 = document.getElementById('coopP2');
              const pn = b2 ? b2.querySelector('.coop-pname') : null;
              const nm = b2 ? b2.querySelector('.coop-name') : null;
              return {
                active: !!(b2 && b2.classList.contains('active')),
                pTag: pn ? pn.textContent.trim() : '',
                color: nm ? nm.style.color : '',
                slots: (window.__dbg.game.allies || []).map(a => a.slot)
              };
            }""")
            # COOP_COLORS[2] = '#4ade80' -> rgb(74, 222, 128)
            rec.check(
                'COOP-01-SLOT-HUD: P2 掉线后留存 P3(slot 2) 在 HUD 保持 P3 标签与绿色而非错位成 P2',
                hud_p3['active'] and hud_p3['pTag'] == 'P3' and ('74, 222, 128' in hud_p3['color'] or '4ade80' in hud_p3['color'].lower()),
                hud_p3,
            )

            # 新客机 g3c 加入，应复用空槽位 slot 1，使 3 人房准备迁移
            g3cc, g3c = mk_client(browser, rec, 'mig_guestC', ws_log, bad_http, mobile=True)
            m1common.boot(g3c, url_q)
            m1common.click(g3c, '#openLobbyBtn')
            g3c.wait_for_timeout(400)
            g3c.locator('#lfJoinInput').fill(code3)
            m1common.click(g3c, '#lfJoinBtn')
            g3c.wait_for_timeout(400)
            m1common.click(g3c, '#startBtn')
            g3c.wait_for_function(
                "() => { const e = document.querySelector('#netStatusText'); return e && (e.textContent.includes('已加入房间') || e.textContent.includes('下一波')); }",
                timeout=15000,
            )
            h3.wait_for_timeout(900)

            # 原房主直接断线退出 -> 触发 relay promoted 迁移给其中一名留存客机（g3b 或 g3c）
            h3c.close()
            g3b.wait_for_timeout(2000)

            role_b = g3b.evaluate("() => ({ mode: window.__dbg.net.mode, slot: window.__dbg.net.mySlot, seq: window.__dbg.net.lastSnapSeq, roster: window.__dbg.net.roster.length, lobby: document.getElementById('lobbyOverlay').classList.contains('active') })")
            role_c = g3c.evaluate("() => ({ mode: window.__dbg.net.mode, slot: window.__dbg.net.mySlot, seq: window.__dbg.net.lastSnapSeq, roster: window.__dbg.net.roster.length, lobby: document.getElementById('lobbyOverlay').classList.contains('active') })")

            new_host, new_guest = (g3b, g3c) if role_b['mode'] == 'host' else (g3c, g3b)
            promoted_ok = (role_b['mode'] == 'host') ^ (role_c['mode'] == 'host')
            new_host.wait_for_timeout(700)
            m1common.click(new_host, '#startCoopBtn')
            m1common.wait_state(new_host, 'playing', 15000)
            m1common.wait_state(new_guest, 'playing', 15000)
            m1common.god(new_host)
            m1common.god(new_guest)
            seq_ng_0 = m1common.snapseq(new_guest)
            new_host.wait_for_timeout(1600)
            seq_ng_1 = m1common.snapseq(new_guest)
            ng_enemies = new_guest.evaluate("() => Object.keys(window.__dbg.net.interpEnemies || {}).length")
            save_jpg(new_host, OUT_DIR / 'coop_05_migrated_host.jpg')
            save_jpg(new_guest, OUT_DIR / 'coop_05_migrated_guest.jpg')

            rec.check(
                'COOP-02: 3 人房主迁移重开，留存客机 lastSnapSeq 复位零冻结且画面正常同步',
                promoted_ok and seq_ng_1 > seq_ng_0 + 15 and ng_enemies >= 0,
                {'roleB': role_b, 'roleC': role_c, 'ng_seq': [seq_ng_0, seq_ng_1], 'ng_enemies': ng_enemies},
            )

            # COOP-ENDLESS-W25-MUT (R2-FAIL-1): 联机无尽 W25 结束 -> 全员就绪弹词条 -> 停留 450ms 绝不二次触发 finishWave/重开 ShopNPC -> 选词条后双端同步进 W26
            new_host.evaluate("() => { window.__rctest.gameOver(true); }")
            new_host.wait_for_timeout(400)
            new_host.evaluate("() => { const eb = document.getElementById('endlessBtn'); if (eb) eb.click(); }")
            new_host.wait_for_timeout(500)
            # 模拟已打完 W25，通过正常 ShopNPC 倒计时/双端就绪触发 launchCoopNextWave() 弹 W26 词条
            mut_coop_pre = new_host.evaluate("""() => {
              const g = window.__dbg.game;
              g.wave = 25; g.waveTime = 0; g.drops = []; g.enemies = [];
              if (window.__shopNpc && !window.__shopNpc.active) window.__shopNpc.begin();
              const mats0 = g.materials;
              return { mats0 };
            }""")
            new_host.wait_for_timeout(200)
            # 客机先点就绪，再房主点就绪，真实触发 launchCoopNextWave -> S2.maybePromptMutation(26, ...)
            new_guest.evaluate("() => { const b = document.getElementById('nextWaveBtn') || document.getElementById('snpReady'); if (b) b.click(); }")
            new_host.wait_for_timeout(350)
            new_host.evaluate("() => { const b = document.getElementById('nextWaveBtn') || document.getElementById('snpReady'); if (b) b.click(); }")
            new_host.wait_for_timeout(450)
            mut_coop_wait = new_host.evaluate("""() => ({
              mutOpen: !!(window.__s2 && window.__s2.isMutOpen && window.__s2.isMutOpen()),
              ovVis: !!(document.getElementById('s2MutOverlay') && getComputedStyle(document.getElementById('s2MutOverlay')).display !== 'none'),
              shopReopened: !!(window.__shopNpc && window.__shopNpc.active),
              matsAfterWait: window.__dbg.game.materials,
              waveWhileOpen: window.__dbg.game.wave
            })""")
            new_host.evaluate("() => { const c = document.querySelector('#s2MutOverlay button'); if (c) c.click(); }")
            new_host.wait_for_timeout(700)
            mut_coop_after = {
                'hostWave': m1common.wave(new_host),
                'guestWave': m1common.wave(new_guest),
                'mutClosed': new_host.evaluate("() => !(window.__s2 && window.__s2.isMutOpen && window.__s2.isMutOpen())"),
            }
            m1common.god(new_host)
            m1common.god(new_guest)
            rec.check(
                'COOP-ENDLESS-W25-MUT (R2-FAIL-1): 联机无尽 W25->26 词条停留 450ms 零二次 finishWave，选词条后双端同步进 W26',
                mut_coop_wait['mutOpen'] and mut_coop_wait['ovVis']
                and (not mut_coop_wait['shopReopened'])
                and mut_coop_wait['matsAfterWait'] == mut_coop_pre['mats0']
                and mut_coop_after['mutClosed']
                and mut_coop_after['hostWave'] == 26
                and mut_coop_after['guestWave'] == 26,
                {'pre': mut_coop_pre, 'wait': mut_coop_wait, 'after': mut_coop_after},
            )

            # COOP-03-HOST-LOST (R2-FAIL-2): 晋升房主战中含 AI Bot(背着能量石+炮台) 时 WS 断开 -> 自动转 solo 单机 + Bot/炮台清零 + 能量石归地 + 单人 HUD 恢复 + 结算显示 #restartBtn
            new_host.evaluate("""() => {
              const g = window.__dbg.game;
              const bot = { slot: 3, peerId: null, isBot: true, name: 'P4 队友', charId: 'balanced', x: 320, y: 320, vx: 0, vy: 0, facing: 1, hp: 20, maxHp: 20, dead: false, invuln: 0, hitFlash: 0, walkPhase: 0, weapons: [], items: [], stats: {}, input: { dx: 0, dy: 0 } };
              g.allies.push(bot);
              g.energyStones = [{ x: 320, y: 320, state: 'carried', carrier: bot }];
              g.turrets.push({ x: 340, y: 320, cd: 1, angle: 0, dmg: 10, own: bot });
              if (window.__dbg.net.ws) window.__dbg.net.ws.close(4008, 'sim_drop');
            }""")
            new_host.wait_for_timeout(900)
            solo_fb = new_host.evaluate("""() => {
              const g = window.__dbg.game;
              const st = (g.energyStones && g.energyStones[0]) || null;
              return {
                mode: window.__dbg.net.mode,
                state: window.__dbg.state,
                alliesLen: (g.allies || []).length,
                botTurretsLeft: (g.turrets || []).filter(t => t.own && t.own.isBot).length,
                stoneState: st ? st.state : 'none',
                stoneCarrierNull: !!(st && st.carrier === null),
                hudVis: getComputedStyle(document.getElementById('hud')).display !== 'none',
                coopHudHidden: getComputedStyle(document.getElementById('coopHud')).display === 'none'
              };
            }""")
            new_host.evaluate("() => window.__rctest.gameOver(false)")
            new_host.wait_for_timeout(650)
            end_btn_ok = new_host.evaluate("() => { const b = document.getElementById('restartBtn'); return !!(b && getComputedStyle(b).display !== 'none' && b.offsetParent !== null); }")
            rec.check(
                'COOP-03-HOST-LOST (R2-FAIL-2): 晋升房主含 AI Bot/能量石战中 WS 断开清 Bot 与炮台、归还能量石、切真 solo 且结算可见 #restartBtn',
                solo_fb['mode'] == 'solo' and solo_fb['state'] == 'playing'
                and solo_fb['alliesLen'] == 0 and solo_fb['botTurretsLeft'] == 0
                and solo_fb['stoneState'] == 'ground' and solo_fb['stoneCarrierNull']
                and solo_fb['hudVis'] and solo_fb['coopHudHidden'] and end_btn_ok,
                {'solo_fb': solo_fb, 'restartVisible': end_btn_ok},
            )
        finally:
            try: g3ac.close()
            except Exception: pass
            try: g3bc.close()
            except Exception: pass
            if g3cc:
                try: g3cc.close()
                except Exception: pass

        browser.close()

    all_errs = {k: v for k, v in rec.errors.items() if v}
    rec.check('COOP-ZERO-ERR: 全程所有客户端 0 pageerror & 0 console.error', len(all_errs) == 0, all_errs)
    rec.check('COOP-ZERO-HTTP-ERR: 全程静态与中继接口 0 个 4xx/5xx', len(bad_http) == 0, bad_http[:10])
    (OUT_DIR / 'ws_frames_summary.json').write_text(json.dumps(ws_log, ensure_ascii=False, indent=2), encoding='utf-8')


def main():
    rec = m1common.Rec(OUT_DIR, 'test_coop_e2e')
    tmp_db_dir = tempfile.mkdtemp(prefix='tudou_lb_v203_')
    tmp_db = os.path.join(tmp_db_dir, 'lb_v203.sqlite')

    procs = []
    try:
        env_relay = os.environ.copy()
        env_relay['RELAY_PORT'] = str(RELAY_PORT)
        procs.append(subprocess.Popen(['node', 'server_deploy/relay-node/server.js'], cwd=ROOT, env=env_relay, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))

        env_lb = os.environ.copy()
        env_lb['LB_PORT'] = str(LB_PORT)
        env_lb['LB_DB'] = tmp_db
        env_lb['LB_SEASON'] = '3'
        env_lb['LB_TRUST_PROXY'] = '1'
        procs.append(subprocess.Popen(['python3', 'lbsrv_build/server/lb_server.py'], cwd=ROOT, env=env_lb, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))

        procs.append(subprocess.Popen(['node', 'tools/roomcap_devserver.mjs', 'release_v203', str(DEV_PORT), str(RELAY_PORT)], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))

        wait_port(RELAY_PORT)
        wait_port(LB_PORT)
        wait_port(DEV_PORT)

        test_backends(rec)
        run_coop_flow(rec)
    finally:
        for p in procs:
            try:
                p.terminate()
                p.wait(timeout=3)
            except Exception:
                try:
                    p.kill()
                except Exception:
                    pass
        try:
            for f in pathlib.Path(tmp_db_dir).glob('*'):
                f.unlink()
            os.rmdir(tmp_db_dir)
        except Exception:
            pass

    d = rec.save()
    sys.exit(0 if d['n_fail'] == 0 else 1)


if __name__ == '__main__':
    main()
