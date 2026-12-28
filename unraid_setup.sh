#!/bin/bash
# Runs the dashboard and the 10-minute checks on Unraid, reachable only through Tailscale.
# Run in the Unraid terminal. Safe to run again: it keeps your key and settings.
set -euo pipefail

REPO=Skyexodus/ozbargain-alert
DIR=${OZB_DIR:-/mnt/user/appdata/ozb-alert}

mkdir -p "$DIR/app" "$DIR/ssh"
chmod 700 "$DIR/ssh"

echo "Building..."
docker build -q -t ozb-alert - >/dev/null <<'DOCKERFILE'
FROM python:3.13-alpine
RUN apk add --no-cache git openssh-client
ENV GIT_SSH_COMMAND="ssh -i /ssh/key -o IdentitiesOnly=yes -o UserKnownHostsFile=/ssh/known_hosts -o StrictHostKeyChecking=accept-new" \
    GIT_AUTHOR_NAME=ozb-alert GIT_AUTHOR_EMAIL=ozb-alert@localhost \
    GIT_COMMITTER_NAME=ozb-alert GIT_COMMITTER_EMAIL=ozb-alert@localhost PYTHONUTF8=1
WORKDIR /app
EXPOSE 8765
CMD ["python", "ozb_alert.py", "dashboard", "--no-open", "--host", "0.0.0.0"]
DOCKERFILE

in_container() { docker run --rm -v "$DIR/app:/app" -v "$DIR/ssh:/ssh" ozb-alert "$@"; }

# A key that only works for this one GitHub project
[ -f "$DIR/ssh/key" ] || in_container ssh-keygen -q -t ed25519 -N "" -C ozb-alert-unraid -f /ssh/key

can_write() { in_container git push -q --dry-run origin HEAD:refs/heads/access-test 2>/dev/null; }

until { [ -d "$DIR/app/.git" ] || in_container git clone -q "git@github.com:$REPO.git" . 2>/dev/null; } && can_write; do
  echo
  echo "Add this key on GitHub:"
  echo "  1. Open https://github.com/$REPO/settings/keys/new"
  echo "  2. Title: Unraid. Paste this whole line as the key:"
  echo
  cat "$DIR/ssh/key.pub"
  echo
  echo "  3. Tick 'Allow write access', then click 'Add key'."
  read -rp "Press Enter when done (Ctrl+C to stop)... "
  in_container git ls-remote "git@github.com:$REPO.git" HEAD >/dev/null || echo "GitHub refused the key (reason above)."
done
echo "GitHub access works."

if [ ! -f "$DIR/app/.telegram" ]; then
  echo
  echo "Telegram details (in the .telegram file in the project folder on your PC):"
  read -rsp "  token (won't show as you paste): " token; echo
  read -rp "  chat_id: " chat
  [[ $token =~ ^[0-9]+:[A-Za-z0-9_-]+$ && $chat =~ ^-?[0-9]+$ ]] || { echo "That doesn't look right. Run this again."; exit 1; }
  (umask 077; printf '{"token": "%s", "chat_id": "%s"}\n' "$token" "$chat" > "$DIR/app/.telegram")
fi

docker rm -f ozb-alert >/dev/null 2>&1 || true
# 127.0.0.1: not reachable from your home network, because the dashboard has no login. Tailscale is the only way in.
docker run -d --name ozb-alert --restart unless-stopped -p 127.0.0.1:8765:8765 \
  -v "$DIR/app:/app" -v "$DIR/ssh:/ssh" ozb-alert >/dev/null

for _ in $(seq 30); do
  curl -fsS -o /dev/null http://127.0.0.1:8765/ 2>/dev/null && break
  sleep 1
done
curl -fsS -o /dev/null http://127.0.0.1:8765/ || { echo "The dashboard didn't start:"; docker logs --tail 20 ozb-alert; exit 1; }
echo "The dashboard is running."

if ! command -v tailscale >/dev/null; then
  echo "Now install the Tailscale plugin from Unraid's Apps tab, sign in, and run this again."
  exit 0
fi
tailscale serve --bg --https=8443 8765
echo
echo "Done. Open the https://...ts.net:8443 address above on a device signed in to your Tailscale."
