#!/usr/bin/env bash
set -euo pipefail

REMOTE_HOST="${REMOTE_HOST:-rpi_coffee}"
REMOTE_DIR="${REMOTE_DIR:-/home/svab/coffee}"
SERVICE_NAME="${SERVICE_NAME:-my_coffee}"
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

if [[ ! -f "$SCRIPT_DIR/.env" ]]; then
    echo "Missing $SCRIPT_DIR/.env. Create it from .env.example and set VACUUM_TOKEN." >&2
    exit 1
fi

echo "Preparing $REMOTE_HOST:$REMOTE_DIR"
ssh "$REMOTE_HOST" "mkdir -p '$REMOTE_DIR'"
scp "$SCRIPT_DIR/coffee_server.py" "$SCRIPT_DIR/coffee_machine.py" "$SCRIPT_DIR/.env" \
    "$REMOTE_HOST:$REMOTE_DIR/"

ssh -t "$REMOTE_HOST" "REMOTE_DIR='$REMOTE_DIR' SERVICE_NAME='$SERVICE_NAME' bash -s" <<'REMOTE_SCRIPT'
set -euo pipefail

sudo apt-get update
sudo apt-get install -y python3-venv python3-full python3-rpi.gpio python3-gpiozero

python3 -m venv --system-site-packages "$REMOTE_DIR/.venv"
"$REMOTE_DIR/.venv/bin/python" -m pip install --upgrade pip
"$REMOTE_DIR/.venv/bin/python" -m pip install flask requests

chmod 600 "$REMOTE_DIR/.env"

sudo tee "/etc/systemd/system/${SERVICE_NAME}.service" >/dev/null <<UNIT
[Unit]
Description=Coffee machine and vacuum proxy
After=network.target

[Service]
Type=simple
User=$(id -un)
WorkingDirectory=$REMOTE_DIR
ExecStart=$REMOTE_DIR/.venv/bin/python $REMOTE_DIR/coffee_server.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
UNIT

sudo systemctl daemon-reload
sudo systemctl enable --now "$SERVICE_NAME.service"
sudo systemctl --no-pager --full status "$SERVICE_NAME.service"
REMOTE_SCRIPT

echo "Deployment complete. Check logs with: ssh $REMOTE_HOST 'sudo journalctl -u $SERVICE_NAME -f'"
