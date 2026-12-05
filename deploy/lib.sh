# Shared by the deploy scripts: the docker compose command for this install.
# With JABJOB_BEHIND_PROXY=1 in deploy/.env, JabJob's Caddy listens only on
# 127.0.0.1:8480 (plain HTTP) and the server's existing web server forwards
# api.jabjobs.com to it, so other sites on ports 80/443 keep working.
DEPLOY=${DEPLOY:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)}
COMPOSE="docker compose -f $DEPLOY/docker-compose.prod.yml"
if [ -f "$DEPLOY/.env" ] && grep -q '^JABJOB_BEHIND_PROXY=1' "$DEPLOY/.env"; then
  COMPOSE="$COMPOSE -f $DEPLOY/docker-compose.behind-proxy.yml"
fi
COMPOSE="$COMPOSE --env-file $DEPLOY/.env"

# port_busy PORT: something (a host web server or a Docker container) listens on PORT
port_busy() {
  local hex; hex=$(printf ':%04X ' "$1")
  awk -v h="$hex" '$4=="0A" && index($2" ", h) {f=1} END {exit !f}' /proc/net/tcp /proc/net/tcp6 2>/dev/null && return 0
  docker ps --format '{{.Ports}}' 2>/dev/null | grep -Eq "(:|^)$1->" && return 0
  return 1
}
# who_listens PORT: name of the program or container on PORT, for messages
who_listens() {
  local w=""
  command -v ss >/dev/null && w=$(ss -Hltnp "( sport = :$1 )" 2>/dev/null | grep -o 'users:(("[^"]*' | head -1 | cut -d'"' -f2)
  local c; c=$(docker ps --format '{{.Names}} {{.Ports}}' 2>/dev/null | grep -E "(:|^)$1->" | awk '{print $1}' | head -1)
  [ -n "$c" ] && w="Docker container $c"
  echo "${w:-unknown program}"
}
