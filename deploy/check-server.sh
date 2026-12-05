#!/usr/bin/env bash
# Read-only look at a server before installing JabJob: changes nothing.
#   sudo deploy/check-server.sh
cd "$(dirname "$0")"; . ./lib.sh
echo "== System";   . /etc/os-release 2>/dev/null && echo "$PRETTY_NAME"; nproc | sed 's/^/CPUs: /'
free -h | awk 'NR<=3'
echo; echo "== Disk"; df -h / | tail -1
echo; echo "== Using ports 80 and 443 (web server already running?)"
for p in 80 443 8480; do
  if port_busy $p; then echo "port $p: used by $(who_listens $p)"; else echo "port $p: free"; fi
done
echo "(80/443 used: install.sh runs JabJob behind that web server on 8480; 8480 used: set JABJOB_LOCAL_PORT)"
echo; echo "== Web servers installed on the host"
for s in nginx caddy apache2 httpd traefik; do command -v $s >/dev/null && echo "$s: $(systemctl is-active $s 2>/dev/null || echo '?')"; done
echo; echo "== Docker"
if command -v docker >/dev/null; then
  docker --version; docker compose version 2>/dev/null || echo "docker compose plugin: missing"
  docker ps --format 'table {{.Names}}\t{{.Image}}\t{{.Ports}}'
else echo "not installed"; fi
echo; echo "== Firewall"; (ufw status 2>/dev/null || echo "ufw not installed") | head -15
