#!/usr/bin/env bash
# 在盒子上运行：把 release_shop 部署到自有服务器。密码/密钥不在本文件里。
# 用法：./deploy.sh bootstrap   # 首次：用密码登录（读 /home/box/secrets/deploy_server.env），装公钥
#       ./deploy.sh probe       # 只读：查看服务器系统、端口、已有服务
#       ./deploy.sh install     # 首次：装 nginx/node、建用户和目录、装服务
#       ./deploy.sh release     # 每次更新：上传新版本、切换 current、重载
#       ./deploy.sh rollback    # 切回上一个版本
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
SRC="${SRC:-$HERE/../release_shop}"
SECRETS="${SECRETS:-/home/box/secrets}"   # 新会话：SECRETS=~/.tudou_secrets ./deploy.sh ...
KEY="$SECRETS/deploy_server_key"
ENVF="$SECRETS/deploy_server.env"
SRV_HOST="$(grep -E '^SRV_HOST=' "$ENVF" | cut -d= -f2- | tr -d "'\"")"
SRV_PORT="$(grep -E '^SRV_PORT=' "$ENVF" | cut -d= -f2- | tr -d "'\"")"
SRV_DOMAIN="$(grep -E '^SRV_DOMAIN=' "$ENVF" | cut -d= -f2- | tr -d "'\"" || true)"   # 可选：填入 nginx 的 __SERVER_NAME__
SRV_USER="${SRV_USER:-root}"
LISTEN="${LISTEN:-80}"   # 若 80 被占用：LISTEN=8080 ./deploy.sh install
SSHO=(-o StrictHostKeyChecking=accept-new -o ConnectTimeout=20 -p "$SRV_PORT")
r() { ssh "${SSHO[@]}" -i "$KEY" -o IdentitiesOnly=yes "$SRV_USER@$SRV_HOST" "$@"; }

case "${1:-}" in
bootstrap)
  [ -f "$KEY" ] || ssh-keygen -t ed25519 -N '' -C potato-deploy@box -f "$KEY" >/dev/null
  chmod 600 "$KEY"
  SSHPASS="$(grep -E '^SRV_PASS=' "$ENVF" | cut -d= -f2- | sed -e "s/^'//" -e "s/'$//" -e 's/^"//' -e 's/"$//')" \
    sshpass -e ssh "${SSHO[@]}" -o PreferredAuthentications=password -o PubkeyAuthentication=no -o NumberOfPasswordPrompts=1 "$SRV_USER@$SRV_HOST" \
    'umask 077; mkdir -p ~/.ssh; cat >> ~/.ssh/authorized_keys; sort -u -o ~/.ssh/authorized_keys ~/.ssh/authorized_keys; echo KEY_INSTALLED' < "$KEY.pub"
  r 'echo KEY_LOGIN_OK' ;;
probe)
  r 'set +e; cat /etc/os-release | head -3; uname -r; nproc; free -h; df -h /; echo ---ports; ss -ltnp; echo ---svc; systemctl list-units --type=service --state=running --no-pager | head -60; echo ---bins; for b in nginx apache2 caddy docker node npm; do printf "%s: " $b; command -v $b || echo -; done; echo ---fw; (ufw status 2>/dev/null; iptables -S 2>/dev/null | head -20; nft list ruleset 2>/dev/null | head -30); ls /etc/nginx/sites-enabled /etc/nginx/conf.d 2>/dev/null' ;;
install)
  r 'set -e; export DEBIAN_FRONTEND=noninteractive; apt-get update -qq; command -v nginx >/dev/null || apt-get install -y -qq nginx; 
     if ! command -v node >/dev/null || [ "$(node -p "process.versions.node.split(\".\")[0]")" -lt 18 ]; then apt-get install -y -qq nodejs; fi;
     id potato >/dev/null 2>&1 || useradd --system --no-create-home --shell /usr/sbin/nologin potato;
     mkdir -p /srv/potato/releases /srv/potato/relay'
  scp -P "$SRV_PORT" -i "$KEY" -o IdentitiesOnly=yes -q "$HERE/relay-node/server.js" "$HERE/relay-node/package.json" "$SRV_USER@$SRV_HOST:/srv/potato/relay/"
  tar -C "$HERE/relay-node" -czf - node_modules | r 'tar -C /srv/potato/relay -xzf -'
  scp -P "$SRV_PORT" -i "$KEY" -o IdentitiesOnly=yes -q "$HERE/potato-relay.service" "$SRV_USER@$SRV_HOST:/etc/systemd/system/potato-relay.service"
  sed -e "s/__LISTEN__/$LISTEN/" -e "s/__SERVER_NAME__/${SRV_DOMAIN:+$SRV_DOMAIN www.$SRV_DOMAIN}/" "$HERE/nginx-potato.conf" | r 'cat > /etc/nginx/sites-available/potato; ln -sfn /etc/nginx/sites-available/potato /etc/nginx/sites-enabled/potato'
  r 'set -e; systemctl daemon-reload; systemctl enable --now potato-relay; nginx -t && systemctl reload nginx || systemctl restart nginx; curl -s http://127.0.0.1:8787/healthz; echo' ;;
release)
  TS="$(date +%Y%m%d-%H%M%S)"; MD5="$(md5sum "$SRC/index.html" | cut -c1-32)"
  r "mkdir -p /srv/potato/releases/$TS"
  (cd "$SRC" && tar --exclude=./_merge --exclude=./shots --exclude=./preview.html --exclude='*.md' -czf - .) | r "tar -C /srv/potato/releases/$TS -xzf - && echo $MD5 > /srv/potato/releases/$TS/.md5"
  r "set -e; [ -L /srv/potato/current ] && ln -sfn \$(readlink /srv/potato/current) /srv/potato/previous || true; ln -sfn /srv/potato/releases/$TS /srv/potato/current; chown -R root:root /srv/potato/releases/$TS; chmod -R a+rX /srv/potato/releases/$TS; md5sum /srv/potato/current/index.html; systemctl reload nginx"
  echo "released $TS md5=$MD5" ;;
rollback)
  r 'set -e; P=$(readlink /srv/potato/previous); C=$(readlink /srv/potato/current); ln -sfn "$P" /srv/potato/current; ln -sfn "$C" /srv/potato/previous; systemctl reload nginx; echo "current -> $P"' ;;
*) sed -n 2,8p "$0"; exit 1 ;;
esac
