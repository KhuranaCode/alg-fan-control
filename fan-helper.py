#!/usr/bin/python3 -I
"""Privileged helper. Fixed paths and a tiny command allowlist only.

Installed root-owned; never accepts a filename, shell text or custom fan curve.
State is written only after the firmware accepts the requested setting.
"""
import fcntl
import json
import os
from pathlib import Path
import sys
import time

BASE = Path('/sys/devices/platform/CLV0001:00/control_center')
STATE = Path('/var/lib/alg-fan-control/state.json')
EXPECTED = {'sys_vendor': 'Acer', 'product_name': 'Aspire Lite AL15G-52',
            'bios_version': '1.07.01RAC2'}


def identity():
    for name, expected in EXPECTED.items():
        if (Path('/sys/class/dmi/id') / name).read_text().strip() != expected:
            raise ValueError('Only AL15G-52 BIOS 1.07.01RAC2 is supported')
    if (BASE / 'abi_version').read_text().strip() != '2':
        raise ValueError('Driver ABI 2 is required')


def read(name):
    return int((BASE / name).read_text().strip())


def write(name, value):
    (BASE / name).write_text(str(value) + '\n')


def valid_state(state):
    if not isinstance(state, dict) or set(state) != {'mode', 'offset'}:
        raise ValueError('Invalid saved fan settings')
    if type(state['mode']) is not int or state['mode'] not in (0, 1):
        raise ValueError('Saved mode must be Auto or Max')
    if type(state['offset']) is not int or not 0 <= state['offset'] <= 100:
        raise ValueError('Saved offset is out of range')
    return state


def save(state):
    valid_state(state)
    tmp = STATE.with_suffix('.tmp')
    with tmp.open('w') as f:
        json.dump(state, f)
        f.write('\n')
        f.flush()
        os.fsync(f.fileno())
    tmp.chmod(0o644)
    tmp.replace(STATE)


def current():
    mode, raw = read('fan_mode'), read('fan_offset')
    if mode not in (0, 1):
        raise ValueError('Custom mode detected; select Auto or Max first')
    if not 0 <= raw <= 255:
        raise ValueError('Invalid firmware offset')
    return {'mode': mode, 'offset': round(raw * 100 / 255)}


def apply(state):
    valid_state(state)
    write('fan_mode', state['mode'])
    if read('fan_mode') != state['mode']:
        raise ValueError('Firmware did not confirm fan mode')
    if state['mode'] == 0:
        write('fan_offset', state['offset'])
        if abs(read('fan_offset') - round(state['offset'] * 255 / 100)) > 2:
            raise ValueError('Firmware did not confirm offset')


def main(args):
    if os.geteuid() != 0:
        raise ValueError('Administrator approval is required')
    if not (args in (['restore'], ['init']) or
            (len(args) == 2 and args[0] in ('mode', 'offset') and args[1].isdigit())):
        raise ValueError('Allowed commands: mode 0|1, offset 0..100, restore, init')
    if args[0] in ('restore', 'init') and os.environ.get('PKEXEC_UID') is not None:
        raise ValueError('This command is reserved for the system service/installer')
    # This root-owned directory cannot be redirected by an unprivileged user.
    STATE.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
    with (STATE.parent / 'lock').open('w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        identity()
        if args == ['init']:
            if not STATE.exists():
                save(current())
            else:
                valid_state(json.loads(STATE.read_text()))
            return
        if args == ['restore']:
            apply(valid_state(json.loads(STATE.read_text())))
            return
        state = valid_state(json.loads(STATE.read_text())) if STATE.exists() else current()
        value = int(args[1])
        if args[0] == 'mode':
            if value not in (0, 1):
                raise ValueError('Mode must be 0 or 1')
            state['mode'] = value
            apply(state)
        else:
            if not 0 <= value <= 100 or read('fan_mode') != 0:
                raise ValueError('Offset requires Auto mode and a value from 0 to 100')
            write('fan_offset', value)
            if abs(read('fan_offset') - round(value * 255 / 100)) > 2:
                raise ValueError('Firmware did not confirm offset')
            state.update(mode=0, offset=value)
        save(state)
        print('Saved for startup')


if __name__ == '__main__':
    try:
        main(sys.argv[1:])
    except (OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)
