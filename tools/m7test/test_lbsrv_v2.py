#!/usr/bin/env python3
"""[M7/M8] lbsrv 综合验证：
1. P1-1 每日挑战 mutId 白名单倍率（客户端与服务端完全一致；非法/伪造 mutId 回落 1.0；兼容不传 mutId 的老客户端）
2. S3 赛季 + 危险 0-5 分组（danger 0..5 接受、映射旧 diff 0/1/2 → danger 1/3/5、按 danger 过滤榜）
3. 辅助模式（assistMod=true）严禁入榜（403 assist_mod）
4. 旧 S1 数据库自动迁移补齐 season / endless_wave / danger / daily_runs.mut_id
"""
import json, os, pathlib, sqlite3, subprocess, sys, tempfile, time, urllib.error, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
SRV = ROOT / 'lbsrv_build' / 'server' / 'lb_server.py'
OUT = ROOT / 'docs' / 'v2_build'
OUT.mkdir(parents=True, exist_ok=True)


def req(base, path, method='GET', body=None, headers=None):
    hdrs = {'Content-Type': 'application/json'}
    if headers:
        hdrs.update(headers)
    data = json.dumps(body).encode('utf-8') if body is not None else None
    r = urllib.request.Request(base + path, data=data, method=method, headers=hdrs)
    try:
        with urllib.request.urlopen(r, timeout=8) as resp:
            return resp.status, json.loads(resp.read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode('utf-8'))


def main():
    checks = []
    def chk(name, ok, info=None):
        checks.append({'name': name, 'pass': bool(ok), 'info': info})
        print(('PASS ' if ok else 'FAIL ') + name, json.dumps(info, ensure_ascii=False) if info is not None else '')

    port = 14359
    base = f'http://127.0.0.1:{port}'
    with tempfile.TemporaryDirectory(prefix='lbsrv_v2_') as td:
        db_path = pathlib.Path(td) / 'v2.db'
        # 种子一个老 S1 库（无 season / endless_wave / danger）
        con = sqlite3.connect(str(db_path))
        con.executescript('''
        CREATE TABLE players (player_id TEXT PRIMARY KEY, display_name TEXT, consent INTEGER NOT NULL DEFAULT 0,
          later INTEGER NOT NULL DEFAULT 0, first_consent_ms INTEGER NOT NULL DEFAULT 0, city_id TEXT,
          last_city_change_ms INTEGER NOT NULL DEFAULT 0, free_fix_used INTEGER NOT NULL DEFAULT 0,
          city_locked_week TEXT, created_ms INTEGER NOT NULL DEFAULT 0, updated_ms INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE runs (run_id TEXT PRIMARY KEY, player_id TEXT NOT NULL, week_id TEXT NOT NULL,
          day_key TEXT NOT NULL, score INTEGER NOT NULL, wave INTEGER NOT NULL, kills INTEGER NOT NULL,
          duration_sec INTEGER NOT NULL, diff INTEGER NOT NULL, human_count INTEGER NOT NULL, mode TEXT NOT NULL,
          city_id TEXT NOT NULL, ended_ms INTEGER NOT NULL, created_ms INTEGER NOT NULL);
        ''')
        t0 = 1796371200000
        con.execute("INSERT INTO players VALUES('s1_old','老特工',1,0,?,'cn-bj-beijing',?,0,'2026-W49',?,?)", (t0, t0, t0, t0))
        con.execute("INSERT INTO runs VALUES('r_old_0','s1_old','2026-W49','2026-12-04',12000,10,200,300,1,1,'solo','cn-bj-beijing',?,?)", (t0, t0))
        con.commit(); con.close()

        env = dict(os.environ, LB_DB=str(db_path), LB_HOST='127.0.0.1', LB_PORT=str(port), LB_ALLOW_TEST='1', LB_NOW_MS=str(t0 + 3600000))
        proc = subprocess.Popen([sys.executable, str(SRV)], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            for _ in range(40):
                try:
                    c, h = req(base, '/api/lb/health')
                    if c == 200:
                        break
                except Exception:
                    time.sleep(0.1)
            chk('健康检查 currentSeason=3 且旧库迁移成功', c == 200 and h.get('season') == 3 and h.get('runs') == 1, h)
            con = sqlite3.connect(str(db_path))
            row = con.execute("SELECT season, danger FROM runs WHERE run_id='r_old_0'").fetchone()
            con.close()
            chk('旧 S1 记录(diff=1)自动迁移为 season=1, danger=3', row == (1, 3), row)

            # P1-1 每日挑战 mutId 白名单倍率
            c1, r1 = req(base, '/api/lb/daily', 'POST', {
                'playerId': 'd_p1', 'runId': 'dr1', 'date': '2026-12-04',
                'wave': 10, 'kills': 200, 'durationSec': 300, 'diff': 0, 'charId': 'balanced',
                'mutId': 'mut_danmaku', 'cleared20': False
            })
            # base = 10*1000 + 200*10 = 12000; mut_danmaku = 1.30 => 15600
            chk('每日挑战 mutId=mut_danmaku 白名单倍率 1.30 精准算分(15600)', c1 == 200 and r1.get('score') == 15600 and r1.get('mutMult') == 1.3, r1)

            c2, r2 = req(base, '/api/lb/daily', 'POST', {
                'playerId': 'd_p1', 'runId': 'dr2', 'date': '2026-12-04',
                'wave': 10, 'kills': 200, 'durationSec': 300, 'diff': 0, 'charId': 'balanced',
                'mutId': 'mut_hack_99x', 'cleared20': False
            })
            chk('非法 mutId 回落 1.0(12000)', c2 == 200 and r2.get('score') == 12000 and r2.get('mutMult') == 1.0, r2)

            # 辅助滑块禁止入榜
            c3, r3 = req(base, '/api/lb/daily', 'POST', {
                'playerId': 'd_p1', 'runId': 'dr3', 'date': '2026-12-04',
                'wave': 10, 'kills': 200, 'durationSec': 300, 'diff': 0, 'assistMod': True
            })
            chk('每日挑战 assistMod=true 被拒(403 assist_mod)', c3 == 403 and r3.get('reason') == 'assist_mod', r3)

            # S3 Danger 0-5 提交与分组查询
            for i in range(5):
                pid = f's3_p{i}'
                req(base, '/api/lb/consent', 'POST', {'playerId': pid, 'consent': True, 'displayName': pid})
                req(base, '/api/lb/city', 'POST', {'playerId': pid, 'cityId': 'cn-sh-shanghai'})
                cr, rr = req(base, '/api/lb/run', 'POST', {
                    'playerId': pid, 'runId': f's3_r{i}', 'mode': 'solo',
                    'wave': 20, 'kills': 500, 'durationSec': 700, 'diff': 5, 'danger': 5,
                    'humanCount': 1, 'cleared20': True, 'sv': 3
                }, headers={'X-Lb-Test-Ip': f'10.0.1.{i+1}'})
                if i == 0:
                    # base=30000 * 1.50 = 45000
                    chk('S3 Danger 5 提交被接受且按 1.50 倍计分(45000)', cr == 200 and rr.get('accepted') and rr.get('season') == 3 and rr.get('danger') == 5 and rr.get('score') == 45000, rr)

            ca, ra = req(base, '/api/lb/run', 'POST', {
                'playerId': 's3_p0', 'runId': 's3_assist', 'mode': 'solo',
                'wave': 20, 'kills': 500, 'durationSec': 700, 'diff': 5, 'danger': 5,
                'humanCount': 1, 'cleared20': True, 'sv': 3, 'assistMod': True
            }, headers={'X-Lb-Test-Ip': '10.0.1.99'})
            chk('周榜 assistMod=true 被拒(403 assist_mod)', ca == 403 and ra.get('reason') == 'assist_mod', ra)

            _, b3d5 = req(base, '/api/lb/board?season=3&danger=5&playerId=s3_p0')
            _, b3d0 = req(base, '/api/lb/board?season=3&danger=0&playerId=s3_p0')
            chk('S3 按危险等级隔离：danger=5 上榜上海，danger=0 为空',
                len(b3d5.get('global', [])) == 1 and b3d5['global'][0]['id'] == 'cn-sh-shanghai' and len(b3d0.get('global', [])) == 0,
                {'d5': len(b3d5.get('global', [])), 'd0': len(b3d0.get('global', []))})

            # D38: 可选头像框与称号字段（白名单校验 + 不影响分数 + 兼容老客户端省略字段）
            c_dec, r_dec = req(base, '/api/lb/decor', 'POST', {
                'playerId': 's3_p0', 'frame': 'frame_golden_sheep', 'title': 'title_lucky_sheep'
            })
            _, prof0 = req(base, '/api/lb/profile?playerId=s3_p0')
            _, b_dec = req(base, '/api/lb/board?season=3&danger=5&playerId=s3_p0')
            p0_row = next((x for x in b_dec.get('people', []) if x['player_id'] == 's3_p0'), {})
            chk('D38 合法头像框与称号落库并在 profile/board 返回',
                c_dec == 200 and prof0.get('frame') == 'frame_golden_sheep' and prof0.get('title') == 'title_lucky_sheep'
                and p0_row.get('frame') == 'frame_golden_sheep' and p0_row.get('title') == 'title_lucky_sheep',
                {'prof': prof0, 'row': p0_row})

            # 非法/注入值过滤为空，且每日挑战也带回合法 frame/title
            c_bad, r_bad = req(base, '/api/lb/daily', 'POST', {
                'playerId': 'd_p2', 'runId': 'dr_dec_1', 'date': '2026-12-04',
                'wave': 8, 'kills': 120, 'durationSec': 240, 'diff': 0, 'charId': 'balanced',
                'frame': '<script>alert(1)</script>', 'title': 'title_lion_king'
            })
            _, dbd = req(base, '/api/lb/daily?date=2026-12-04&playerId=d_p2')
            d2_row = next((x for x in dbd.get('rows', []) if x['player_id'] == 'd_p2'), {})
            chk('D38 非法 frame 被白名单清空，合法 title 在每日榜正确返回且不影响分数',
                c_bad == 200 and r_bad.get('score') == 9200 and r_bad.get('frame') == '' and r_bad.get('title') == 'title_lion_king'
                and d2_row.get('frame') == '' and d2_row.get('title') == 'title_lion_king',
                {'resp': r_bad, 'row': d2_row})
        finally:
            proc.terminate()
            proc.wait(timeout=5)

    nf = sum(1 for x in checks if not x['pass'])
    (OUT / 'test_lbsrv_v2.json').write_text(json.dumps({'n': len(checks), 'n_fail': nf, 'items': checks}, ensure_ascii=False, indent=2))
    print(f'== test_lbsrv_v2: {len(checks)} 项，失败 {nf}')
    if nf:
        sys.exit(1)


if __name__ == '__main__':
    main()
