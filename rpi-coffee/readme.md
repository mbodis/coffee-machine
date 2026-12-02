# Raspberry Pi coffee machine and vacuum

The Raspberry Pi runs a Flask server inside a De’Longhi coffee machine. It controls the coffee machine, watches the physical button on GPIO 21, and sends room-cleaning commands to a Roborock vacuum. A separate MCP server exposes these actions to AI clients over the home network.

## Requirements

- Raspberry Pi OS with SSH enabled and network access
- Python 3
- A local SSH alias named `rpi_coffee` for `svab@192.168.0.155`
- `rpi-coffee/.env` containing the Roborock token

The `.env` file is intentionally ignored by Git. Create it from the example and add your token:

```bash
cd rpi-coffee
cp .env.example .env
```

Edit `.env` so it contains:

```dotenv
VACUUM_TOKEN=your_roborock_token
```

Keep the real token private. The deploy script copies this file to `/home/svab/coffee/.env` and restricts it to the owner.

## Deployment

From the repository root, run:

```bash
./rpi-coffee/deploy.sh
```

The script copies the Flask and MCP files plus `.env` to the Pi, installs dependencies into three virtual environments, and enables and restarts `my_coffee.service` and `coffee-mcp.service`.

- `.venv` runs the Flask service with access to the Pi's system GPIO packages.
- `.venv-miio` contains `python-miio` and `click==8.0.0`. Flask launches `.venv-miio/bin/miiocli` for Roborock commands, so the Click pin applies only to the CLI. [python-miio issue #2030](https://github.com/rytilahti/python-miio/issues/2030)
- `.venv-mcp` runs the MCP service. The Pi's system Python must be 3.11 or newer for the MCP SDK.

The script uses these defaults:

| Variable | Default | Purpose |
| --- | --- | --- |
| `REMOTE_HOST` | `rpi_coffee` | SSH host or alias |
| `REMOTE_DIR` | `/home/svab/coffee` | Application directory on the Pi |
| `SERVICE_NAME` | `my_coffee` | systemd service name |
| `MCP_SERVICE_NAME` | `coffee-mcp` | MCP systemd service name |

Override them for a single run if needed:

```bash
REMOTE_HOST=rpi_coffee REMOTE_DIR=/home/svab/coffee SERVICE_NAME=my_coffee ./rpi-coffee/deploy.sh
```

The SSH user needs permission to run `sudo` for package installation and systemd configuration. SSH key authentication is recommended.

## Flask service operations

Run these from your computer:

```bash
ssh rpi_coffee 'sudo systemctl status my_coffee'
ssh rpi_coffee 'sudo systemctl restart my_coffee'
ssh rpi_coffee 'sudo journalctl -u my_coffee -f'
ssh rpi_coffee 'sudo systemctl status coffee-mcp'
ssh rpi_coffee 'sudo journalctl -u coffee-mcp -f'
```

## Flask HTTP routes

The Flask server listens on port `8090`:

| Method | Path | Action |
| --- | --- | --- |
| `GET` | `/ping` | Health check; returns `coffee pong` |
| `GET` | `/coffee` | Runs the coffee-making sequence |
| `GET` | `/vacuum/living-room` | Cleans segment 17 |
| `GET` | `/vacuum/hallway` | Cleans segment 19 |
| `GET` | `/vacuum/kids-room` | Cleans segment 1 |
| `GET` | `/vacuum/bedroom` | Cleans segment 18 |
| `GET` | `/vacuum/workshop` | Cleans segment 16 |
| `GET` | `/vacuum/atelier` | Cleans segment 3 |
| `GET` | `/proxy?host=…&bearer=…` | Fetches the given URL with a Bearer authorization header |

Example health check from your computer:

```bash
curl http://192.168.0.155:8090/ping
```

## MCP server

`coffee_mcp_server.py` exposes the Flask API as MCP tools over Streamable HTTP on port `8091`. It calls Flask through `127.0.0.1:8090`; it does not control GPIO or the Roborock token directly.

The tools are:

| MCP tool | Action |
| --- | --- |
| `check_coffee_machine` | Checks the Flask health endpoint |
| `make_coffee` | Starts one coffee cycle |
| `clean_vacuum_living_room` | Starts cleaning segment 17 |
| `clean_vacuum_hallway` | Starts cleaning segment 19 |
| `clean_vacuum_kids_room` | Starts cleaning segment 1 |
| `clean_vacuum_bedroom` | Starts cleaning segment 18 |
| `clean_vacuum_workshop` | Starts cleaning segment 16 |
| `clean_vacuum_atelier` | Starts cleaning segment 3 |

The MCP SDK requires Python 3.11 or newer. `deploy.sh` checks the Pi's system Python, creates `.venv-mcp`, and installs the MCP SDK directly into it. The MCP server uses this environment separately from Flask; the script also writes its own systemd unit.

The MCP endpoint is `http://192.168.0.155:8091/mcp`. Configure Codex or another MCP client to use that Streamable HTTP URL. The MCP service has no authentication and is intended for the trusted home network only; do not forward port `8091` from the router.

## Troubleshooting

- Check Flask logs with `ssh rpi_coffee 'sudo journalctl -u my_coffee -n 100 --no-pager'`.
- Check MCP logs with `ssh rpi_coffee 'sudo journalctl -u coffee-mcp -n 100 --no-pager'`.
- If a vacuum route reports a missing token, verify `/home/svab/coffee/.env` contains `VACUUM_TOKEN=...`, then restart `my_coffee.service`.
- If GPIO imports fail, confirm deployment installed `python3-rpi.gpio` and `python3-gpiozero`; the Flask virtual environment is created with `--system-site-packages` to use these OS packages.
