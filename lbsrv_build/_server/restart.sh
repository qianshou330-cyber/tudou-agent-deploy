#!/bin/sh
set -e
D=/workspace/share/uploaded_game/lbsrv_build/_server
ROOT=/workspace/share/uploaded_game/lbsrv_build
# only touch our processes
pkill -f "wrangler dev --port 4258 " 2>/dev/null || true
pkill -f "lbsrv_build/server/lb_server.py" 2>/dev/null || true
sleep 1
for p in $(pgrep -f "socket-addr=entry=127.0.0.1:4258 " || true); do kill $p 2>/dev/null || true; done
sleep 1

mkdir -p "$ROOT/logs" "$ROOT/_scratch"
DB="$ROOT/_scratch/leaderboard.db"
# 本地测试密钥只放在 _scratch，不进文档
if [ ! -f "$ROOT/_scratch/lb_secret" ]; then
  python3 -c "import secrets; print(secrets.token_hex(24))" > "$ROOT/_scratch/lb_secret"
fi
SECRET=$(cat "$ROOT/_scratch/lb_secret")

cd "$D"
# wrangler 在 4258 提供静态页和 /ws；检查器尽量关掉或钉在无效口
CI=1 nohup /tmp/wrangler-pkg/node_modules/.bin/wrangler dev --port 4258 --ip 127.0.0.1 --inspector-port 0 \
  > "$D/wrangler.log" 2>&1 &
echo $! > "$D/wrangler.pid"

for i in $(seq 1 50); do
  c=$(curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:4258/after/ || true)
  [ "$c" = 200 ] && break
  sleep 1
done
c=$(curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:4258/after/ || true)
[ "$c" = 200 ] || { echo "wrangler FAIL $c"; tail -40 "$D/wrangler.log"; exit 1; }

# 4257：API + 反代到 wrangler
export LB_HOST=127.0.0.1
export LB_PORT=4257
export LB_DB="$DB"
export LB_CITIES="$ROOT/server/cities.json"
export LB_SITE=
export LB_SECRET="$SECRET"
export LB_ALLOW_TEST=1
export LB_TRUST_PROXY=0
export LB_UPSTREAM=127.0.0.1:4258
nohup python3 "$ROOT/server/lb_server.py" > "$ROOT/logs/lb_preview.log" 2>&1 &
echo $! > "$D/api.pid"

for i in $(seq 1 30); do
  c=$(curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:4257/api/lb/health || true)
  [ "$c" = 200 ] && break
  sleep 0.3
done
c=$(curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:4257/after/ || true)
h=$(curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:4257/api/lb/health || true)
echo "preview after=$c health=$h"
[ "$c" = 200 ] && [ "$h" = 200 ] || { echo FAIL; tail -30 "$ROOT/logs/lb_preview.log"; exit 1; }
echo up 4257
