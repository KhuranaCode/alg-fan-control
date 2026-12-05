#!/usr/bin/python3
"""Read-only Acer telemetry. No network, no privileged calls."""
from pathlib import Path

BASE = Path('/sys/devices/platform/CLV0001:00/control_center')


def snapshot(base=BASE):
    data = bytes.fromhex((base / 'telemetry').read_text().strip())
    if len(data) != 256 or not any(data):
        raise ValueError('Incomplete or empty firmware telemetry')
    period = int.from_bytes(data[2:4], 'big')
    rpm = None if period == 65535 else (round(2156250 / period) if period else 0)
    if rpm is not None and rpm > 20000:
        rpm = None
    temp = lambda n: data[n] if 0 < data[n] <= 125 else None
    mode = int((base / 'fan_mode').read_text().strip())
    if mode not in (0, 1, 6):
        raise ValueError('Unexpected firmware mode')
    try:
        raw = int((base / 'fan_offset').read_text().strip())
        offset = round(raw * 100 / 255) if 0 <= raw <= 255 else None
    except (OSError, ValueError):
        offset = None
    return dict(cpu=temp(18), gpu=temp(21), rpm=rpm, mode=mode, offset=offset)
