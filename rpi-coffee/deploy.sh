#!/usr/bin/env bash
set -euo pipefail

REMOTE_HOST="${REMOTE_HOST:-rpi_coffee}"
REMOTE_DIR="${REMOTE_DIR:-/home/svab/coffee}"
SERVICE_NAME="${SERVICE_NAME:-my_coffee}"
MCP_SERVICE_NAME="${MCP_SERVICE_NAME:-coffee-mcp}"
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

if [[ ! -f "$SCRIPT_DIR/.env" ]]; then
    echo "Missing $SCRIPT_DIR/.env. Create it from .env.example and set VACUUM_TOKEN." >&2
    exit 1
fi

echo "Preparing $REMOTE_HOST:$REMOTE_DIR"
ssh "$REMOTE_HOST" "mkdir -p '$REMOTE_DIR'"
scp -O "$SCRIPT_DIR/coffee_server.py" "$SCRIPT_DIR/coffee_machine.py" "$SCRIPT_DIR/.env" \
    "$SCRIPT_DIR/coffee_mcp_server.py" \
    "$REMOTE_HOST:$REMOTE_DIR/"

ssh -t "$REMOTE_HOST" "REMOTE_DIR='$REMOTE_DIR' SERVICE_NAME='$SERVICE_NAME' MCP_SERVICE_NAME='$MCP_SERVICE_NAME' bash -s" <<'REMOTE_SCRIPT'
set -euo pipefail

sudo apt-get update
sudo apt-get install -y python3-venv python3-full python3-rpi.gpio python3-gpiozero

PYTHON_VERSION="$(python3 -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')"
if ! python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)'; then
    echo "MCP requires Python 3.11 or newer; found Python $PYTHON_VERSION." >&2
    exit 1
fi

python3 -m venv --upgrade --system-site-packages "$REMOTE_DIR/.venv"
"$REMOTE_DIR/.venv/bin/python" -m pip install --upgrade pip
"$REMOTE_DIR/.venv/bin/python" -m pip install flask requests

python3 -m venv --upgrade "$REMOTE_DIR/.venv-miio"
"$REMOTE_DIR/.venv-miio/bin/python" -m pip install --upgrade pip
"$REMOTE_DIR/.venv-miio/bin/python" -m pip install python-miio 'click==8.0.0'

python3 -m venv --upgrade "$REMOTE_DIR/.venv-mcp"
"$REMOTE_DIR/.venv-mcp/bin/python" -m pip install --upgrade pip
"$REMOTE_DIR/.venv-mcp/bin/python" -m pip install 'mcp>=2,<3'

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

sudo tee "/etc/systemd/system/${MCP_SERVICE_NAME}.service" >/dev/null <<UNIT
[Unit]
Description=Coffee machine MCP HTTP server
After=network-online.target ${SERVICE_NAME}.service
Wants=network-online.target

[Service]
Type=simple
User=$(id -un)
WorkingDirectory=$REMOTE_DIR
ExecStart=$REMOTE_DIR/.venv-mcp/bin/python $REMOTE_DIR/coffee_mcp_server.py
Environment=PYTHONUNBUFFERED=1
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
UNIT

sudo systemctl daemon-reload
sudo systemctl enable "$SERVICE_NAME.service" "$MCP_SERVICE_NAME.service"
sudo systemctl restart "$SERVICE_NAME.service"
sudo systemctl restart "$MCP_SERVICE_NAME.service"
sudo systemctl --no-pager --full status "$SERVICE_NAME.service"
sudo systemctl --no-pager --full status "$MCP_SERVICE_NAME.service"
REMOTE_SCRIPT

echo "Deployment complete. Logs: ssh $REMOTE_HOST 'sudo journalctl -u $SERVICE_NAME -f'"
echo "MCP logs: ssh $REMOTE_HOST 'sudo journalctl -u $MCP_SERVICE_NAME -f'"
