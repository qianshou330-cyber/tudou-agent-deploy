#!/usr/bin/env python3
"""[M6] Local verification suite for lbsrv_build/server/lb_server.py /api/lb/daily endpoint.

Tests against an isolated scratch SQLite DB:
  1. POST /api/lb/daily accepts up to 3 attempts per player per Beijing day
  2. 4th attempt on the same day is rejected with reason=daily_limit (HTTP 429)
  3. GET /api/lb/daily returns sorted ranking by best daily score per player + remainingAttempts
  4. Anti-cheat rejects bogus kills/duration on /api/lb/daily
  5. Weekly S1/S2 city leaderboard remains 100% unaffected by daily runs
"""
import json, os, pathlib, socket, subprocess, sys, tempfile, time, urllib.request, urllib.error

ROOT = pathlib.Path(__file__).resolve().parents[2]
SRV = ROOT / 'lbsrv_build' / 'server' / 'lb_server.py'
OUT = ROOT / 'docs' / 'm6_build' / 'lbsrv'
OUT.mkdir(parents=True, exist_ok=True)


def free_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


def req(base, path, method='GET', body=None, headers=None):
    hdrs = {'Content-Type': 'application/json'}
    if headers:
        hdrs.update(headers)
    data = json.dumps(body).encode('utf-8') if body is not None else None
    r = urllib.request.Request(base + path, data=data, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(r, timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode('utf-8'))


def main():
    checks = []
    def chk(name, cond, info=None):
        checks.append({'name': name, 'pass': bool(cond), 'info': info})
        print(('PASS ' if cond else 'FAIL ') + name, json.dumps(info, ensure_ascii=False) if info is not None else '')

    with tempfile.TemporaryDirectory(prefix='lbsrv_daily_') as td:
        db_path = pathlib.Path(td) / 'daily.db'
        t0 = 1796342400000  # 2026-12-04 08:00 CST
        port = free_port()
        env = dict(os.environ, LB_DB=str(db_path), LB_PORT=str(port), LB_ALLOW_TEST='1', LB_NOW_MS=str(t0))
        proc = subprocess.Popen([sys.executable, str(SRV)], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        base = f'http://127.0.0.1:{port}'
        try:
            for _ in range(40):
                try:
                    code, _ = req(base, '/api/lb/health')
                    if code == 200:
                        break
                except Exception:
                    time.sleep(0.1)

            # Register two players
            for idx, pid in enumerate(('d_alice', 'd_bob')):
                hdr = {'X-Lb-Now': str(t0 + idx * 10000), 'X-Lb-Test-Ip': f'10.9.0.{idx+1}'}
                req(base, '/api/lb/consent', 'POST', {'playerId': pid, 'consent': True, 'displayName': '特工' + pid}, hdr)

            # Submit 3 attempts for d_alice (improving scores)
            scores = []
            for k in range(3):
                c, r = req(base, '/api/lb/daily', 'POST', {
                    'playerId': 'd_alice', 'date': '2026-12-04', 'runId': f'dr_a_{k}',
                    'wave': 10 + k * 4, 'kills': 200 + k * 100, 'durationSec': 300 + k * 120,
                    'diff': 0, 'charId': 'balanced', 'cleared20': (k == 2)
                }, {'X-Lb-Now': str(t0 + (k + 1) * 120000), 'X-Lb-Test-Ip': '10.9.0.1'})
                scores.append((c, r))
            chk('每日挑战前 3 次提交全部接受且返回剩余次数递减',
                all(c == 200 and r.get('accepted') for c, r in scores)
                and [r.get('attemptsLeft') for _, r in scores] == [2, 1, 0], scores)

            # 4th attempt rejected with 429 daily_limit
            c4, r4 = req(base, '/api/lb/daily', 'POST', {
                'playerId': 'd_alice', 'date': '2026-12-04', 'runId': 'dr_a_4',
                'wave': 20, 'kills': 600, 'durationSec': 700, 'diff': 0, 'charId': 'balanced', 'cleared20': True
            }, {'X-Lb-Now': str(t0 + 600000), 'X-Lb-Test-Ip': '10.9.0.1'})
            chk('每日挑战第 4 次提交被严格限制(429 daily_limit)', c4 == 429 and r4.get('reason') == 'daily_limit', r4)

            # Anti-cheat check on d_bob
            c_ch, r_ch = req(base, '/api/lb/daily', 'POST', {
                'playerId': 'd_bob', 'date': '2026-12-04', 'runId': 'dr_b_cheat',
                'wave': 10, 'kills': 999999, 'durationSec': 300, 'diff': 0, 'charId': 'ranger'
            }, {'X-Lb-Now': str(t0 + 650000), 'X-Lb-Test-Ip': '10.9.0.2'})
            chk('每日挑战防作弊生效：拦截异常击杀数', c_ch == 400 and r_ch.get('reason') == 'kill_cap', r_ch)

            # Valid lower run for d_bob
            c_b, r_b = req(base, '/api/lb/daily', 'POST', {
                'playerId': 'd_bob', 'date': '2026-12-04', 'runId': 'dr_b_1',
                'wave': 8, 'kills': 150, 'durationSec': 200, 'diff': 0, 'charId': 'ranger'
            }, {'X-Lb-Now': str(t0 + 700000), 'X-Lb-Test-Ip': '10.9.0.2'})
            chk('第二名玩家每日挑战正常上榜', c_b == 200 and r_b.get('accepted'), r_b)

            # Query GET /api/lb/daily
            cg, rg = req(base, '/api/lb/daily?date=2026-12-04&playerId=d_alice')
            rows = rg.get('rows') or []
            chk('GET /api/lb/daily 按最高分排序(d_alice 第 1、d_bob 第 2) 且返回个人次数',
                cg == 200 and len(rows) == 2 and rows[0]['player_id'] == 'd_alice' and rows[1]['player_id'] == 'd_bob'
                and rows[0]['score'] > rows[1]['score'] and (rg.get('me') or {}).get('attemptsUsed') == 3,
                {'rows': rows, 'me': rg.get('me')})

            # Weekly board untouched
            _, hb = req(base, '/api/lb/health')
            chk('每日挑战数据独立存表，不污染周榜 runs', hb.get('runs') == 0 and hb.get('dailyRuns') == 4, hb)
        finally:
            proc.terminate()
            proc.wait(timeout=5)

    n_fail = sum(1 for c in checks if not c['pass'])
    (OUT / 'test_lbsrv_daily.json').write_text(json.dumps({'n': len(checks), 'n_fail': n_fail, 'items': checks}, ensure_ascii=False, indent=2))
    print(f'== test_lbsrv_daily: {len(checks)} 项，失败 {n_fail}')
    sys.exit(1 if n_fail else 0)


if __name__ == '__main__':
    main()
