"""Offline tests. Temporary files only; no hardware or root needed."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import sensors

spec = importlib.util.spec_from_file_location('fan_helper', Path(__file__).with_name('fan-helper.py'))
helper = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helper)


class SensorTests(unittest.TestCase):
    def test_valid_and_invalid_readings(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            data = bytearray(256)
            data[2:4] = (957).to_bytes(2, 'big')
            data[18], data[21] = 44, 20
            (base / 'telemetry').write_text(data.hex())
            (base / 'fan_mode').write_text('0')
            (base / 'fan_offset').write_text('128')
            result = sensors.snapshot(base)
            self.assertEqual(result, dict(cpu=44, gpu=20, rpm=2253, mode=0, offset=50))
            data[2:4] = b'\xff\xff'
            data[21] = 255
            (base / 'telemetry').write_text(data.hex())
            self.assertIsNone(sensors.snapshot(base)['gpu'])
            self.assertIsNone(sensors.snapshot(base)['rpm'])
            data[2:4] = b'\x00\x00'
            (base / 'telemetry').write_text(data.hex())
            self.assertEqual(sensors.snapshot(base)['rpm'], 0)
            (base / 'telemetry').write_text('00')
            with self.assertRaises(ValueError):
                sensors.snapshot(base)
            (base / 'telemetry').write_text(bytes(256).hex())
            with self.assertRaises(ValueError):
                sensors.snapshot(base)

    def test_missing_driver(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(OSError):
                sensors.snapshot(Path(folder))


class HelperTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.base = base / 'sysfs'
        self.base.mkdir()
        self.state = base / 'state' / 'state.json'
        (self.base / 'fan_mode').write_text('1')
        (self.base / 'fan_offset').write_text('0')
        self.patches = [patch.object(helper, 'BASE', self.base),
                        patch.object(helper, 'STATE', self.state),
                        patch.object(helper, 'identity'),
                        patch.object(helper.os, 'geteuid', return_value=0),
                        patch.dict(helper.os.environ, {}, clear=True)]
        for item in self.patches:
            item.start()
        self.addCleanup(self.tmp.cleanup)
        for item in self.patches:
            self.addCleanup(item.stop)
        # Simulate the real driver's percent-write / raw-byte-read ABI.
        def write(name, value):
            if name == 'fan_offset':
                value = round(value * 255 / 100)
            (self.base / name).write_text(str(value))
        self.writer = patch.object(helper, 'write', side_effect=write)
        self.writer.start()
        self.addCleanup(self.writer.stop)

    def test_init_preserves_max_and_restart_restores(self):
        helper.main(['init'])
        self.assertEqual(json.loads(self.state.read_text()), dict(mode=1, offset=0))
        helper.main(['mode', '0'])
        helper.main(['offset', '55'])
        helper.main(['mode', '1'])
        self.assertEqual(json.loads(self.state.read_text()), dict(mode=1, offset=55))
        (self.base / 'fan_mode').write_text('0')
        helper.main(['restore'])
        self.assertEqual(helper.read('fan_mode'), 1)
        helper.main(['mode', '0'])
        self.assertEqual(helper.read('fan_offset'), 140)
        helper.main(['init'])
        self.assertEqual(json.loads(self.state.read_text())['offset'], 55)

    def test_bad_values_rejected_without_writes(self):
        helper.main(['init'])
        for args in (['mode', '6'], ['mode', '-1'], ['offset', '101'],
                     ['offset', '1'], ['mode', '1', '/etc/passwd'], ['shell', 'id']):
            with self.assertRaises(ValueError):
                helper.main(args)
        self.assertEqual(helper.read('fan_mode'), 1)
        self.assertEqual(json.loads(self.state.read_text()), dict(mode=1, offset=0))

    def test_failure_never_saves_success(self):
        helper.main(['init'])
        before = self.state.read_text()
        with patch.object(helper, 'write', side_effect=OSError('Firmware rejected write')):
            with self.assertRaises(OSError):
                helper.main(['mode', '0'])
        self.assertEqual(self.state.read_text(), before)

    def test_nonroot_and_pkexec_service_commands_rejected(self):
        with patch.object(helper.os, 'geteuid', return_value=1000):
            with self.assertRaises(ValueError):
                helper.main(['mode', '1'])
        with patch.dict(helper.os.environ, {'PKEXEC_UID': '1000'}):
            with self.assertRaises(ValueError):
                helper.main(['restore'])
            with self.assertRaises(ValueError):
                helper.main(['init'])

    def test_corrupt_state_rejected(self):
        helper.main(['init'])
        self.state.write_text('{"mode": 6, "offset": 999}')
        with self.assertRaises(ValueError):
            helper.main(['restore'])


if __name__ == '__main__':
    unittest.main()
