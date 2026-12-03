#!/bin/bash
# [CF_ROOMCAP] 起本地 CF 中继（wrangler dev --local，4262/调试口 4263）+ 静态转发（4261），在浏览器锁里跑排队演示，然后按记下的 PID 关掉。
set -u
G=/workspace/share/uploaded_game; OUT=${RC_OUT:-$G/gaps/cf_roomcap}; PIDLOG=/tmp/cf_roomcap_pids.log
SITE=/tmp/cf_roomcap_site
rm -rf "$SITE" /tmp/cf_roomcap_state_e2e && cp -r "$G/stack_final/4_save_album" "$SITE"
echo "site copy index.html md5: $(md5sum < "$SITE/index.html" | cut -c1-32) (源 $(md5sum < "$G/stack_final/4_save_album/index.html" | cut -c1-32))"
cd "$G/cf_roomcap"
setsid env WRANGLER_SEND_METRICS=false NO_COLOR=1 ./node_modules/.bin/wrangler dev --local --config wrangler.toml --name potatobro-rooms-cfrc-local --ip 127.0.0.1 --port 4262 --inspector-port 4263 --persist-to /tmp/cf_roomcap_state_e2e --var ROOMCAP_STATS:1 --show-interactive-dev-session=false > "$OUT/logs/wrangler_e2e.log" 2>&1 &
WP=$!; echo "$(date) e2e start wrangler pgid=$WP" >> $PIDLOG
node "$G/tools/roomcap_devserver.mjs" "$SITE" 4261 4262 > "$OUT/logs/devserver_e2e.log" 2>&1 &
DP=$!; echo "$(date) e2e start devserver pid=$DP" >> $PIDLOG
for i in $(seq 1 150); do curl -sf 127.0.0.1:4261/stats >/dev/null && break; sleep 0.2; done
cd "$G"
RC_OUT="$OUT" flock /tmp/potato_browser.lock python3 tools/cf_roomcap_e2e_queue.py; RC=$?
kill $DP; kill -TERM -$WP; sleep 2; kill -KILL -$WP 2>/dev/null
echo "$(date) e2e stop devserver pid=$DP, wrangler pgid=$WP" >> $PIDLOG
exit $RC
