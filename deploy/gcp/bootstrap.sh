#!/usr/bin/env bash
# PowerChannel Online on a small always-on Linux VM (made for a Google Cloud
# e2-micro running Debian, works on any Debian/Ubuntu box with systemd).
#
# Run it as your normal user on the VM (not root), from an interactive SSH
# session. It is safe to run again: every step skips what is already done.
#
#   bash bootstrap.sh                 # profile at ~/engineering.json, or paste it
#   PROFILE=~/x.json bash bootstrap.sh
#
# What it does:
#   1. installs python3-venv, git, curl and Tailscale
#   2. installs PowerChannel from GitHub into ~/.powerchannel-online/venv
#   3. puts the (non-secret) bot profile at ~/.powerchannel-online/engineering.json
#   4. asks for the bot token at a hidden prompt and stores it 0600 (never printed)
#   5. creates the HTTP server secret 0600 (never printed; see the end for how to read it)
#   6. joins your tailnet and opens a Tailscale Funnel on 443 -> 127.0.0.1:8765
#   7. installs and starts a systemd service that restarts on failure and at boot
#   8. checks https://<machine>.<tailnet>.ts.net/health and prints the connector URL
#
# Secrets: the token goes only through getpass; the secret is only written to a
# file. Nothing here passes them as arguments or echoes them, so they stay out
# of shell history, `ps`, journald and this terminal's scrollback.
set -euo pipefail

REPO="${REPO:-https://github.com/CynaCons/PowerChannel}"
REF="${REF:-feat/telegram-transport-mvp}"
TS_HOSTNAME="${TS_HOSTNAME:-powerchannel}"
PORT="${PORT:-8765}"
PROFILE="${PROFILE:-$HOME/engineering.json}"
SERVICE=powerchannel-online

DIR="$HOME/.powerchannel-online"
VENV="$DIR/venv"
PY="$VENV/bin/python"
DEST_PROFILE="$DIR/engineering.json"

say() { printf '\n\033[1m==> %s\033[0m\n' "$*"; }
die() { printf '\nerror: %s\n' "$*" >&2; exit 1; }

[ "$(id -u)" -ne 0 ] || die "run this as your normal user, not root (it uses sudo where needed)"
[ -t 0 ] || die "run this from an interactive terminal: it asks for the bot token at a hidden prompt"
command -v systemctl >/dev/null || die "this needs a systemd-based Linux"

say "1/8 System packages"
if ! command -v git >/dev/null || ! python3 -c 'import venv, ensurepip' 2>/dev/null || ! command -v curl >/dev/null; then
  sudo apt-get update -qq
  sudo apt-get install -y -qq python3-venv python3-pip git curl ca-certificates >/dev/null
fi
python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))' || die "Python 3.10+ is needed"
if ! command -v tailscale >/dev/null; then
  curl -fsSL https://tailscale.com/install.sh | sh
fi
# 1 GB of RAM is enough to run the server; a small swap file keeps pip and apt
# from being killed on an e2-micro.
# (/proc/swaps, not swapon: /sbin is not on a normal user's PATH on Debian.)
if [ "$(tail -n +2 /proc/swaps | wc -l)" -eq 0 ] && [ ! -e /swapfile ]; then
  sudo fallocate -l 1G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile >/dev/null
  sudo swapon /swapfile && echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab >/dev/null
fi

say "2/8 PowerChannel from $REPO@$REF"
mkdir -p "$DIR" && chmod 700 "$DIR"
[ -x "$PY" ] || python3 -m venv "$VENV"
"$PY" -m pip install -q --upgrade pip
"$PY" -m pip install -q --upgrade --force-reinstall --no-deps "git+$REPO@$REF"
"$PY" -m pip install -q "git+$REPO@$REF"
"$PY" -m powerchannel.telegram --help >/dev/null

say "3/8 Bot profile"
if [ ! -s "$DEST_PROFILE" ]; then
  if [ -s "$PROFILE" ]; then
    cp "$PROFILE" "$DEST_PROFILE"
  else
    echo "No profile at $PROFILE."
    echo "Paste the whole contents of engineering.json (it holds no token)."
    echo "It is read as soon as the pasted text is complete JSON; press Enter if it waits."
    python3 -c '
import json, sys
text = ""
for line in sys.stdin:
    text += line
    try:
        json.loads(text)
    except ValueError:
        continue
    open(sys.argv[1], "w").write(text)
    break
else:
    sys.exit("The pasted text never became complete JSON.")
' "$DEST_PROFILE"
  fi
  chmod 600 "$DEST_PROFILE"
fi
"$PY" -c 'import json,sys; d=json.load(open(sys.argv[1])); print("profile:", d.get("agent"), "on channel", d.get("channel"))' "$DEST_PROFILE" \
  || { rm -f "$DEST_PROFILE"; die "that is not valid profile JSON; run again"; }

say "4/8 Bot token"
if "$PY" -m powerchannel.telegram status --profile "$DEST_PROFILE" >/dev/null 2>&1; then
  echo "Token already stored and the group is reachable."
else
  echo "Paste the ENGINEERING bot token. Nothing is shown while you type or paste."
  "$PY" -m powerchannel.telegram configure --profile "$DEST_PROFILE"
  "$PY" -m powerchannel.telegram status --profile "$DEST_PROFILE" >/dev/null \
    || die "the token is stored but the Telegram group is not reachable; check the bot is still in the group"
  echo "Telegram group reachable."
fi

say "5/8 HTTP server secret"
"$PY" - <<'EOF'
from powerchannel.telegram import ROOT
from powerchannel.telegram_http import create_secret, secret_path
_, created = create_secret(ROOT)
print(("Created" if created else "Kept the existing") + f" secret in {secret_path(ROOT)} (not shown).")
EOF

say "6/8 Tailscale and Funnel"
if ! tailscale status >/dev/null 2>&1; then
  echo "Open the login link below in your browser and approve this machine."
  sudo tailscale up --hostname="$TS_HOSTNAME"
fi
DNS="$(tailscale status --json | "$PY" -c 'import json,sys; print(json.load(sys.stdin)["Self"]["DNSName"].rstrip("."))')"
[ -n "$DNS" ] || die "could not read this machine's tailnet name"
PUBLIC="https://$DNS"
echo "Public origin: $PUBLIC"
# If Funnel is not yet allowed on your tailnet, this prints a link to allow it
# and waits until you do.
sudo tailscale funnel --bg "$PORT"

say "7/8 systemd service"
sudo tee "/etc/systemd/system/$SERVICE.service" >/dev/null <<EOF
[Unit]
Description=PowerChannel Online (engineering bot, HTTP for claude.ai)
Wants=network-online.target tailscaled.service
After=network-online.target tailscaled.service

[Service]
User=$USER
WorkingDirectory=$DIR
ExecStart=$PY -m powerchannel.telegram serve --profile $DEST_PROFILE --http --public-url $PUBLIC --port $PORT
Restart=always
RestartSec=5
NoNewPrivileges=true
PrivateTmp=true

[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload
sudo systemctl enable "$SERVICE" >/dev/null 2>&1
sudo systemctl restart "$SERVICE"

say "8/8 Checks"
ok_local=""
for _ in $(seq 1 20); do
  if curl -fsS "http://127.0.0.1:$PORT/health" >/dev/null 2>&1; then ok_local=1; break; fi
  sleep 1
done
[ -n "$ok_local" ] || { sudo journalctl -u "$SERVICE" -n 30 --no-pager; die "the server did not come up locally"; }
echo "Local /health: ok"
ok_public=""
for _ in $(seq 1 60); do   # public DNS for a new Funnel can take up to 10 minutes
  if curl -fsS --max-time 10 "$PUBLIC/health" >/dev/null 2>&1; then ok_public=1; break; fi
  sleep 10
done
if [ -n "$ok_public" ]; then echo "Public $PUBLIC/health: ok"; else echo "Public /health not answering yet (new Funnel DNS can take ~10 min). Check later: curl $PUBLIC/health"; fi

cat <<EOF

Done. PowerChannel Online runs as the '$SERVICE' service and comes back after reboots.

  Connector URL:   $PUBLIC/mcp
  Read the secret: $PY -m powerchannel.telegram http-secret
                   (prints it on THIS terminal only; type it into the PowerChannel
                   login page that claude.ai opens, never into a chat)
  Logs:            sudo journalctl -u $SERVICE -f
  Update:          run this script again

Only ONE machine may read the engineering bot. Stop every other copy of it:
the Surface stdio server and any old server on Grok bot's box.
EOF
