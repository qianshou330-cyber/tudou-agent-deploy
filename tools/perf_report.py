#!/usr/bin/env python3
"""[PERF1/PERF3] 匿名帧率日志汇总与 WebGL 灰度放量判定工具。

用法：
  1) 解析本地日志：python3 tools/perf_report.py --file /path/to/potato_perf.log [--out docs/perf_reports/report.md]
  2) 从服务器只读拉取（需 SECRETS=~/.tudou_secrets）：
     SECRETS=~/.tudou_secrets python3 tools/perf_report.py --ssh [--days 7] [--out docs/perf_reports/YYYY-MM-DD.md]

规则：只输出汇总统计（不保存原始日志、不打印任何主机地址 / IP）；自动忽略 v=fixcheck* 验证探针行。
"""
import argparse, collections, datetime, os, pathlib, subprocess, sys, urllib.parse

ALLOWED_KEYS = {
    'v', 'w', 'fa', 'f5', 'd', 'ne', 'c', 'm', 'sw', 'ua', 'gl',
    # [PERF3] 新增可选遥测字段（向后兼容旧版日志）
    'f9', 'lf', 'hz', 'qt', 'ch', 'gr', 'fc',
}
ALLOWED_UA = {'wechat', 'android', 'ios', 'desktop'}
ALLOWED_SW = {'s', 'm', 'l'}
ALLOWED_QT = {'h', 'm', 'l', ''}


def bj_now():
    return datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).strftime('%Y-%m-%d %H:%M')


def parse_lines(lines, since_iso=None):
    rows, bad, skipped_probe = [], 0, 0
    for raw in lines:
        s = raw.strip()
        if not s:
            continue
        parts = s.split(' ', 1)
        if len(parts) != 2:
            bad += 1; continue
        ts, qs = parts[0], parts[1].strip()
        if since_iso and ts < since_iso:
            continue
        q = urllib.parse.parse_qs(qs, keep_blank_values=False)
        if not q:
            bad += 1; continue
        v_raw = q.get('v', [''])[0][:32]
        if v_raw.startswith('fixcheck'):
            skipped_probe += 1; continue
        if any(k not in ALLOWED_KEYS for k in q):
            bad += 1; continue
        try:
            row = {
                'ts': ts,
                'v': v_raw,
                'w': int(q['w'][0]),
                'fa': int(q['fa'][0]),
                'f5': int(q['f5'][0]),
                'd': float(q['d'][0]),
                'ne': int(q['ne'][0]),
                'c': int(q.get('c', ['0'])[0]),
                'm': int(q.get('m', ['0'])[0]),
                'sw': q.get('sw', ['s'])[0],
                'ua': q.get('ua', ['desktop'])[0],
                'gl': int(q.get('gl', ['0'])[0]),
                'f9': int(q.get('f9', ['0'])[0]),
                'lf': int(q.get('lf', ['0'])[0]),
                'hz': int(q.get('hz', ['60'])[0]),
                'qt': q.get('qt', [''])[0][:4],
                'ch': q.get('ch', [''])[0][:24],
                'gr': q.get('gr', [''])[0][:32],
                'fc': int(q.get('fc', ['0'])[0]),
            }
        except Exception:
            bad += 1; continue
        if row['ua'] not in ALLOWED_UA or row['sw'] not in ALLOWED_SW or row['qt'] not in ALLOWED_QT:
            bad += 1; continue
        if not (0 <= row['fa'] <= 240 and 0 <= row['f5'] <= 2000 and 0 <= row['w'] <= 200):
            bad += 1; continue
        rows.append(row)
    return rows, bad, skipped_probe


def pct(vals, p):
    if not vals:
        return 0
    s = sorted(vals)
    return s[min(len(s) - 1, int(len(s) * p))]


def group_stats(rows, key_fn):
    buckets = collections.defaultdict(list)
    for r in rows:
        buckets[key_fn(r)].append(r)
    out = []
    for k, arr in sorted(buckets.items(), key=lambda kv: (-len(kv[1]), str(kv[0]))):
        fps = [x['fa'] for x in arr]
        f5 = [x['f5'] for x in arr]
        f9 = [x['f9'] for x in arr if x['f9'] > 0]
        lf = [x['lf'] for x in arr]
        dpr = [x['d'] for x in arr]
        lt30 = sum(1 for x in fps if x < 30)
        ge50 = sum(1 for x in fps if x >= 50)
        ge58 = sum(1 for x in fps if x >= 58)
        out.append({
            'key': k, 'n': len(arr),
            'fps_p10': pct(fps, 0.10), 'fps_p50': pct(fps, 0.50), 'fps_avg': round(sum(fps) / len(fps), 1),
            'f5_p50': pct(f5, 0.50), 'f9_p50': pct(f9, 0.50) if f9 else 0,
            'lf_avg': round(sum(lf) / len(lf), 1),
            'dpr_avg': round(sum(dpr) / len(dpr), 2),
            'lt30_pct': round(lt30 * 100 / len(arr), 1),
            'ge50_pct': round(ge50 * 100 / len(arr), 1),
            'ge58_pct': round(ge58 * 100 / len(arr), 1),
        })
    return out


def render_md(rows, bad, skipped_probe, src_label):
    lines = [
        f'# 匿名帧率汇总报告（北京时间 {bj_now()}）',
        '',
        f'- 来源：{src_label}（不含 IP / Cookie / 原始日志）',
        f'- 有效样本：**{len(rows)}** 条（忽略异常 {bad} 条，验证探针 {skipped_probe} 条）',
        '',
    ]
    if not rows:
        lines.append('> 暂无有效样本。')
        return '\n'.join(lines) + '\n'

    def add_tbl(title, key_title, stats):
        if not stats:
            return
        lines.append(f'## {title}')
        lines.append(f'| {key_title} | 样本 | FPS P10 | FPS P50 | FPS 均 | P95(ms) | P99(ms) | 长帧均(>33ms) | 均DPR | <30% | ≥58% |')
        lines.append('|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
        for s in stats:
            f9s = str(s['f9_p50']) if s['f9_p50'] else '-'
            lines.append(f"| {s['key']} | {s['n']} | {s['fps_p10']} | {s['fps_p50']} | {s['fps_avg']} | {s['f5_p50']} | {f9s} | {s['lf_avg']} | {s['dpr_avg']} | {s['lt30_pct']}% | {s['ge58_pct']}% |")
        lines.append('')

    # D27 WebGL 灰度放量判定摘要
    gl0 = [r for r in rows if r['gl'] == 0]
    gl1 = [r for r in rows if r['gl'] == 1]
    gl2 = [r for r in rows if r['gl'] == 2]
    gl_tried = len(gl1) + len(gl2)
    fb_rate = round(len(gl2) * 100.0 / gl_tried, 2) if gl_tried else 0.0
    avg_2d = round(sum(r['fa'] for r in gl0) / len(gl0), 1) if gl0 else 0.0
    avg_gl = round(sum(r['fa'] for r in gl1) / len(gl1), 1) if gl1 else 0.0
    lines.append('## WebGL 灰度放量判定（D27）')
    lines.append(f'- 2D 组：{len(gl0)} 条（均帧 **{avg_2d}**） | GL 生效组：{len(gl1)} 条（均帧 **{avg_gl}**） | GL 退回 2D：{len(gl2)} 条（退回率 **{fb_rate}%**，门槛 <5%）')
    if gl2:
        reasons = collections.Counter(r['gr'] or 'unknown' for r in gl2)
        lines.append('- 退回原因分布：' + '，'.join(f'`{k}`×{v}' for k, v in reasons.most_common(6)))
    if gl_tried >= 10 and gl0:
        ok = (avg_gl >= avg_2d) and (fb_rate < 5.0)
        lines.append(f'- 放量建议：**{"可升一档" if ok else "暂缓/回退"}**（GL 均帧 {avg_gl} vs 2D {avg_2d}，退回率 {fb_rate}%）')
    else:
        lines.append('- 放量建议：样本尚不足（需 GL 组 ≥ 10 条后再判定）。')
    lines.append('')

    gl_lbl = {0: '2D', 1: 'WebGL', 2: 'GL回退2D'}
    add_tbl('按渲染器（GL vs 2D）', '渲染器', group_stats(rows, lambda r: gl_lbl.get(r['gl'], str(r['gl']))))
    add_tbl('按版本与入口（UA 类）', '版本 / 入口', group_stats(rows, lambda r: f"{r['v']} / {r['ua']}"))
    add_tbl('按波次档', '波次', group_stats(rows, lambda r: 'W15+' if r['w'] >= 15 else ('W10-14' if r['w'] >= 10 else ('W5-9' if r['w'] >= 5 else 'W1-4'))))
    add_tbl('按入口 × 波次 15+（60fps 验收线）', '入口', group_stats([r for r in rows if r['w'] >= 15], lambda r: r['ua']))
    add_tbl('按刷新率与画质档', 'Hz / 画质', group_stats(rows, lambda r: f"{r['hz']}Hz / {r['qt'] or '-'}"))
    ch_rows = [r for r in rows if r['ch']]
    if ch_rows:
        add_tbl('按角色', '角色', group_stats(ch_rows, lambda r: r['ch']))
    add_tbl('按硬件粗档（CPU核 / 内存GB / 屏宽）', '硬件档', group_stats(rows, lambda r: f"c{r['c']}/m{r['m']}/{r['sw']}"))
    return '\n'.join(lines) + '\n'


def fetch_ssh_lines(secrets_dir, remote_log='/var/log/nginx/potato_perf.log'):
    env_p = pathlib.Path(secrets_dir) / 'deploy_server.env'
    key_p = pathlib.Path(secrets_dir) / 'deploy_server_key'
    kh_p = pathlib.Path(secrets_dir) / 'known_hosts'
    if not env_p.exists() or not key_p.exists():
        sys.exit('缺少凭据文件（需 SECRETS 目录内含 deploy_server.env 与 deploy_server_key）')
    env = {}
    for line in env_p.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        k, v = line.split('=', 1)
        env[k.strip()] = v.strip().strip('"').strip("'")
    host, port = env.get('SRV_HOST', ''), env.get('SRV_PORT', '22')
    if not host:
        sys.exit('deploy_server.env 缺少 SRV_HOST')
    cmd = [
        'ssh', '-i', str(key_p), '-p', str(port),
        '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes',
        '-o', f'UserKnownHostsFile={kh_p}',
        f'root@{host}',
        f'test -r {remote_log} && tail -n 50000 {remote_log} || true'
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if res.returncode != 0:
        sys.exit(f'SSH 拉取失败（exit {res.returncode}）')
    return res.stdout.splitlines()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--file', help='本地 potato_perf.log 路径')
    ap.add_argument('--ssh', action='store_true', help='通过 SSH 只读拉取 <HOST>:/var/log/nginx/potato_perf.log')
    ap.add_argument('--days', type=int, default=7, help='只看最近 N 天（0=全部）')
    ap.add_argument('--out', help='输出 Markdown 路径（不传则打印到标准输出）')
    a = ap.parse_args()
    if bool(a.file) == bool(a.ssh):
        ap.error('请二选一：--file 或 --ssh')
    since_iso = None
    if a.days and a.days > 0:
        dt = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))) - datetime.timedelta(days=a.days)
        since_iso = dt.strftime('%Y-%m-%dT%H:%M:%S')
    if a.file:
        lines = pathlib.Path(a.file).read_text(encoding='utf-8', errors='ignore').splitlines()
        src_label = f'本地文件 `{pathlib.Path(a.file).name}`'
    else:
        sec = os.environ.get('SECRETS', str(pathlib.Path.home() / '.tudou_secrets'))
        lines = fetch_ssh_lines(sec)
        src_label = f'<HOST>（最近 {a.days} 天）'
    rows, bad, skipped_probe = parse_lines(lines, since_iso=since_iso)
    md = render_md(rows, bad, skipped_probe, src_label)
    if a.out:
        op = pathlib.Path(a.out)
        op.parent.mkdir(parents=True, exist_ok=True)
        op.write_text(md, encoding='utf-8')
        print(f'已写入 {op}（有效 {len(rows)} 条，忽略异常 {bad} 条，探针 {skipped_probe} 条）')
    else:
        print(md)


if __name__ == '__main__':
    main()
