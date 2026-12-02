#!/usr/bin/env python3
from flask import Flask, request, abort
from werkzeug.exceptions import BadGateway, GatewayTimeout, ServiceUnavailable
import coffee_machine
import RPi.GPIO as GPIO
import threading
from time import sleep
import requests
import json
import os
import re
import subprocess
from pathlib import Path


def load_env_file():
    env_path = Path(__file__).with_name('.env')
    if not env_path.exists():
        return
    for line in env_path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        key, value = line.split('=', 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


load_env_file()
VACUUM_TOKEN = os.environ.get('VACUUM_TOKEN')
VACUUM_COMMAND_TIMEOUT_SECONDS = 60

GPIO.setmode(GPIO.BCM)

app = Flask(__name__)


def clean_vacuum_segment(segment):
    if not VACUUM_TOKEN:
        app.logger.error('Cannot clean Roborock segment %s: VACUUM_TOKEN is missing', segment)
        raise ServiceUnavailable('Roborock token is not configured.')

    miiocli = Path(__file__).with_name('.venv-miio') / 'bin' / 'miiocli'
    command = [
        miiocli,
        'roborockvacuum',
        '--ip', '192.168.0.85',
        '--token', VACUUM_TOKEN,
        'raw_command', 'app_segment_clean',
        json.dumps([{'segments': [segment]}]),
    ]
    try:
        subprocess.run(
            command,
            check=True,
            timeout=VACUUM_COMMAND_TIMEOUT_SECONDS,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
            errors='replace',
        )
    except subprocess.CalledProcessError as exc:
        # Omit command echoes and redact the token before truncating stderr.
        diagnostic_lines = (
            line for line in (exc.stderr or '').splitlines()
            if '--token' not in line and 'app_segment_clean' not in line
        )
        redacted = re.sub(
            re.escape(VACUUM_TOKEN), '[redacted]', ' '.join(diagnostic_lines),
            flags=re.IGNORECASE,
        )
        excerpt = ''.join(char if char.isprintable() else ' ' for char in redacted[-500:]).strip()
        app.logger.error(
            'miiocli failed for Roborock segment %s (exit %s), stderr: %s',
            segment, exc.returncode, excerpt or '[empty or omitted]',
        )
        raise BadGateway('Roborock command failed.') from None
    except subprocess.TimeoutExpired:
        app.logger.error(
            'miiocli timed out for Roborock segment %s after %s seconds',
            segment, VACUUM_COMMAND_TIMEOUT_SECONDS,
        )
        raise GatewayTimeout('Roborock command timed out.') from None
    except OSError as exc:
        app.logger.error('Could not start miiocli for Roborock segment %s (errno %s)', segment, exc.errno)
        raise ServiceUnavailable('Roborock command is unavailable.') from None

@app.route('/coffee', methods=["GET"])
def on_coffee():
    print(request.data)
    coffee_machine.turn_on_off_coffee_machine()
    coffee_machine.start_making_coffee()
    coffee_machine.move_cup_under_nozzle()
    coffee_machine.wait_for_coffee()
    coffee_machine.move_cup_away_from_nozzle()
    return ''


@app.route('/ping', methods=["GET"])
def ping():
    print(request.data)
    return 'coffee pong'


@app.route('/proxy', methods=["GET"])
def proxy():
    host = request.args.get('host')
    bearer = request.args.get('bearer')
    if host is None or bearer is None:
        abort(404)
    headers = {"Content-Type": "application/json; charset=utf-8", "Authorization": 'Bearer ' + bearer}
    data = requests.get(host, headers=headers).content
    return data


@app.route('/vacuum/living-room', methods=["GET"])
def living_room():
    clean_vacuum_segment(17)
    return 'done'


@app.route('/vacuum/hallway', methods=["GET"])
def hallway():
    clean_vacuum_segment(19)
    return 'done'


@app.route('/vacuum/kids-room', methods=["GET"])
def kids_room():
    clean_vacuum_segment(1)
    return 'done'


@app.route('/vacuum/bedroom', methods=["GET"])
def bedroom():
    clean_vacuum_segment(18)
    return 'done'


@app.route('/vacuum/workshop', methods=["GET"])
def workshop():
    clean_vacuum_segment(16)
    return 'done'


@app.route('/vacuum/atelier', methods=["GET"])
def atelier():
    clean_vacuum_segment(3)
    return 'done'


print("starting server on custom thread")
threading.Thread(target=lambda: app.run(host='0.0.0.0', port=8090, debug=True, use_reloader=False)).start()

print("starting btn trigger")
GPIO.setup(21, GPIO.IN, pull_up_down=GPIO.PUD_UP)
while True:
    button_is_unpressed = GPIO.input(21)
    if button_is_unpressed == False:
        print('Coffee button is Pressed')
        coffee_machine.turn_on_off_coffee_machine()
        coffee_machine.start_making_coffee()
        coffee_machine.move_cup_under_nozzle()
        coffee_machine.wait_for_coffee()
        coffee_machine.move_cup_away_from_nozzle()
    sleep(0.5)

