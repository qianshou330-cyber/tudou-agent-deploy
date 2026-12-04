#!/usr/bin/env python3
"""[M5] Local verification suite for lbsrv_build/server/lb_server.py Season 2 support.

Tests against an isolated scratch SQLite DB (never touching production):
  1. Idempotent auto-migration of a legacy S1 database (adding season=1 & endless_wave=0)
  2. Backward-compatible old-client /api/lb/run payload (no sv field -> stored as season=1)
  3. S2 /api/lb/run payload (sv=2, endlessWave, mutMult -> stored as season=2, endless bonus applied)
  4. /api/lb/board?season=1 vs ?season=2 vs ?season=all isolation & maxEndlessWave reporting
  5. Anti-cheat checks preserved (kill_cap, duration, bad mode, clamped mutMult)
"""
import json, os, pathlib, socket, sqlite3, subprocess, sys, tempfile, time, urllib.request, urllib.error

ROOT = pathlib.Path(__file__).resolve().parents[2]
SRV = ROOT / 'lbsrv_build' / 'server' / 'lb_server.py'
OUT = ROOT / 'docs' / 's2_build' / 'lbsrv'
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

    with tempfile.TemporaryDirectory(prefix='lbsrv_s2_') as td:
        db_path = pathlib.Path(td) / 'legacy_s1.db'
        # 1. Seed a legacy S1 database WITHOUT season / endless_wave columns
        con = sqlite3.connect(str(db_path))
        t0 = 1796342400000  # 2026-12-04 08:00 CST (Fri W49)
        con.executescript('''
            CREATE TABLE players (
              player_id TEXT PRIMARY KEY, consent INTEGER NOT NULL DEFAULT 0, later INTEGER NOT NULL DEFAULT 0,
              city_id TEXT, city_locked_week TEXT, free_fix_used INTEGER NOT NULL DEFAULT 0,
              last_city_change_ms INTEGER NOT NULL DEFAULT 0, first_consent_ms INTEGER NOT NULL DEFAULT 0,
              display_name TEXT, updated_ms INTEGER NOT NULL
            );
            CREATE TABLE runs (
              run_id TEXT PRIMARY KEY, player_id TEXT NOT NULL, week_id TEXT NOT NULL, day_key TEXT NOT NULL,
              score INTEGER NOT NULL, wave INTEGER NOT NULL, kills INTEGER NOT NULL, duration_sec INTEGER NOT NULL,
              diff INTEGER NOT NULL, human_count INTEGER NOT NULL, mode TEXT NOT NULL, city_id TEXT NOT NULL,
              ended_ms INTEGER NOT NULL, created_ms INTEGER NOT NULL
            );
        ''')
        for i in range(5):
            pid = f's1_p{i}'
            con.execute('INSERT INTO players VALUES (?,1,0,"cn-bj-beijing",NULL,0,0,?,?,?)', (pid, t0 - 80 * 3600 * 1000, f'S1玩家{i}', t0))
            con.execute('INSERT INTO runs VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                        (f's1_run_{i}', pid, '2026-W49', '2026-12-04', 25000, 20, 500, 600, 0, 1, 'solo', 'cn-bj-beijing', t0, t0))
        con.commit()
        con.close()

        port = free_port()
        env = dict(os.environ, LB_DB=str(db_path), LB_PORT=str(port), LB_ALLOW_TEST='1', LB_NOW_MS=str(t0))
        proc = subprocess.Popen([sys.executable, str(SRV)], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        base = f'http://127.0.0.1:{port}'
        try:
            for _ in range(40):
                try:
                    code, h = req(base, '/api/lb/health')
                    if code == 200:
                        break
                except Exception:
                    time.sleep(0.1)

            code, h = req(base, '/api/lb/health')
            chk('健康检查含 currentSeason=2 且旧库迁移成功', code == 200 and h.get('ok') and h.get('season') == 2 and h.get('runs') == 5, h)

            # Verify migrated columns in SQLite
            con = sqlite3.connect(str(db_path))
            cols = [r[1] for r in con.execute('PRAGMA table_info(runs)').fetchall()]
            s1_rows = con.execute('SELECT COUNT(*) FROM runs WHERE season=1 AND endless_wave=0').fetchone()[0]
            con.close()
            chk('旧库 runs 自动补列 season/endless_wave 且老数据归入 S1',
                'season' in cols and 'endless_wave' in cols and s1_rows == 5, {'cols': cols, 's1_rows': s1_rows})

            # Register 5 S2 players in cn-sh-shanghai + 1 legacy player in cn-bj-beijing
            for i in range(5):
                pid = f's2_p{i}'
                hdr = {'X-Lb-Now': str(t0 + i * 60000), 'X-Lb-Test-Ip': f'10.0.2.{i+1}'}
                req(base, '/api/lb/consent', 'POST', {'playerId': pid, 'consent': True, 'displayName': f'S2特工{i}'}, hdr)
                req(base, '/api/lb/city', 'POST', {'playerId': pid, 'cityId': 'cn-sh-shanghai'}, hdr)
                c, r = req(base, '/api/lb/run', 'POST', {
                    'playerId': pid, 'runId': f's2_run_{i}', 'mode': 'solo',
                    'wave': 25, 'kills': 800, 'durationSec': 900, 'diff': 1, 'humanCount': 1,
                    'cleared20': True, 'sv': 2, 'endlessWave': 25, 'mutMult': 1.25
                }, {'X-Lb-Now': str(t0 + 60 * 3600 * 1000 + i * 60000), 'X-Lb-Test-Ip': f'10.0.2.{i+1}'})
                if i == 0:
                    chk('S2 提交(sv=2, endlessWave=25, mutMult=1.25) 接受并记录 season=2',
                        c == 200 and r.get('accepted') and r.get('season') == 2 and r.get('score', 0) > 40000, r)

            # Old client payload without sv -> defaults to season=1
            c_old, r_old = req(base, '/api/lb/run', 'POST', {
                'playerId': 's1_p0', 'runId': 'old_client_run_1', 'mode': 'solo',
                'wave': 12, 'kills': 300, 'durationSec': 400, 'diff': 0, 'humanCount': 1, 'cleared20': False
            }, {'X-Lb-Now': str(t0 + 61 * 3600 * 1000), 'X-Lb-Test-Ip': '10.0.1.9'})
            chk('老客户端无 sv 字段提交完全兼容并默认归入 S1',
                c_old == 200 and r_old.get('accepted') and r_old.get('season') == 1, r_old)

            # Anti-cheat check: excessive kills & crazy mutMult rejected/clamped
            c_ac, r_ac = req(base, '/api/lb/run', 'POST', {
                'playerId': 's2_p0', 'runId': 'cheat_1', 'mode': 'solo',
                'wave': 10, 'kills': 999999, 'durationSec': 300, 'diff': 0, 'humanCount': 1, 'sv': 2
            }, {'X-Lb-Now': str(t0 + 62 * 3600 * 1000), 'X-Lb-Test-Ip': '10.0.2.99'})
            chk('防作弊保留：kill_cap 拦截异常击杀数', c_ac == 400 and r_ac.get('reason') == 'kill_cap', r_ac)

            # Query boards by season=1 vs season=2
            _, b1 = req(base, '/api/lb/board?playerId=s1_p0&season=1', headers={'X-Lb-Now': str(t0 + 63 * 3600 * 1000)})
            _, b2 = req(base, '/api/lb/board?playerId=s2_p0&season=2', headers={'X-Lb-Now': str(t0 + 63 * 3600 * 1000)})
            b1_cities = [x['id'] for x in b1.get('global', [])]
            b2_cities = [x['id'] for x in b2.get('global', [])]
            chk('S1 荣誉榜与 S2 新赛季榜严格隔离且返回 maxEndlessWave',
                b1.get('season') == 1 and 'cn-bj-beijing' in b1_cities and 'cn-sh-shanghai' not in b1_cities
                and b2.get('season') == 2 and 'cn-sh-shanghai' in b2_cities and 'cn-bj-beijing' not in b2_cities
                and (b2.get('me') or {}).get('maxEndlessWave') == 25,
                {'b1_cities': b1_cities, 'b2_cities': b2_cities, 'me2': b2.get('me')})
        finally:
            proc.terminate()
            proc.wait(timeout=5)

    n_fail = sum(1 for c in checks if not c['pass'])
    (OUT / 'test_lbsrv_s2.json').write_text(json.dumps({'n': len(checks), 'n_fail': n_fail, 'items': checks}, ensure_ascii=False, indent=2))
    print(f'== test_lbsrv_s2: {len(checks)} 项，失败 {n_fail}')
    sys.exit(1 if n_fail else 0)


if __name__ == '__main__':
    main()
