#!/bin/sh
# 每日备份 SQLite（WAL checkpoint 后复制）。由 cron 调用。
# 用法：LB_DB=... LB_BACKUP_DIR=... ./backup.sh
set -e
export LB_DB="${LB_DB:-/var/lib/tudou-lbsrv/leaderboard.db}"
export LB_BACKUP_DIR="${LB_BACKUP_DIR:-/var/backups/tudou-lbsrv}"
KEEP="${LB_BACKUP_KEEP:-14}"
mkdir -p "$LB_BACKUP_DIR"
python3 - << 'PY'
import os, sqlite3, shutil, time
from pathlib import Path
db = os.environ["LB_DB"]
dest = Path(os.environ["LB_BACKUP_DIR"])
dest.mkdir(parents=True, exist_ok=True)
ts = time.strftime("%Y%m%d")
out = dest / f"leaderboard-{ts}.db"
con = sqlite3.connect(db, timeout=10)
con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
con.close()
shutil.copy2(db, out)
print("backup", out)
PY
ls -1t "$LB_BACKUP_DIR"/leaderboard-*.db 2>/dev/null | tail -n +"$((KEEP+1))" | xargs -r rm -f
