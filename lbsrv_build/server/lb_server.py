#!/usr/bin/env python3
"""土豆特工城市排行榜后端（自有服务器 /api/lb/*）。
仅用 Python 标准库（sqlite3 + http.server）。不依赖 Cloudflare。
不在日志里写原始 IP；限频用哈希。可用 LB_NOW_MS / X-Lb-Now（仅 LB_ALLOW_TEST=1）注入时钟。
"""
from __future__ import annotations
import hashlib, json, math, os, sqlite3, threading, time, uuid
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse, parse_qs

HERE = Path(__file__).resolve().parent
CITIES_PATH = Path(os.environ.get('LB_CITIES', str(HERE / 'cities.json')))
DB_PATH = Path(os.environ.get('LB_DB', str(HERE / 'data' / 'leaderboard.db')))
SITE_ROOT = Path(os.environ.get('LB_SITE', ''))  # optional static files
SECRET = os.environ.get('LB_SECRET', '')
ALLOW_TEST = os.environ.get('LB_ALLOW_TEST', '0') == '1'
TRUST_PROXY = os.environ.get('LB_TRUST_PROXY', '0') == '1'
HOST = os.environ.get('LB_HOST', '127.0.0.1')
PORT = int(os.environ.get('LB_PORT', '4257'))
UPSTREAM = os.environ.get('LB_UPSTREAM', '').strip()  # 本地预览：把非 /api/lb 转到 wrangler，如 127.0.0.1:4258

DAILY_WEIGHTS = (1.0, 0.40, 0.25, 0.15, 0.15)
DAILY_CAP = 120000
WEEKLY_CAP = 300000
RUN_CAP = 100000
N_MIN = 5
CREDIT_H = 48
CREDIT_CAP = 40800
MIN_WAVE = 3
MAX_WAVE = 200
SUBMIT_INTERVAL = 45
MAX_HOUR = 8
MAX_DAY = 30
DIFF_MULT = {0: 1.0, 1: 1.2, 2: 1.45}
SPAWN_MULT = {0: 1.0, 1: 1.22, 2: 1.38}
DANGER_MULT = {0: 0.90, 1: 1.0, 2: 1.10, 3: 1.22, 4: 1.35, 5: 1.50}
DANGER_SPAWN_MULT = {0: 0.85, 1: 1.0, 2: 1.12, 3: 1.22, 4: 1.35, 5: 1.52}
OLD_DIFF_TO_DANGER = {0: 1, 1: 3, 2: 5}
DAILY_MUT_MULT = {
    'mut_swift': 1.20,
    'mut_dual': 1.25,
    'mut_tax': 1.15,
    'mut_wither': 1.20,
    'mut_danmaku': 1.30,
}
COOP_MULT = {1: 1.0, 2: 0.9, 3: 0.82, 4: 0.75}
CURRENT_SEASON = int(os.environ.get('LB_SEASON', '3'))
MAX_MUT_MULT = 3.0
DAILY_CHALLENGE_LIMIT = 3
VALID_FRAMES = {'', 'frame_snow_spring', 'frame_golden_sheep', 'frame_lion_red'}
VALID_TITLES = {'', 'title_snow_scout', 'title_lucky_sheep', 'title_lion_king'}


def clean_decor(body):
    fr = str((body or {}).get('frame') or '').strip()[:32]
    ti = str((body or {}).get('title') or '').strip()[:32]
    return (fr if fr in VALID_FRAMES else ''), (ti if ti in VALID_TITLES else '')

_lock = threading.RLock()
_write_lock = threading.Lock()
_board_cache = {}  # (week, season, danger, bucket) -> (exp_mono, listed, gathering, people)
BOARD_CACHE_TTL = 8.0
_mem = {'sub': [], 'newid': []}  # hashed only
_cities = []
_city_by_id = {}


def invalidate_board_cache():
    with _lock:
        _board_cache.clear()


def now_ms(headers=None):
    if ALLOW_TEST:
        h = (headers or {}).get('X-Lb-Now') if headers else None
        if h:
            try:
                return int(h)
            except ValueError:
                pass
        env = os.environ.get('LB_NOW_MS')
        if env:
            try:
                return int(env)
            except ValueError:
                pass
    return int(time.time() * 1000)


def week_id(ts_ms):
    # 北京时间周一 00:00 = UTC 上日 16:00
    cst = ts_ms + 8 * 3600 * 1000
    sec = cst // 1000
    # weekday Mon=0
    # Unix 1970-01-01 was Thursday; CST offset already applied
    days = sec // 86400
    # 1970-01-01 Thursday → CST Monday index
    # UTC Thursday 00:00 = CST Thursday 08:00, we already added 8h so days is CST date
    from datetime import datetime, timezone, timedelta
    dt = datetime.fromtimestamp(ts_ms / 1000, tz=timezone(timedelta(hours=8)))
    monday = dt - timedelta(days=dt.weekday())
    monday = monday.replace(hour=0, minute=0, second=0, microsecond=0)
    iso = monday.isocalendar()
    return f'{iso.year}-W{iso.week:02d}', int(monday.timestamp() * 1000), int((monday + timedelta(days=7)).timestamp() * 1000)


def hash_ip(ip: str) -> str:
    salt = SECRET or 'lbsrv-dev-only-not-for-prod'
    return hashlib.sha256((salt + '|' + (ip or '')).encode()).hexdigest()[:16]


def prefix_hash(ip: str) -> str:
    if not ip:
        return hash_ip('')
    if ':' in ip:
        # IPv6 /48: first 3 hextets
        parts = ip.split(':')
        pref = ':'.join(parts[:3])
    else:
        a = ip.split('.')
        pref = '.'.join(a[:3]) if len(a) >= 3 else ip
    return hash_ip('pref|' + pref)


def load_cities():
    global _cities, _city_by_id
    _cities = json.loads(CITIES_PATH.read_text(encoding='utf-8'))
    _city_by_id = {c['id']: c for c in _cities}


def db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(DB_PATH), check_same_thread=False, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute('PRAGMA synchronous=NORMAL')
    con.execute('PRAGMA busy_timeout=5000')
    return con


def init_db():
    con = db()
    try:
        con.execute('PRAGMA journal_mode=WAL')
        con.executescript('''
        CREATE TABLE IF NOT EXISTS players (
          player_id TEXT PRIMARY KEY,
          consent INTEGER NOT NULL DEFAULT 0,
          later INTEGER NOT NULL DEFAULT 0,
          city_id TEXT,
          city_locked_week TEXT,
          free_fix_used INTEGER NOT NULL DEFAULT 0,
          last_city_change_ms INTEGER NOT NULL DEFAULT 0,
          first_consent_ms INTEGER NOT NULL DEFAULT 0,
          display_name TEXT,
          updated_ms INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS runs (
          run_id TEXT PRIMARY KEY,
          player_id TEXT NOT NULL,
          week_id TEXT NOT NULL,
          day_key TEXT NOT NULL,
          score INTEGER NOT NULL,
          wave INTEGER NOT NULL,
          kills INTEGER NOT NULL,
          duration_sec INTEGER NOT NULL,
          diff INTEGER NOT NULL,
          human_count INTEGER NOT NULL,
          mode TEXT NOT NULL,
          city_id TEXT NOT NULL,
          ended_ms INTEGER NOT NULL,
          created_ms INTEGER NOT NULL,
          season INTEGER NOT NULL DEFAULT 1,
          endless_wave INTEGER NOT NULL DEFAULT 0
        );
        CREATE INDEX IF NOT EXISTS idx_runs_player_week ON runs(player_id, week_id);
        CREATE INDEX IF NOT EXISTS idx_runs_week_city ON runs(week_id, city_id);
        CREATE INDEX IF NOT EXISTS idx_runs_player_created ON runs(player_id, created_ms);
        CREATE TABLE IF NOT EXISTS week_archive (
          week_id TEXT NOT NULL,
          city_id TEXT NOT NULL,
          score INTEGER NOT NULL,
          contrib_n INTEGER NOT NULL,
          rank INTEGER,
          snapshot_json TEXT,
          PRIMARY KEY (week_id, city_id)
        );
        ''')
        # Idempotent auto-migration for existing S1/S2/S3 databases (old rows default safely)
        pcols = {r[1] for r in con.execute('PRAGMA table_info(players)').fetchall()}
        if 'frame' not in pcols:
            con.execute("ALTER TABLE players ADD COLUMN frame TEXT NOT NULL DEFAULT ''")
        if 'title' not in pcols:
            con.execute("ALTER TABLE players ADD COLUMN title TEXT NOT NULL DEFAULT ''")
        cols = {r[1] for r in con.execute('PRAGMA table_info(runs)').fetchall()}
        if 'season' not in cols:
            con.execute('ALTER TABLE runs ADD COLUMN season INTEGER NOT NULL DEFAULT 1')
        if 'endless_wave' not in cols:
            con.execute('ALTER TABLE runs ADD COLUMN endless_wave INTEGER NOT NULL DEFAULT 0')
        if 'danger' not in cols:
            con.execute('ALTER TABLE runs ADD COLUMN danger INTEGER NOT NULL DEFAULT -1')
            con.execute('UPDATE runs SET danger = CASE diff WHEN 0 THEN 1 WHEN 1 THEN 3 WHEN 2 THEN 5 ELSE 1 END WHERE danger < 0')
        if 'frame' not in cols:
            con.execute("ALTER TABLE runs ADD COLUMN frame TEXT NOT NULL DEFAULT ''")
        if 'title' not in cols:
            con.execute("ALTER TABLE runs ADD COLUMN title TEXT NOT NULL DEFAULT ''")
        con.execute('CREATE INDEX IF NOT EXISTS idx_runs_season_week ON runs(season, week_id, city_id)')
        con.execute('CREATE INDEX IF NOT EXISTS idx_runs_season_danger ON runs(season, danger, week_id, city_id)')
        con.execute('CREATE INDEX IF NOT EXISTS idx_runs_player_created ON runs(player_id, created_ms)')
        con.executescript('''
        CREATE TABLE IF NOT EXISTS daily_runs (
          run_id TEXT PRIMARY KEY,
          player_id TEXT NOT NULL,
          date_key TEXT NOT NULL,
          score INTEGER NOT NULL,
          wave INTEGER NOT NULL,
          kills INTEGER NOT NULL,
          duration_sec INTEGER NOT NULL,
          diff INTEGER NOT NULL,
          char_id TEXT,
          cleared20 INTEGER NOT NULL DEFAULT 0,
          created_ms INTEGER NOT NULL,
          mut_id TEXT NOT NULL DEFAULT '',
          frame TEXT NOT NULL DEFAULT '',
          title TEXT NOT NULL DEFAULT ''
        );
        CREATE INDEX IF NOT EXISTS idx_daily_date_player ON daily_runs(date_key, player_id);
        ''')
        dcols = {r[1] for r in con.execute('PRAGMA table_info(daily_runs)').fetchall()}
        if 'mut_id' not in dcols:
            con.execute("ALTER TABLE daily_runs ADD COLUMN mut_id TEXT NOT NULL DEFAULT ''")
        if 'frame' not in dcols:
            con.execute("ALTER TABLE daily_runs ADD COLUMN frame TEXT NOT NULL DEFAULT ''")
        if 'title' not in dcols:
            con.execute("ALTER TABLE daily_runs ADD COLUMN title TEXT NOT NULL DEFAULT ''")
        con.commit()
    finally:
        con.close()


def day_key(ts_ms):
    wid, mon, _ = week_id(ts_ms)
    # CST date
    from datetime import datetime, timezone, timedelta
    dt = datetime.fromtimestamp(ts_ms / 1000, tz=timezone(timedelta(hours=8)))
    return dt.strftime('%Y-%m-%d')


def recompute_score(wave, kills, cleared20, diff, human_count, mut_mult=1.0, season=1, daily_mut_mult=None, danger=None):
    h = max(1, min(4, int(human_count)))
    base = int(wave) * 1000 + int(kills) * 10 + (5000 if cleared20 else 0)
    if daily_mut_mult is not None:
        raw = base * DIFF_MULT.get(int(diff), 1.0) * float(daily_mut_mult)
        return min(RUN_CAP, int(round(raw)))
    if int(season) >= 3 and danger is not None and int(danger) in DANGER_MULT:
        dm = DANGER_MULT[int(danger)]
    else:
        dm = DIFF_MULT.get(int(diff), 1.0)
    raw = base * dm * COOP_MULT.get(h, 1.0)
    if int(season) >= 2 and int(wave) > 20:
        mm = max(1.0, min(MAX_MUT_MULT, float(mut_mult or 1.0)))
        raw *= mm
    return min(RUN_CAP, int(math.floor(raw)))


def kill_cap(wave, diff, human_count, season=1, danger=None):
    if int(season) >= 3 and danger is not None and int(danger) in DANGER_SPAWN_MULT:
        spawn = DANGER_SPAWN_MULT[int(danger)] * 1.55  # 兼容大嗓门 +50% 刷怪
    else:
        spawn = SPAWN_MULT.get(int(diff), 1.0)
    return math.ceil(120 * int(wave) * spawn * max(1, min(4, int(human_count))) * 1.8)


def client_ip(handler):
    # Never log this. For tests, X-Lb-Test-Ip is a stand-in identifier (still hashed).
    if ALLOW_TEST and handler.headers.get('X-Lb-Test-Ip'):
        return handler.headers.get('X-Lb-Test-Ip')
    if TRUST_PROXY:
        xff = handler.headers.get('X-Forwarded-For', '')
        if xff:
            return xff.split(',')[0].strip()
    return handler.client_address[0] if handler.client_address else ''


def rate_ok(h_ip, h_pref, player_id, is_new, ts):
    # memory only
    cut10 = ts - 10 * 60 * 1000
    with _lock:
        _mem['sub'] = [x for x in _mem['sub'] if x[0] >= cut10]
        _mem['newid'] = [x for x in _mem['newid'] if x[0] >= cut10]
        sub_ip = sum(1 for x in _mem['sub'] if x[1] == h_ip)
        sub_pref = sum(1 for x in _mem['sub'] if x[2] == h_pref)
        new_ip = sum(1 for x in _mem['newid'] if x[1] == h_ip)
        if sub_ip >= 8 or sub_pref >= 20:
            return False, 'rate_ip'
        if is_new and new_ip >= 2:
            return False, 'rate_new_id'
        _mem['sub'].append((ts, h_ip, h_pref, player_id))
        if is_new:
            _mem['newid'].append((ts, h_ip, player_id))
    return True, ''


def daily_contrib(scores):
    top = sorted((int(s) for s in scores), reverse=True)[:5]
    total = 0
    for i, s in enumerate(top):
        total += math.floor(s * DAILY_WEIGHTS[i])
    return min(DAILY_CAP, int(total))


def player_week_stats(con, player_id, week, ts, first_consent_ms, city_id=None, season=None, danger=None):
    sql = 'SELECT day_key, score, run_id, ended_ms, endless_wave FROM runs WHERE player_id=? AND week_id=?'
    params = [player_id, week]
    if season in (1, 2, 3):
        sql += ' AND season=?'
        params.append(int(season))
    if danger in (0, 1, 2, 3, 4, 5):
        sql += ' AND danger=?'
        params.append(int(danger))
    rows = con.execute(sql, tuple(params)).fetchall()
    by_day = {}
    best = 0
    max_endless = 0
    for r in rows:
        by_day.setdefault(r['day_key'], []).append(r['score'])
        if r['score'] > best:
            best = r['score']
        ew = int(r['endless_wave'] or 0)
        if ew > max_endless:
            max_endless = ew
    in_credit = first_consent_ms and (ts - first_consent_ms) < CREDIT_H * 3600 * 1000
    if in_credit:
        city_part = min(CREDIT_CAP, best) if best else 0
        daily = {k: daily_contrib(v) for k, v in by_day.items()}
        personal = min(WEEKLY_CAP, sum(daily.values()))
        return {'contrib': city_part, 'personal': personal, 'best': best, 'credit': True, 'runs': len(rows), 'maxEndlessWave': max_endless}
    daily = {k: daily_contrib(v) for k, v in by_day.items()}
    personal = min(WEEKLY_CAP, sum(daily.values()))
    return {'contrib': personal, 'personal': personal, 'best': best, 'credit': False, 'runs': len(rows), 'maxEndlessWave': max_endless}


def city_board(con, week, ts, season=None, danger=None):
    # [AUDITFIX] 单条 JOIN 聚合替代 N+1 查询，并带短期 TTL 缓存（写库即时失效）
    ck = (week, season, danger, ts // 8000 if ALLOW_TEST else 0)
    now_mono = time.monotonic()
    with _lock:
        hit = _board_cache.get(ck)
        if hit and now_mono < hit[0]:
            return hit[1], hit[2], hit[3]

    sql = '''
        SELECT r.player_id, r.day_key, r.score, r.endless_wave, r.created_ms,
               p.city_id, p.first_consent_ms, p.display_name, p.frame, p.title
        FROM runs r
        JOIN players p ON p.player_id = r.player_id
        WHERE r.week_id = ? AND p.consent = 1 AND p.city_id IS NOT NULL
    '''
    params = [week]
    if season in (1, 2, 3):
        sql += ' AND r.season = ?'
        params.append(int(season))
    if danger in (0, 1, 2, 3, 4, 5):
        sql += ' AND r.danger = ?'
        params.append(int(danger))
    rows = con.execute(sql, tuple(params)).fetchall()

    p_acc = {}
    city_reach = {}
    for r in rows:
        pid = r['player_id']
        cid = r['city_id']
        if not cid:
            continue
        cm = int(r['created_ms'] or 0)
        if cid not in city_reach or (cm and cm < city_reach[cid]):
            city_reach[cid] = cm
        pa = p_acc.get(pid)
        if pa is None:
            pa = {
                'city_id': cid, 'first_consent_ms': r['first_consent_ms'] or 0,
                'name': r['display_name'] or '特工', 'frame': r['frame'] or '', 'title': r['title'] or '',
                'by_day': {}, 'best': 0, 'max_endless': 0
            }
            p_acc[pid] = pa
        sc = int(r['score'] or 0)
        pa['by_day'].setdefault(r['day_key'], []).append(sc)
        if sc > pa['best']:
            pa['best'] = sc
        ew = int(r['endless_wave'] or 0)
        if ew > pa['max_endless']:
            pa['max_endless'] = ew

    agg = {}
    people = {}
    for pid, pa in p_acc.items():
        cid = pa['city_id']
        daily = {k: daily_contrib(v) for k, v in pa['by_day'].items()}
        personal = min(WEEKLY_CAP, sum(daily.values()))
        in_credit = pa['first_consent_ms'] and (ts - pa['first_consent_ms']) < CREDIT_H * 3600 * 1000
        contrib = (min(CREDIT_CAP, pa['best']) if pa['best'] else 0) if in_credit else personal
        rec = agg.setdefault(cid, {'score': 0, 'contrib_n': 0, 'top1': 0, 'reach_ms': city_reach.get(cid, 0)})
        if contrib > 0:
            rec['score'] += contrib
            rec['contrib_n'] += 1
            if contrib > rec['top1']:
                rec['top1'] = contrib
            people.setdefault(cid, []).append({
                'player_id': pid, 'name': pa['name'],
                'score': personal, 'contrib': contrib, 'best': pa['best'],
                'maxEndlessWave': pa['max_endless'],
                'frame': pa['frame'], 'title': pa['title']
            })

    listed, gathering = [], []
    for cid, rec in agg.items():
        meta = _city_by_id.get(cid, {'id': cid, 'name': cid, 'prov': '', 'nation': '中国'})
        item = dict(meta, score=rec['score'], contrib=rec['contrib_n'], top1=rec['top1'], reach_ms=rec['reach_ms'] or 0)
        n = rec['contrib_n']
        if n >= 500:
            item['tier'] = 'metro'
        elif n >= 50:
            item['tier'] = 'city'
        elif n >= 5:
            item['tier'] = 'town'
        else:
            item['tier'] = None
        if n >= N_MIN:
            listed.append(item)
        else:
            gathering.append(item)
    listed.sort(key=lambda x: (-x['score'], -x['top1'], -x['contrib'], x['reach_ms'] or 0))
    for i, it in enumerate(listed, 1):
        it['rank'] = i
    gathering.sort(key=lambda x: (-x['score'], -x['contrib']))
    with _lock:
        if len(_board_cache) > 64:
            _board_cache.clear()
        _board_cache[ck] = (now_mono + BOARD_CACHE_TTL, listed, gathering, people)
    return listed, gathering, people


def json_ok(handler, obj, code=200):
    raw = json.dumps(obj, ensure_ascii=False).encode('utf-8')
    handler.send_response(code)
    handler.send_header('Content-Type', 'application/json; charset=utf-8')
    handler.send_header('Cache-Control', 'no-store')
    handler.send_header('Content-Length', str(len(raw)))
    handler.end_headers()
    handler.wfile.write(raw)


def read_json(handler):
    try:
        n = int(handler.headers.get('Content-Length') or 0)
    except (TypeError, ValueError):
        return None
    if n < 0 or n > 16384:
        return None
    body = handler.rfile.read(n) if n else b'{}'
    try:
        obj = json.loads(body.decode('utf-8'))
        return obj if isinstance(obj, dict) else None
    except Exception:
        return None


def get_player(con, pid):
    return con.execute('SELECT * FROM players WHERE player_id=?', (pid,)).fetchone()


def handle_get(handler, path, qs, ts):
    week, mon, end = week_id(ts)
    if path in ('/api/lb/health', '/api/lb/health/'):
        con = db()
        try:
            n = con.execute('SELECT COUNT(*) c FROM runs').fetchone()['c']
            dn = con.execute('SELECT COUNT(*) c FROM daily_runs').fetchone()['c']
        finally:
            con.close()
        return json_ok(handler, {'ok': True, 'week': week, 'runs': n, 'dailyRuns': dn, 'season': CURRENT_SEASON})
    if path.startswith('/api/lb/daily'):
        dt = ((qs.get('date') or [day_key(ts)])[0] or day_key(ts)).strip()[:10]
        pid = (qs.get('playerId') or [''])[0]
        con = db()
        try:
            qrows = con.execute('''
                SELECT d.player_id, MAX(d.score) AS score, MAX(d.wave) AS wave, MAX(d.kills) AS kills,
                       MIN(d.created_ms) AS first_ms, COALESCE(NULLIF(p.display_name, ''), '特工') AS name,
                       COALESCE(NULLIF(MAX(d.frame), ''), COALESCE(p.frame, '')) AS frame,
                       COALESCE(NULLIF(MAX(d.title), ''), COALESCE(p.title, '')) AS title
                FROM daily_runs d
                LEFT JOIN players p ON p.player_id = d.player_id
                WHERE d.date_key = ?
                GROUP BY d.player_id
                ORDER BY score DESC, wave DESC, first_ms ASC
                LIMIT 100
            ''', (dt,)).fetchall()
            rows = []
            for idx, r in enumerate(qrows, 1):
                rows.append({
                    'rank': idx,
                    'player_id': r['player_id'],
                    'name': r['name'],
                    'score': int(r['score']),
                    'wave': int(r['wave']),
                    'kills': int(r['kills']),
                    'frame': r['frame'] or '',
                    'title': r['title'] or ''
                })
            me = None
            if pid:
                st = con.execute(
                    'SELECT COUNT(*) AS used, COALESCE(MAX(score), 0) AS best, COALESCE(MAX(wave), 0) AS best_wave FROM daily_runs WHERE player_id=? AND date_key=?',
                    (pid, dt)).fetchone()
                used = int(st['used']) if st else 0
                my_rank = next((r['rank'] for r in rows if r['player_id'] == pid), None)
                me = {
                    'attemptsUsed': used,
                    'attemptsLeft': max(0, DAILY_CHALLENGE_LIMIT - used),
                    'bestScore': int(st['best']) if st else 0,
                    'bestWave': int(st['best_wave']) if st else 0,
                    'rank': my_rank
                }
        finally:
            con.close()
        return json_ok(handler, {'date': dt, 'limit': DAILY_CHALLENGE_LIMIT, 'rows': rows, 'me': me})
    if path.startswith('/api/lb/cities'):
        q = (qs.get('q') or [''])[0].strip()
        rows = _cities
        if q:
            rows = [c for c in _cities if q in c['name'] or q in c['prov'] or q in c['id']]
        return json_ok(handler, {'cities': rows, 'n': len(rows)})
    if path.startswith('/api/lb/suggest-city'):
        # 无合适的可再分发离线 IP 库（MaxMind / IP2Location 等需许可，本仓库未收录）。
        # 接口保留；未配置 LB_GEO_DB 时只做手选。
        geo = os.environ.get('LB_GEO_DB', '')
        if not geo or not Path(geo).exists():
            return json_ok(handler, {
                'available': False,
                'city': None,
                'reason': 'no_offline_ip_db',
                'message': '请手动选择城市'
            })
        # hook reserved; no library shipped
        return json_ok(handler, {'available': False, 'city': None, 'reason': 'geo_db_not_implemented', 'message': '请手动选择城市'})
    if path.startswith('/api/lb/profile'):
        pid = (qs.get('playerId') or [''])[0]
        if not pid:
            return json_ok(handler, {'error': 'need_player'}, 400)
        con = db()
        try:
            p = get_player(con, pid)
            if not p:
                return json_ok(handler, {'playerId': pid, 'consent': False, 'later': False, 'cityId': None, 'week': week, 'new': True, 'frame': '', 'title': ''})
            st = player_week_stats(con, pid, week, ts, p['first_consent_ms']) if p['consent'] else {'contrib': 0, 'best': 0, 'runs': 0}
            city = _city_by_id.get(p['city_id'])
            out = {
                'playerId': pid, 'consent': bool(p['consent']), 'later': bool(p['later']),
                'cityId': p['city_id'], 'city': city, 'week': week,
                'contrib': st.get('contrib', 0), 'bestRun': st.get('best', 0),
                'freeFixUsed': bool(p['free_fix_used']), 'firstConsentMs': p['first_consent_ms'],
                'cityLockedWeek': p['city_locked_week'],
                'frame': p['frame'] or '', 'title': p['title'] or ''
            }
        finally:
            con.close()
        return json_ok(handler, out)
    if path.startswith('/api/lb/board') or path.startswith('/api/lb/week-settle'):
        want_week = (qs.get('week') or [week])[0]
        pid = (qs.get('playerId') or [''])[0]
        tab = (qs.get('tab') or ['global'])[0]
        season_q = (qs.get('season') or [''])[0].strip().lower()
        season = int(season_q) if season_q in ('1', '2', '3') else None
        danger_q = (qs.get('danger') or [''])[0].strip()
        danger = int(danger_q) if danger_q in ('0', '1', '2', '3', '4', '5') else None
        con = db()
        try:
            listed, gathering, people = city_board(con, want_week, ts, season=season, danger=danger)
            me = None
            p = get_player(con, pid) if pid else None
            if p and p['city_id']:
                cid = p['city_id']
                st = player_week_stats(con, pid, want_week, ts, p['first_consent_ms'], season=season, danger=danger)
                # person rank
                plist = sorted(people.get(cid) or [], key=lambda x: (-x['contrib'], -x['best']))
                pr = next((i + 1 for i, x in enumerate(plist) if x['player_id'] == pid), None)
                city_row = next((x for x in listed + gathering if x['id'] == cid), None)
                gap = 0
                if pr and pr > 1:
                    gap = max(0, plist[pr - 2]['contrib'] - st['contrib'])
                me = {
                    'cityId': cid, 'city': _city_by_id.get(cid), 'contrib': st['contrib'],
                    'personal': st['personal'] if 'personal' in st else st['contrib'],
                    'bestRun': st['best'], 'maxEndlessWave': st.get('maxEndlessWave', 0),
                    'personRank': pr, 'gap': gap,
                    'rank': city_row['rank'] if city_row and 'rank' in city_row else None,
                    'cityScore': city_row['score'] if city_row else 0,
                    'gathering': city_row is not None and 'rank' not in city_row,
                    'credit': st.get('credit', False)
                }
            hist = []
            if pid:
                if season in (1, 2, 3):
                    weeks = con.execute('SELECT DISTINCT week_id FROM runs WHERE player_id=? AND season=? ORDER BY week_id DESC LIMIT 16', (pid, season)).fetchall()
                else:
                    weeks = con.execute('SELECT DISTINCT week_id FROM runs WHERE player_id=? ORDER BY week_id DESC LIMIT 16', (pid,)).fetchall()
                for w in weeks:
                    stw = player_week_stats(con, pid, w['week_id'], ts, p['first_consent_ms'] if p else 0, season=season, danger=danger)
                    hist.append({'week': w['week_id'], 'contrib': stw['contrib'], 'best': stw['best'], 'maxEndlessWave': stw.get('maxEndlessWave', 0)})
            wends = week_id(ts)[2] if want_week == week else None
            if wends is None:
                # approximate
                _, _, wends = week_id(ts)
            # last week settle
            settle = None
            if path.startswith('/api/lb/week-settle') and me:
                # previous week
                from datetime import datetime, timezone, timedelta
                dt = datetime.fromtimestamp(ts / 1000, tz=timezone(timedelta(hours=8)))
                prev = dt - timedelta(days=7)
                prev_w, _, _ = week_id(int(prev.timestamp() * 1000))
                listed_p, _, people_p = city_board(con, prev_w, int(prev.timestamp() * 1000), season=season, danger=danger)
                st_p = player_week_stats(con, pid, prev_w, int(prev.timestamp() * 1000), p['first_consent_ms'] if p else 0, season=season, danger=danger)
                crow = next((x for x in listed_p if x['id'] == me['cityId']), None)
                settle = {'week': prev_w, 'city': _city_by_id.get(me['cityId']), 'rank': crow['rank'] if crow else None,
                          'cityScore': crow['score'] if crow else 0, 'contrib': st_p['contrib'], 'best': st_p['best'],
                          'maxEndlessWave': st_p.get('maxEndlessWave', 0)}
        finally:
            con.close()
        # hide batch2 unless asked (frontend won't show; API still can compute later)
        return json_ok(handler, {
            'mock': False, 'week': want_week, 'endsAt': wends,
            'season': season, 'danger': danger, 'currentSeason': CURRENT_SEASON,
            'global': listed, 'gathering': gathering,
            'people': people.get(me['cityId'], []) if me else [],
            'me': me, 'history': hist, 'settle': settle, 'tab': tab
        })
    return json_ok(handler, {'error': 'not_found'}, 404)


def _as_int(v, default=0):
    if v is None or v == '':
        return default
    if isinstance(v, bool):
        return int(v)
    return int(v)


def handle_post(handler, path, ts, ip_raw):
    body = read_json(handler)
    if body is None:
        return json_ok(handler, {'error': 'bad_json'}, 400)
    week, mon, end = week_id(ts)
    h_ip = hash_ip(ip_raw)
    h_pref = prefix_hash(ip_raw)
    with _write_lock:
        con = db()
        try:
            if path.startswith('/api/lb/consent'):
                pid = body.get('playerId')
                if not pid or len(str(pid)) > 80:
                    return json_ok(handler, {'error': 'need_player'}, 400)
                p = get_player(con, pid)
                consent = 1 if body.get('consent') else 0
                later = 1 if body.get('later') else 0
                name = str(body.get('displayName') or '')[:16]
                if p:
                    first = p['first_consent_ms'] or (ts if consent else 0)
                    con.execute('UPDATE players SET consent=?, later=?, display_name=COALESCE(NULLIF(?,""), display_name), first_consent_ms=?, updated_ms=? WHERE player_id=?',
                                (consent, later, name, first, ts, pid))
                else:
                    con.execute('INSERT INTO players(player_id, consent, later, display_name, first_consent_ms, updated_ms) VALUES (?,?,?,?,?,?)',
                                (pid, consent, later, name, ts if consent else 0, ts))
                con.commit()
                invalidate_board_cache()
                return json_ok(handler, {'ok': True, 'consent': bool(consent), 'week': week})
            if path.startswith('/api/lb/city'):
                pid = body.get('playerId')
                cid = body.get('cityId')
                if not pid or cid not in _city_by_id:
                    return json_ok(handler, {'error': 'bad_city'}, 400)
                p = get_player(con, pid)
                if not p:
                    return json_ok(handler, {'error': 'need_consent'}, 400)
                if p['city_locked_week'] == week and p['city_id'] and p['city_id'] != cid:
                    return json_ok(handler, {'error': 'week_locked', 'message': '本周城市已锁定，下周一再生效'}, 400)
                # 24h free fix once; then 14 day cooldown
                if p['city_id'] and p['city_id'] != cid:
                    if not p['free_fix_used'] and p['last_city_change_ms'] and ts - p['last_city_change_ms'] <= 24 * 3600 * 1000:
                        free = 1
                    elif not p['free_fix_used'] and not p['last_city_change_ms']:
                        free = 1
                    else:
                        if p['last_city_change_ms'] and ts - p['last_city_change_ms'] < 14 * 86400 * 1000:
                            return json_ok(handler, {'error': 'cooldown', 'message': '改城冷却 14 天'}, 400)
                        free = 0
                    con.execute('UPDATE players SET city_id=?, last_city_change_ms=?, free_fix_used=?, updated_ms=? WHERE player_id=?',
                                (cid, ts, 1 if free or p['free_fix_used'] else p['free_fix_used'], ts, pid))
                else:
                    con.execute('UPDATE players SET city_id=?, last_city_change_ms=?, updated_ms=? WHERE player_id=?',
                                (cid, ts, ts, pid))
                con.commit()
                invalidate_board_cache()
                return json_ok(handler, {'ok': True, 'city': _city_by_id[cid]})
            if path.startswith('/api/lb/run'):
                pid = body.get('playerId')
                rid = body.get('runId')
                mode = body.get('mode')
                if not pid or not rid or len(str(pid)) > 80 or len(str(rid)) > 80:
                    return json_ok(handler, {'error': 'need_ids'}, 400)
                if mode not in ('solo', 'coop_host'):
                    return json_ok(handler, {'accepted': False, 'reason': 'guest_or_bad_mode'}, 403)
                if body.get('assistMod'):
                    return json_ok(handler, {'accepted': False, 'reason': 'assist_mod'}, 403)
                p = get_player(con, pid)
                if not p or not p['consent'] or not p['city_id']:
                    return json_ok(handler, {'accepted': False, 'reason': 'need_city_consent'}, 400)
                try:
                    wave = _as_int(body.get('wave'), 0)
                    kills = _as_int(body.get('kills'), 0)
                    dur = _as_int(body.get('durationSec'), 0)
                    diff = _as_int(body.get('diff'), 0)
                    humans = _as_int(body.get('humanCount'), 1)
                    sv_raw = body.get('sv')
                    sv = max(1, min(3, _as_int(sv_raw, 1))) if sv_raw is not None else 1
                    danger_raw = body.get('danger')
                    if sv >= 3:
                        danger = _as_int(danger_raw, diff if diff in DANGER_MULT else OLD_DIFF_TO_DANGER.get(diff, 1)) if danger_raw is not None else (diff if diff in DANGER_MULT else OLD_DIFF_TO_DANGER.get(diff, 1))
                    else:
                        danger = OLD_DIFF_TO_DANGER.get(diff, 1)
                    endless_wave = max(0, min(MAX_WAVE, _as_int(body.get('endlessWave'), wave if wave > 20 else 0)))
                    ended_at = _as_int(body.get('endedAt'), ts)
                except (TypeError, ValueError):
                    return json_ok(handler, {'accepted': False, 'reason': 'bad_param'}, 400)
                cleared = bool(body.get('cleared20'))
                if wave < MIN_WAVE or wave > MAX_WAVE:
                    return json_ok(handler, {'accepted': False, 'reason': 'wave_range'}, 400)
                if dur < max(60, 12 * wave):
                    return json_ok(handler, {'accepted': False, 'reason': 'duration'}, 400)
                if humans < 1 or humans > 4:
                    return json_ok(handler, {'accepted': False, 'reason': 'enum'}, 400)
                if sv >= 3:
                    if danger not in DANGER_MULT:
                        return json_ok(handler, {'accepted': False, 'reason': 'enum'}, 400)
                else:
                    if diff not in DIFF_MULT:
                        return json_ok(handler, {'accepted': False, 'reason': 'enum'}, 400)
                if kills < 0 or kills > kill_cap(wave, diff, humans, season=sv, danger=danger):
                    return json_ok(handler, {'accepted': False, 'reason': 'kill_cap'}, 400)
                # duplicate
                if con.execute('SELECT 1 FROM runs WHERE run_id=?', (rid,)).fetchone():
                    return json_ok(handler, {'accepted': False, 'reason': 'duplicate', 'runId': rid})
                # player rate from db
                last = con.execute('SELECT created_ms FROM runs WHERE player_id=? ORDER BY created_ms DESC LIMIT 1', (pid,)).fetchone()
                if last and ts - last['created_ms'] < SUBMIT_INTERVAL * 1000:
                    return json_ok(handler, {'accepted': False, 'reason': 'interval'}, 429)
                hour_n = con.execute('SELECT COUNT(*) c FROM runs WHERE player_id=? AND created_ms>=?', (pid, ts - 3600 * 1000)).fetchone()['c']
                day_n = con.execute('SELECT COUNT(*) c FROM runs WHERE player_id=? AND created_ms>=?', (pid, ts - 86400 * 1000)).fetchone()['c']
                if hour_n >= MAX_HOUR or day_n >= MAX_DAY:
                    return json_ok(handler, {'accepted': False, 'reason': 'rate_player'}, 429)
                is_new = con.execute('SELECT COUNT(*) c FROM runs WHERE player_id=?', (pid,)).fetchone()['c'] == 0
                ok, why = rate_ok(h_ip, h_pref, pid, is_new, ts)
                if not ok:
                    return json_ok(handler, {'accepted': False, 'reason': why}, 429)
                try:
                    mut_mult = float(body.get('mutMult') or 1.0)
                except (TypeError, ValueError):
                    mut_mult = 1.0
                score = recompute_score(wave, kills, cleared, diff, humans, mut_mult=mut_mult, season=sv, danger=danger)
                # ignore client score
                frame, title = clean_decor(body)
                dk = day_key(ts)
                try:
                    con.execute(
                        'INSERT INTO runs(run_id, player_id, week_id, day_key, score, wave, kills, duration_sec, diff, human_count, mode, city_id, ended_ms, created_ms, season, endless_wave, danger, frame, title) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                        (rid, pid, week, dk, score, wave, kills, dur, diff, humans, mode, p['city_id'], ended_at, ts, sv, endless_wave, danger, frame, title))
                except sqlite3.IntegrityError:
                    con.rollback()
                    return json_ok(handler, {'accepted': False, 'reason': 'duplicate', 'runId': rid})
                # lock city for the week on first valid submit; only update frame/title when client explicitly passed them
                if 'frame' in body or 'title' in body:
                    new_fr = frame if 'frame' in body else (p['frame'] or '')
                    new_ti = title if 'title' in body else (p['title'] or '')
                    con.execute('UPDATE players SET city_locked_week=?, frame=?, title=?, updated_ms=? WHERE player_id=?', (week, new_fr, new_ti, ts, pid))
                else:
                    con.execute('UPDATE players SET city_locked_week=?, updated_ms=? WHERE player_id=?', (week, ts, pid))
                con.commit()
                invalidate_board_cache()
                st = player_week_stats(con, pid, week, ts, p['first_consent_ms'], season=sv)
                return json_ok(handler, {
                    'accepted': True, 'score': score, 'weekScore': st['contrib'],
                    'remainingCap': max(0, WEEKLY_CAP - st['contrib']), 'week': week,
                    'season': sv, 'danger': danger, 'maxEndlessWave': st.get('maxEndlessWave', 0),
                    'credit': st.get('credit', False), 'frame': frame, 'title': title
                })
            if path.startswith('/api/lb/decor'):
                pid = body.get('playerId')
                if not pid or len(str(pid)) > 80:
                    return json_ok(handler, {'error': 'need_player'}, 400)
                frame, title = clean_decor(body)
                p = get_player(con, pid)
                if p:
                    con.execute('UPDATE players SET frame=?, title=?, updated_ms=? WHERE player_id=?', (frame, title, ts, pid))
                    con.commit()
                    invalidate_board_cache()
                return json_ok(handler, {'ok': True, 'frame': frame, 'title': title})
            if path.startswith('/api/lb/daily'):
                pid = body.get('playerId')
                rid = body.get('runId')
                if not pid or not rid or len(str(pid)) > 80 or len(str(rid)) > 80:
                    return json_ok(handler, {'accepted': False, 'reason': 'need_ids'}, 400)
                if body.get('assistMod'):
                    return json_ok(handler, {'accepted': False, 'reason': 'assist_mod'}, 403)
                today = day_key(ts)
                raw_dt = str(body.get('date') or today).strip()[:10]
                if raw_dt != today:
                    return json_ok(handler, {'accepted': False, 'reason': 'bad_date', 'expected': today}, 400)
                dt = today
                try:
                    wave = _as_int(body.get('wave'), 0)
                    kills = _as_int(body.get('kills'), 0)
                    dur = _as_int(body.get('durationSec'), 0)
                    diff = _as_int(body.get('diff'), 0)
                except (TypeError, ValueError):
                    return json_ok(handler, {'accepted': False, 'reason': 'bad_param'}, 400)
                char_id = str(body.get('charId') or '')[:32]
                mut_id = str(body.get('mutId') or '').strip()[:32]
                cleared = bool(body.get('cleared20'))
                frame, title = clean_decor(body)
                if wave < 1 or wave > MAX_WAVE:
                    return json_ok(handler, {'accepted': False, 'reason': 'wave_range'}, 400)
                if dur < max(60, 12 * wave):
                    return json_ok(handler, {'accepted': False, 'reason': 'duration'}, 400)
                if diff not in DIFF_MULT:
                    return json_ok(handler, {'accepted': False, 'reason': 'enum'}, 400)
                if kills < 0 or kills > kill_cap(wave, diff, 1, season=3, danger=OLD_DIFF_TO_DANGER.get(diff, 1)):
                    return json_ok(handler, {'accepted': False, 'reason': 'kill_cap'}, 400)
                if con.execute('SELECT 1 FROM daily_runs WHERE run_id=?', (rid,)).fetchone():
                    return json_ok(handler, {'accepted': False, 'reason': 'duplicate', 'runId': rid})
                used = con.execute('SELECT COUNT(*) c FROM daily_runs WHERE player_id=? AND date_key=?', (pid, dt)).fetchone()['c']
                if used >= DAILY_CHALLENGE_LIMIT:
                    return json_ok(handler, {
                        'accepted': False, 'reason': 'daily_limit',
                        'attemptsUsed': int(used), 'attemptsLeft': 0
                    }, 429)
                ok, why = rate_ok(h_ip, h_pref, pid, False, ts)
                if not ok:
                    return json_ok(handler, {'accepted': False, 'reason': why}, 429)
                mut_mult = DAILY_MUT_MULT.get(mut_id, 1.0)
                score = recompute_score(wave, kills, cleared, diff, 1, daily_mut_mult=mut_mult)
                try:
                    con.execute(
                        'INSERT INTO daily_runs(run_id, player_id, date_key, score, wave, kills, duration_sec, diff, char_id, cleared20, created_ms, mut_id, frame, title) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                        (rid, pid, dt, score, wave, kills, dur, diff, char_id, 1 if cleared else 0, ts, mut_id if mut_id in DAILY_MUT_MULT else '', frame, title))
                except sqlite3.IntegrityError:
                    con.rollback()
                    return json_ok(handler, {'accepted': False, 'reason': 'duplicate', 'runId': rid})
                cur_p = get_player(con, pid) if ('frame' in body or 'title' in body) else None
                if cur_p:
                    new_frame = frame if 'frame' in body else (cur_p['frame'] or '')
                    new_title = title if 'title' in body else (cur_p['title'] or '')
                    con.execute('UPDATE players SET frame=?, title=?, updated_ms=? WHERE player_id=?', (new_frame, new_title, ts, pid))
                con.commit()
                if cur_p:
                    invalidate_board_cache()
                new_used = int(used) + 1
                return json_ok(handler, {
                    'accepted': True, 'date': dt, 'score': score, 'mutMult': mut_mult,
                    'attemptsUsed': new_used, 'attemptsLeft': max(0, DAILY_CHALLENGE_LIMIT - new_used),
                    'frame': frame, 'title': title
                })
            return json_ok(handler, {'error': 'not_found'}, 404)
        finally:
            con.close()




def _read_until(sock, sentinel, already=b'', limit=1024*1024):
    buf = already
    while sentinel not in buf:
        b = sock.recv(65536)
        if not b:
            break
        buf += b
        if len(buf) > limit:
            break
    return buf


def proxy_upstream(handler):
    """把非 API 请求（含 WebSocket 升级）转到 LB_UPSTREAM，仅供本机预览。
    wrangler 常用 chunked + keep-alive，必须按长度/分块流式转发，不能等到连接关闭。"""
    import select, socket
    handler.close_connection = True
    if not UPSTREAM:
        return False
    host, _, port_s = UPSTREAM.partition(':')
    port = int(port_s or '80')
    body = b''
    cl = int(handler.headers.get('Content-Length') or 0)
    if cl:
        body = handler.rfile.read(cl)
    req = f"{handler.command} {handler.path} HTTP/1.1\r\n"
    for k, v in handler.headers.items():
        if k.lower() == 'host':
            v = f'{host}:{port}'
        if k.lower() == 'connection':
            continue
        req += f"{k}: {v}\r\n"
    upgrade = (handler.headers.get('Upgrade') or '').lower() == 'websocket'
    req += 'Connection: ' + ('Upgrade' if upgrade else 'close') + '\r\n\r\n'
    sock = socket.create_connection((host, port), timeout=30)
    try:
        sock.sendall(req.encode('iso-8859-1') + body)
        sock.settimeout(30)
        handler.connection.settimeout(60)
        dest = handler.connection
        if upgrade:
            buf = _read_until(sock, b'\r\n\r\n')
            if buf:
                dest.sendall(buf)
            con = handler.connection
            while True:
                r, _, x = select.select([sock, con], [], [sock, con], 120)
                if x or not r:
                    break
                if sock in r:
                    b = sock.recv(65536)
                    if not b:
                        break
                    con.sendall(b)
                if con in r:
                    b = con.recv(65536)
                    if not b:
                        break
                    sock.sendall(b)
            return True
        raw = _read_until(sock, b'\r\n\r\n')
        if b'\r\n\r\n' not in raw:
            if raw:
                dest.sendall(raw)
            return True
        header, rest = raw.split(b'\r\n\r\n', 1)
        dest.sendall(header + b'\r\n\r\n')
        hmap = {}
        for line in header.split(b'\r\n')[1:]:
            if b':' in line:
                k, v = line.split(b':', 1)
                hmap[k.decode('iso-8859-1').lower()] = v.strip().decode('iso-8859-1')
        te = (hmap.get('transfer-encoding') or '').lower()
        if 'chunked' in te:
            buf = rest
            while True:
                while b'\r\n' not in buf:
                    more = sock.recv(65536)
                    if not more:
                        if buf:
                            dest.sendall(buf)
                        return True
                    buf += more
                line, buf = buf.split(b'\r\n', 1)
                dest.sendall(line + b'\r\n')
                try:
                    size = int(line.split(b';')[0].strip() or b'0', 16)
                except ValueError:
                    size = 0
                need = size + 2  # data + CRLF
                while len(buf) < need:
                    more = sock.recv(65536)
                    if not more:
                        dest.sendall(buf)
                        return True
                    buf += more
                dest.sendall(buf[:need])
                buf = buf[need:]
                if size == 0:
                    # optional trailers already included if present in last recv; stop
                    if buf:
                        dest.sendall(buf)
                    return True
        if hmap.get('content-length'):
            need = int(hmap['content-length']) - len(rest)
            dest.sendall(rest)
            while need > 0:
                b = sock.recv(min(65536, need))
                if not b:
                    break
                dest.sendall(b)
                need -= len(b)
            return True
        # 无长度：读到关闭或短空闲
        dest.sendall(rest)
        sock.settimeout(2)
        while True:
            try:
                b = sock.recv(65536)
            except socket.timeout:
                break
            if not b:
                break
            dest.sendall(b)
        return True
    finally:
        try:
            sock.close()
        except Exception:
            pass


class Handler(SimpleHTTPRequestHandler):
    timeout = 10

    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(SITE_ROOT) if SITE_ROOT else None, **k)

    def log_message(self, fmt, *args):
        # 不写客户端地址 / IP
        msg = fmt % args
        if self.address_string():
            msg = msg.replace(self.address_string(), '-')
        # 再滤一遍常见 IP 形态（但不把哈希打出来）
        sys_stderr_write = __import__('sys').stderr.write
        sys_stderr_write("%s - %s\n" % (self.log_date_time_string(), msg))

    def address_string(self):
        return ''

    def _api_path(self):
        u = urlparse(self.path)
        return u.path, parse_qs(u.query)

    def do_GET(self):
        path, qs = self._api_path()
        if path.startswith('/api/lb'):
            ts = now_ms(self.headers)
            try:
                return handle_get(self, path, qs, ts)
            except Exception as e:
                return json_ok(self, {'error': 'server', 'detail': type(e).__name__}, 500)
        if UPSTREAM:
            return proxy_upstream(self)
        if not SITE_ROOT:
            return json_ok(self, {'error': 'no_site'}, 404)
        return SimpleHTTPRequestHandler.do_GET(self)

    def do_POST(self):
        path, qs = self._api_path()
        if not path.startswith('/api/lb'):
            if UPSTREAM:
                return proxy_upstream(self)
            self.send_error(404)
            return
        ts = now_ms(self.headers)
        ip = client_ip(self)
        try:
            return handle_post(self, path, ts, ip)
        except Exception as e:
            return json_ok(self, {'error': 'server', 'detail': type(e).__name__}, 500)

    def do_HEAD(self):
        path, qs = self._api_path()
        if path.startswith('/api/lb'):
            self.send_response(405)
            self.end_headers()
            return
        if UPSTREAM:
            return proxy_upstream(self)
        return SimpleHTTPRequestHandler.do_HEAD(self)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type, X-Lb-Now, X-Lb-Test-Ip')
        self.end_headers()


def main():
    if not SECRET and not ALLOW_TEST:
        print('警告：未设置 LB_SECRET，限频哈希使用开发默认值。生产必须设置。', file=__import__('sys').stderr)
    load_cities()
    init_db()
    httpd = ThreadingHTTPServer((HOST, PORT), Handler)
    httpd.daemon_threads = True
    print(f'lbsrv listening on {HOST}:{PORT} db={DB_PATH} site={SITE_ROOT or "-"} test={int(ALLOW_TEST)}', flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


if __name__ == '__main__':
    main()
