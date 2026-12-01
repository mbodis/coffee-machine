# Coffee machine and vacuum server

Flask server running on a Raspberry Pi installed inside a De’Longhi coffee machine. The Pi controls the coffee machine and acts as a network proxy for the Roborock vacuum, exposing both sets of routes on port `8090`. It also watches the physical button connected to GPIO 21.

## Requirements

- Raspberry Pi OS with SSH enabled and network access
- Python 3
- A local SSH alias named `rpi_coffee` that connects as `svab` to `192.168.0.155`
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

## First-time setup and deployment

From the repository root, run:

```bash
./rpi-coffee/deploy.sh
```

The script:

- Copies `coffee_server.py`, `coffee_machine.py`, and `.env` to the Pi.
- Installs the required Raspberry Pi system packages.
- Creates `/home/svab/coffee/.venv` and installs Flask and requests.
- Installs, enables, and starts the `my_coffee` systemd service.

Run it again after code changes to redeploy and restart the service.

The script uses these defaults:

| Variable | Default | Purpose |
| --- | --- | --- |
| `REMOTE_HOST` | `rpi_coffee` | SSH host or alias |
| `REMOTE_DIR` | `/home/svab/coffee` | Application directory on the Pi |
| `SERVICE_NAME` | `my_coffee` | systemd service name |

Override them for a single run if needed:

```bash
REMOTE_HOST=rpi_coffee REMOTE_DIR=/home/svab/coffee SERVICE_NAME=my_coffee ./rpi-coffee/deploy.sh
```

The SSH user needs permission to run `sudo` for package installation and systemd configuration. SSH key authentication is recommended.

## Service operations

Run these from your computer:

```bash
ssh rpi_coffee 'sudo systemctl status my_coffee'
ssh rpi_coffee 'sudo systemctl restart my_coffee'
ssh rpi_coffee 'sudo journalctl -u my_coffee -f'
```

## HTTP routes

The server listens on port `8090`:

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

## Troubleshooting

- Check service logs with `ssh rpi_coffee 'sudo journalctl -u my_coffee -n 100 --no-pager'`.
- If deployment fails at `sudo`, confirm the `svab` user can use sudo on the Pi.
- If vacuum routes report a missing token, verify `/home/svab/coffee/.env` contains `VACUUM_TOKEN=...`, then redeploy or restart the service.
- If GPIO imports fail, confirm deployment installed `python3-rpi.gpio` and `python3-gpiozero`; the virtual environment is created with `--system-site-packages` to use these OS packages.
