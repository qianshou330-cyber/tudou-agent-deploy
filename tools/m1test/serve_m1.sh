#!/usr/bin/env bash
# [M1] 本机测试环境：中继 127.0.0.1:8787 + 三个站点（只听 127.0.0.1）。Ctrl+C 一起停。
#   8091 = release_bugfix1（new）  8092 = release_merged_v1（before）  8093 = release_animfw4e_titlefx2（old，线上）
set -euo pipefail
cd "$(dirname "$0")/../.."
[ -d server_deploy/relay-node/node_modules/ws ] || (cd server_deploy/relay-node && npm install --no-audit --no-fund)
RELAY_PORT=8787 node server_deploy/relay-node/server.js &
node tools/roomcap_devserver.mjs "${M1_NEW_DIR:-release_bugfix1}" 8091 8787 &
node tools/roomcap_devserver.mjs "${M1_BEFORE_DIR:-release_merged_v1}" 8092 8787 &
node tools/roomcap_devserver.mjs "${M1_OLD_DIR:-release_animfw4e_titlefx2}" 8093 8787 &
trap 'kill $(jobs -p) 2>/dev/null' EXIT INT TERM
wait
