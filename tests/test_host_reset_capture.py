import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts/capture-la64-host-reset.py"


class HostResetCaptureTest(unittest.TestCase):
    def test_disconnect_preserves_binary_chunks_and_separates_connections(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            ssh = root / "ssh"
            ssh.write_text("#!" + sys.executable + "\n" + r'''
import base64, json, os
from pathlib import Path
counter = Path(os.environ['CAPTURE_TEST_COUNTER'])
n = int(counter.read_text()) + 1 if counter.exists() else 1
counter.write_text(str(n))
def emit(channel, **data):
    print(json.dumps(dict(channel=channel, remote_unix=1,
                         boot_id='test-boot-' + str(n), **data)), flush=True)
emit('events', event='connected', collector_pid=123)
emit('kernel', text='test kernel message')
emit('sensors', sensors={})
emit('events', event='armed')
emit('perf', text='diagnostic, not binary data')
for chunk in (b'PERFILE2\x00', bytes([n]) + b'\xff\x00\n'):
    emit('perf', text=json.dumps({'data_b64': base64.b64encode(chunk).decode()}))
# Deliberately end with an incomplete JSON record, as a broken SSH stream can.
os.write(1, b'{"channel":"perf","text":')
os._exit(255)
''')
            ssh.chmod(0o755)
            output = root / "capture with spaces"
            environment = dict(os.environ, PATH=str(root) + os.pathsep + os.environ['PATH'],
                               CAPTURE_TEST_COUNTER=str(root / "counter"))
            subprocess.run([sys.executable, str(SCRIPT), '--output', str(output),
                            '--duration', '3', '--perf', '--sync-interval', '0.05'],
                           env=environment, capture_output=True, check=True, timeout=10)
            recordings = sorted(output.glob('perf-*.data'))
            self.assertEqual(len(recordings), 2)
            for n, path in enumerate(recordings, 1):
                self.assertEqual(path.read_bytes(), b'PERFILE2' + bytes([0, n, 255, 0, 10]))
            state = json.loads((output / 'status.json').read_text())
            self.assertEqual(state['status'], 'stopped')
            self.assertEqual(state['perf_durable_bytes'], sum(p.stat().st_size for p in recordings))
            self.assertEqual(state['perf_bytes'], state['perf_durable_bytes'])
            self.assertIn('last_disk_sync', state)
            events = [json.loads(line) for line in (output / 'events.jsonl').read_text().splitlines()]
            self.assertEqual(sum(e.get('event') == 'partial_line' for e in events), 2)
            self.assertEqual(sum(e.get('event') == 'perf_diagnostic' for e in events), 2)


if __name__ == '__main__':
    unittest.main()
