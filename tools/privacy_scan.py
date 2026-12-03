#!/usr/bin/env python3
"""推送前隐私扫描：公开仓库必须零密钥、零服务器地址。

用法：SECRETS=~/.tudou_secrets python3 tools/privacy_scan.py [--repo .]
- 从 $SECRETS/deploy_server.env 读 SRV_HOST / SRV_PASS / SRV_DOMAIN 的值（只在内存里比对，绝不打印）；
- 从 $SECRETS/forbidden_patterns.txt 读额外禁词（每行一个，例如同机其他服务名；该文件只在本机，不进仓库）；
- 通用规则：私钥头、GitHub token、AWS key、非回环 IPv4（只查文档/脚本/配置）。
- 只扫描 git 跟踪的文件和未忽略的新文件。命中只打印「文件 + 规则名」，不打印命中内容。有命中就以退出码 1 结束。
"""
import argparse, os, pathlib, re, subprocess, sys

GENERIC = {
    'private_key': re.compile(r'-----BEGIN [A-Z ]*PRIVATE KEY-----'),
    'github_token': re.compile(r'\b(ghp|gho|ghs|ghu)_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,}'),
    'aws_key': re.compile(r'\bAKIA[0-9A-Z]{16}\b'),
}
IPV4 = re.compile(r'(?<![\d./])(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})(?![\d.])')  # 跳过 Chrome/120.0.0.0 这类版本号
IPV4_EXT = {'.md', '.sh', '.py', '.conf', '.service', '.env', '.example', '.toml', '.yml', '.yaml', '.txt'}
IPV4_OK = {'127.0.0.1', '0.0.0.0', '255.255.255.255'}


def env_values(envf):
    vals = {}
    if not envf.is_file():
        return vals
    for line in envf.read_text(errors='ignore').splitlines():
        m = re.match(r'^(SRV_HOST|SRV_PASS|SRV_DOMAIN)=(.*)$', line.strip())
        if m:
            v = m.group(2).strip().strip('"').strip("'")
            if len(v) >= 4:
                vals[m.group(1)] = v
    return vals


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--repo', default='.')
    a = ap.parse_args()
    repo = pathlib.Path(a.repo).resolve()
    sec = pathlib.Path(os.path.expanduser(os.environ.get('SECRETS', '~/.tudou_secrets')))
    exact = env_values(sec / 'deploy_server.env')
    fp = sec / 'forbidden_patterns.txt'
    if fp.is_file():
        for i, line in enumerate(fp.read_text(errors='ignore').splitlines()):
            if line.strip() and not line.startswith('#'):
                exact[f'forbidden#{i + 1}'] = line.strip()
    if not exact:
        print('[privacy_scan] 警告：没读到本机凭据文件，只做通用规则扫描', file=sys.stderr)
    files = subprocess.run(['git', '-C', str(repo), 'ls-files', '-co', '--exclude-standard', '-z'],
                           capture_output=True, check=True).stdout.decode().split('\0')
    hits = []
    for rel in filter(None, files):
        p = repo / rel
        if not p.is_file() or p.stat().st_size > 20_000_000:
            continue
        try:
            text = p.read_bytes().decode('utf-8', errors='ignore')
        except OSError:
            continue
        low = text.lower()
        for name, val in exact.items():
            if val.lower() in low:
                hits.append((rel, name))
        for name, rx in GENERIC.items():
            if rx.search(text):
                hits.append((rel, name))
        if p.suffix in IPV4_EXT or p.name.endswith('.env.example'):
            for m in IPV4.finditer(text):
                ip = m.group(0)
                if ip not in IPV4_OK and all(int(x) <= 255 for x in m.groups()) and not ip.startswith(('10.', '192.168.')):
                    hits.append((rel, 'ipv4')); break
    print(f'[privacy_scan] 扫描 {len([f for f in files if f])} 个文件，规则 {len(exact)} 条精确 + {len(GENERIC) + 1} 条通用')
    for rel, name in hits:
        print(f'  命中  {name:<14} {rel}')
    print('[privacy_scan] 结果：' + ('通过（0 命中）' if not hits else f'不通过（{len(hits)} 处）'))
    sys.exit(1 if hits else 0)


if __name__ == '__main__':
    main()
