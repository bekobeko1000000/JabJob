#!/usr/bin/env bash
# Lock the server down. Safe to run again; changes nothing it doesn't need to.
#   sudo deploy/harden.sh
#
# - Firewall (ufw): only SSH, HTTP and HTTPS come in. Ports that Docker publishes for other
#   projects (e.g. Tanaazul's 4010/8088) are handled by Docker itself and keep working.
# - fail2ban: blocks addresses that keep guessing SSH passwords.
# - Automatic security updates (unattended-upgrades).
# - SSH: password login is switched off ONLY when root already has an SSH key, so you can't
#   lock yourself out. Add your key first (see README "Security"), then run this again.
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Run as root (sudo deploy/harden.sh)"; exit 1; }
export DEBIAN_FRONTEND=noninteractive

echo "==> Installing firewall, fail2ban and automatic security updates"
apt-get update -qq
apt-get install -y -qq ufw fail2ban unattended-upgrades >/dev/null

# Firewall
SSH_PORT=$(sshd -T 2>/dev/null | awk '/^port /{print $2; exit}' || true); SSH_PORT=${SSH_PORT:-22}
ufw default deny incoming >/dev/null
ufw default allow outgoing >/dev/null
ufw allow "$SSH_PORT"/tcp >/dev/null
ufw allow 80/tcp >/dev/null
ufw allow 443/tcp >/dev/null
ufw allow 443/udp >/dev/null   # HTTP/3
# Keep open whatever other programs on this server already serve publicly (not through
# Docker), so nothing else breaks. List them and close later with: ufw delete allow <port>/tcp
if command -v ss >/dev/null; then
  for p in $(ss -Hltnp 2>/dev/null | grep -v docker-proxy | awk '$4 !~ /^(127\.|\[::1\]|::1)/ {n=split($4,a,":"); print a[n]}' | sort -un); do
    case "$p" in 22|80|443|"$SSH_PORT") ;; *)
      ufw allow "$p"/tcp >/dev/null
      echo "    kept open for another program already using it: $p ($(ss -Hltnp "( sport = :$p )" | grep -o 'users:(("[^"]*' | head -1 | cut -d'"' -f2))";;
    esac
  done
fi
ufw --force enable >/dev/null
echo "    firewall on: SSH ($SSH_PORT), 80, 443"

# fail2ban for SSH: 5 wrong tries in 10 minutes = banned for 1 hour
cat > /etc/fail2ban/jail.d/jabjob.local <<JAIL
[sshd]
enabled = true
port = $SSH_PORT
maxretry = 5
findtime = 10m
bantime = 1h
JAIL
systemctl enable --now fail2ban >/dev/null 2>&1
systemctl restart fail2ban
echo "    fail2ban on"

# Automatic security updates (no automatic reboots)
cat > /etc/apt/apt.conf.d/20auto-upgrades <<APT
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
APT
echo "    automatic security updates on"

# SSH: keys only, but never lock the owner out
if [ -s /root/.ssh/authorized_keys ] && grep -qE '^(ssh-|ecdsa-|sk-)' /root/.ssh/authorized_keys; then
  cat > /etc/ssh/sshd_config.d/10-jabjob.conf <<SSHD
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin prohibit-password
SSHD
  if sshd -t; then
    systemctl reload ssh 2>/dev/null || systemctl reload sshd
    echo "    SSH: keys only (password login off)"
  else
    rm -f /etc/ssh/sshd_config.d/10-jabjob.conf
    echo "!!  SSH config check failed; left password login as it was"
  fi
else
  echo "!!  SSH: no key in /root/.ssh/authorized_keys yet, so password login stays ON."
  echo "    Add your key (README \"Security\"), check you can log in with it, then run this again."
fi
echo "==> Done. Check: sudo ufw status && sudo fail2ban-client status sshd"
