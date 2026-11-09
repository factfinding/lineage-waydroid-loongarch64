#!/usr/bin/env python3
"""Save bounded host-reset diagnostics on the development computer.

Example:
    capture-la64-host-reset.py --duration 3600 --output logs/host-reset-UNIQUE

Reconnects after SSH disconnects and records the boot ID for each connection.
It does not launch applications. Optional --trace-reset creates and removes a
private ftrace instance. SSH still requires working host userspace and networking;
this is not a panic-safe console or a complete instruction trace.
"""

import argparse
import base64
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import selectors
import shlex
import signal
import subprocess
import time


# This program is passed directly to python3 over SSH, never installed remotely.
# All its children have a separate process group and a timeout as a second
# lifetime guard. Broken stdout and signals run the same child cleanup path.
REMOTE_PROGRAM = r'''
import glob
import json
import math
import os
from pathlib import Path
import queue
import selectors
import signal
import subprocess
import sys
import threading
import time

config = json.loads(sys.argv[1])
deadline = time.monotonic() + config['duration']
boot_id = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
selector = selectors.DefaultSelector()
children = {}
buffers = {}
stopping = False
kernel_ready = False
sensor_ready = False
reported_armed = False
trace_instance = None
sensor_queue = queue.Queue(maxsize=1)
sensor_stop = threading.Event()
last_stdout_sync = time.monotonic()

# Keep perf stderr as diagnostics, separate from its binary stdout. Encoding
# chunks lets the existing SSH stream carry samples alongside kernel logs.
PERF_STREAM = r"""
import base64, json, os, select, subprocess, sys, time
command = json.loads(sys.argv[1])
limit = int(sys.argv[2])
child = subprocess.Popen(command, stdout=subprocess.PIPE)
total = 0
try:
    while True:
        chunk = os.read(child.stdout.fileno(), min(65536, limit - total))
        if not chunk:
            break
        # Amortize JSON/base64 work while bounding extra transport latency.
        ready_until = time.monotonic() + 0.05
        while len(chunk) < min(65536, limit - total):
            remaining = ready_until - time.monotonic()
            if remaining <= 0 or not select.select([child.stdout], [], [], remaining)[0]:
                break
            more = os.read(child.stdout.fileno(), min(65536, limit - total) - len(chunk))
            if not more:
                break
            chunk += more
        print(json.dumps({'data_b64': base64.b64encode(chunk).decode()}), flush=True)
        total += len(chunk)
        if total >= limit:
            print(json.dumps({'event': 'perf_size_limit', 'bytes': total}), flush=True)
            break
finally:
    if child.poll() is None:
        child.terminate()
    try:
        child.wait(timeout=1)
    except subprocess.TimeoutExpired:
        child.kill()
        child.wait()
    print(json.dumps({'event': 'perf_exit', 'returncode': child.returncode,
                      'bytes': total}), flush=True)
"""


def stop_signal(signum, frame):
    global stopping
    stopping = True


for signum in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP, signal.SIGALRM):
    signal.signal(signum, stop_signal)
signal.alarm(math.ceil(config['duration']) + 1)


def emit(channel, **data):
    global last_stdout_sync
    print(json.dumps(dict(channel=channel, remote_unix=time.time(),
                          remote_monotonic=time.monotonic(), boot_id=boot_id,
                          **data), ensure_ascii=False), flush=True)
    # For a systemd-owned device spool, stdout is a regular file. This mode
    # keeps capture independent of SSH and makes recent records durable on
    # the device as well. Never enable it when stdout is a pipe.
    if config.get('sync_stdout') and time.monotonic() - last_stdout_sync >= 0.25:
        os.fdatasync(sys.stdout.fileno())
        last_stdout_sync = time.monotonic()


def read(path):
    try:
        return Path(path).read_text().strip()
    except (OSError, UnicodeError):
        return None


def start(name, command, channel, package_filter=False):
    global kernel_ready, reported_armed
    if name in children or stopping or time.monotonic() >= deadline:
        return
    command = ['timeout', '--signal=TERM', '--kill-after=2s',
               str(max(0.1, deadline - time.monotonic())) + 's'] + command
    child = subprocess.Popen(command, stdin=subprocess.DEVNULL,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             start_new_session=True)
    children[name] = child
    if name == 'kernel':
        kernel_ready = False
        reported_armed = False
    buffers[name] = b''
    selector.register(child.stdout, selectors.EVENT_READ,
                      (name, channel, package_filter))
    emit('events', event='stream_started', stream=name, pid=child.pid,
         command=command)


def stop(name):
    child = children.pop(name, None)
    if child is None:
        return
    try:
        selector.unregister(child.stdout)
    except KeyError:
        pass
    # Kill the whole private group even if the timeout leader exited first.
    try:
        os.killpg(child.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    try:
        child.wait(timeout=0.3)
    except subprocess.TimeoutExpired:
        pass
    try:
        os.killpg(child.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    child.wait(timeout=1)
    child.stdout.close()
    buffers.pop(name, None)


def process_snapshot():
    result = []
    for entry in os.scandir('/proc'):
        if not entry.name.isdigit():
            continue
        try:
            with open(entry.path + '/cmdline', 'rb') as source:
                name = source.read(256).split(b'\0')[0].decode(errors='replace').strip()
            if not any(name == p or name.startswith(p + ':')
                       for p in config['packages']):
                continue
            fields = {}
            for line in Path(entry.path + '/status').read_text().splitlines():
                key, _, value = line.partition(':')
                if key in ('NSpid', 'VmRSS', 'VmSize', 'Threads', 'State'):
                    fields[key] = value.strip()
            result.append(dict(host_pid=int(entry.name), name=name, **fields))
        except (OSError, UnicodeError):
            pass
    return sorted(result, key=lambda row: row['host_pid'])


def sample():
    paths = set()
    for pattern in ('/sys/class/thermal/thermal_zone*/temp',
                    '/sys/class/thermal/thermal_zone*/type',
                    '/sys/class/hwmon/hwmon*/name',
                    '/sys/class/hwmon/hwmon*/temp*_input',
                    '/sys/class/hwmon/hwmon*/temp*_label',
                    '/sys/class/hwmon/hwmon*/in*_input',
                    '/sys/class/hwmon/hwmon*/curr*_input',
                    '/sys/class/hwmon/hwmon*/power*_average',
                    '/sys/class/hwmon/hwmon*/power*_input',
                    '/sys/class/hwmon/hwmon*/fan*_input',
                    '/sys/class/drm/card*/device/gpu_busy_percent',
                    '/sys/class/drm/card*/device/mem_info_vram_*',
                    '/sys/class/drm/card*/device/mem_info_gtt_*',
                    '/sys/devices/system/edac/mc/mc*/ce_count',
                    '/sys/devices/system/edac/mc/mc*/ue_count'):
        paths.update(glob.glob(pattern))
    sensors = {path: read(path) for path in sorted(paths)[:256]}
    proc = {name: read('/proc/' + name) for name in
            ('uptime', 'loadavg', 'meminfo', 'pressure/cpu', 'pressure/memory',
             'pressure/io')}
    proc['stat_cpu'] = [line for line in (read('/proc/stat') or '').splitlines()
                        if line.startswith('cpu')]
    kernel_settings = {path: read(path) for path in (
        '/proc/sys/kernel/panic', '/proc/sys/kernel/panic_on_oops',
        '/proc/sys/kernel/panic_on_warn', '/proc/sys/kernel/softlockup_panic',
        '/proc/sys/kernel/hardlockup_panic', '/proc/sys/vm/panic_on_oom')}
    processes = process_snapshot()
    return dict(sensors=sensors, proc=proc, target_processes=processes,
                kernel_settings=kernel_settings, observed_unix=time.time())


def sensor_worker():
    # A GPU sysfs read can block during a device failure. Keep it off the
    # kernel/perf reader thread so it cannot stop the other evidence streams.
    while not sensor_stop.is_set():
        try:
            payload = sample()
        except Exception as error:
            payload = dict(error=str(error), target_processes=[])
        try:
            sensor_queue.put_nowait(payload)
        except queue.Full:
            pass
        sensor_stop.wait(config['interval'])


def prepare_reset_trace():
    global trace_instance
    emit('events', event='reset_trace_preparing', step='read_available_functions')
    base = Path('/sys/kernel/tracing')
    wanted = {'panic', '__panic', 'emergency_restart', 'kernel_restart',
              'machine_restart', 'machine_emergency_restart',
              'amdgpu_device_gpu_recover', 'amdgpu_job_timedout',
              'amdgpu_vm_handle_fault'}
    available = {line.split()[0] for line in
                 (base / 'available_filter_functions').read_text().splitlines()
                 if line.strip()}
    selected = sorted(wanted & available)
    if not selected:
        raise RuntimeError('No requested reset/GPU functions are traceable')
    instance = base / 'instances' / ('la64-reset-' + str(os.getpid()))
    instance.mkdir()
    trace_instance = instance
    emit('events', event='reset_trace_preparing', step='configure_instance')
    (instance / 'tracing_on').write_text('0')
    (instance / 'buffer_size_kb').write_text('64')
    (instance / 'set_ftrace_filter').write_text('\n'.join(selected) + '\n')
    emit('events', event='reset_trace_preparing', step='enable_function_tracer')
    (instance / 'current_tracer').write_text('function')
    stack_option = instance / 'options' / 'func_stack_trace'
    if stack_option.exists():
        stack_option.write_text('1')
    (instance / 'tracing_on').write_text('1')
    start('reset_trace', ['cat', str(instance / 'trace_pipe')], 'reset_trace')
    emit('events', event='reset_trace_enabled', functions=selected,
         instance=str(instance))


attach = ['lxc-attach', '-P', '/var/lib/waydroid/lxc', '-n', 'waydroid', '--']
last_targets = None
next_sample = 0
next_stream_check = 0
next_maps = 0
current_targets = []
try:
    emit('events', event='connected', hostname=os.uname().nodename,
         kernel=os.uname().release, collector_pid=os.getpid(),
         duration_seconds=config['duration'])
    start('kernel', ['dmesg', '--follow', '--time-format', 'raw'], 'kernel')
    if config.get('perf') and config['perf_max_bytes'] > 0:
        command = ['perf', 'record', '-a', '-e', config['perf_event'], '-F',
                   str(config['perf_frequency']), '-T', '--sample-cpu',
                   '--call-graph', 'fp,32', '--no-buffering', '-o', '-', '--',
                   'sleep', str(max(0.1, deadline - time.monotonic()))]
        start('perf', ['python3', '-u', '-c', PERF_STREAM,
                       json.dumps(command), str(config['perf_max_bytes'])], 'perf')
    if config.get('trace_reset'):
        try:
            prepare_reset_trace()
        except (OSError, RuntimeError) as error:
            emit('events', event='reset_trace_unavailable', error=str(error))
    threading.Thread(target=sensor_worker, daemon=True).start()
    # Crash-buffer traffic is normally small; retain entire crash records.
    start('android_crash', attach + ['/system/bin/logcat', '-b', 'crash',
                                    '-v', 'threadtime', '-T', '20'], 'android')
    # Restrict other buffers to process lifecycle tags, then package-match.
    lifecycle = ['ActivityManager:I', 'ActivityTaskManager:I', 'am_proc_start:I',
                 'am_proc_died:I', 'am_crash:I', 'am_anr:I', '*:S']
    start('android_lifecycle', attach + ['/system/bin/logcat', '-b', 'main',
          '-b', 'system', '-b', 'events', '-v', 'threadtime', '-T', '100']
          + lifecycle, 'android', package_filter=True)
    while not stopping and time.monotonic() < deadline:
        now = time.monotonic()
        if now >= next_sample:
            try:
                payload = sensor_queue.get_nowait()
            except queue.Empty:
                targets = [] if last_targets is None else current_targets
            else:
                emit('sensors', **payload)
                sensor_ready = 'error' not in payload
                targets = payload['target_processes']
            current_targets = targets
            identity = [(p['host_pid'], p.get('NSpid'), p['name']) for p in targets]
            if identity != last_targets:
                emit('events', event='target_processes', processes=targets)
                last_targets = identity
            desired = {}
            for target in targets:
                pids = target.get('NSpid', '').split()
                if len(pids) >= 2:
                    desired['target_' + str(target['host_pid'])] = pids[-1]
            for name in list(children):
                if name.startswith('target_') and name not in desired:
                    stop(name)
            for name, android_pid in desired.items():
                start(name, attach + ['/system/bin/logcat', '-b', 'main', '-b',
                      'system', '-b', 'crash', '-v', 'threadtime', '-T', '20',
                      '--pid=' + android_pid], 'android')
            if now >= next_maps:
                for target in targets:
                    path = '/proc/' + str(target['host_pid']) + '/maps'
                    maps = read(path)
                    if maps is not None:
                        emit('maps', host_pid=target['host_pid'], name=target['name'],
                             text=maps[:524288], truncated=len(maps) > 524288)
                next_maps = now + 5
            next_sample = now + config['interval']
        if now >= next_stream_check:
            # LXC may be unavailable immediately after a host reboot. Retry
            # read-only log readers instead of starting the container.
            if 'kernel' not in children:
                start('kernel', ['dmesg', '--follow', '--time-format', 'raw'], 'kernel')
            if 'android_crash' not in children:
                start('android_crash', attach + ['/system/bin/logcat', '-b',
                      'crash', '-v', 'threadtime', '-T', '20'], 'android')
            if 'android_lifecycle' not in children:
                start('android_lifecycle', attach + ['/system/bin/logcat', '-b',
                      'main', '-b', 'system', '-b', 'events', '-v', 'threadtime',
                      '-T', '100'] + lifecycle, 'android', package_filter=True)
            next_stream_check = now + 5
        wait = max(0, min(0.2, deadline - time.monotonic(),
                          next_sample - time.monotonic()))
        for key, mask in selector.select(wait):
            name, channel, package_filter = key.data
            data = os.read(key.fileobj.fileno(), 65536)
            if not data:
                if buffers[name]:
                    emit(channel, stream=name,
                         text=buffers[name].decode(errors='replace'), partial=True)
                emit('events', event='stream_ended', stream=name,
                     returncode=children[name].poll())
                stop(name)
                continue
            buffers[name] += data
            lines = buffers[name].split(b'\n')
            buffers[name] = lines.pop()
            for line in lines:
                text = line.decode(errors='replace')
                if (not package_filter
                        or any(package in text for package in config['packages'])
                        or 'lxc-attach:' in text or 'logcat:' in text):
                    emit(channel, stream=name, text=text)
            if (name == 'kernel' and lines and not kernel_ready
                    and children[name].poll() is None):
                kernel_ready = True
            if len(buffers[name]) > 1048576:
                emit(channel, stream=name,
                     text=buffers[name].decode(errors='replace'), partial=True)
                buffers[name] = b''
        if kernel_ready and sensor_ready and not reported_armed:
            reported_armed = True
            emit('events', event='armed', verified_streams=['kernel', 'sensors'],
                 note='Perf data and optional reset tracing need separate verification')
except BrokenPipeError:
    pass
finally:
    sensor_stop.set()
    for name in list(children):
        stop(name)
    if trace_instance is not None:
        try:
            (trace_instance / 'tracing_on').write_text('0')
            (trace_instance / 'current_tracer').write_text('nop')
            trace_instance.rmdir()
        except OSError as error:
            try:
                emit('events', event='reset_trace_cleanup_error', error=str(error))
            except BrokenPipeError:
                pass
    selector.close()
    signal.alarm(0)
    try:
        emit('events', event='remote_stopped', children_remaining=list(children))
        if config.get('sync_stdout'):
            os.fdatasync(sys.stdout.fileno())
    except BrokenPipeError:
        # Avoid a second exception while Python flushes stdout at shutdown.
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
'''


def utc(unix=None):
    return datetime.fromtimestamp(unix or time.time(), timezone.utc).isoformat()


def stop_child(child):
    if child is None:
        return
    try:
        os.killpg(child.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    try:
        child.wait(timeout=1)
    except subprocess.TimeoutExpired:
        os.killpg(child.pid, signal.SIGKILL)
        child.wait(timeout=1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True,
                        help='New local directory; existing paths are rejected')
    parser.add_argument('--duration', type=float, default=3600,
                        help='Total seconds, including reconnects (default: 3600)')
    parser.add_argument('--interval', type=int, choices=(1, 2), default=1,
                        help='Sensor sampling interval in seconds')
    parser.add_argument('--host', default='la64-root', help='Authorized root SSH alias')
    parser.add_argument('--package', action='append',
                        help='Android package to follow; repeatable (default: Genshin)')
    parser.add_argument('--sync-interval', type=float, default=0.25,
                        help='Local fdatasync interval in seconds (default: 0.25)')
    parser.add_argument('--perf', action='store_true',
                        help='Stream system-wide perf IP/call-chain samples locally')
    parser.add_argument('--perf-event', choices=('cpu-clock', 'cycles'),
                        default='cpu-clock', help='Sampling event (default: cpu-clock)')
    parser.add_argument('--perf-frequency', type=int, default=99,
                        help='Samples per second per CPU (default: 99; maximum: 499)')
    parser.add_argument('--perf-max-mib', type=int, default=512,
                        help='Total binary perf data limit across reconnects (default: 512 MiB)')
    parser.add_argument('--trace-reset', action='store_true',
                        help='Trace reset/GPU recovery functions in a private ftrace instance')
    args = parser.parse_args()
    if not math.isfinite(args.duration) or not 0 < args.duration <= 86400:
        parser.error('--duration must be greater than zero and at most 86400')
    if args.host.startswith('-'):
        parser.error('--host must not start with a dash')
    if not math.isfinite(args.sync_interval) or not 0 < args.sync_interval <= 10:
        parser.error('--sync-interval must be greater than zero and at most 10')
    if not 1 <= args.perf_frequency <= 499:
        parser.error('--perf-frequency must be between 1 and 499')
    if not 1 <= args.perf_max_mib <= 4096:
        parser.error('--perf-max-mib must be between 1 and 4096')
    args.output.mkdir(parents=True, exist_ok=False)
    args.output = args.output.resolve()
    start_unix, start_mono = time.time(), time.monotonic()
    deadline = start_mono + args.duration
    state = dict(status='connecting', armed=False, started=utc(start_unix),
                 deadline=utc(start_unix + args.duration),
                 duration_seconds=args.duration, last_received=None,
                 connection=0, host=args.host, local_pid=os.getpid(),
                 packages=args.package or ['com.miHoYo.Yuanshen'],
                 interval_seconds=args.interval, active_ssh_pid=None,
                 sync_interval_seconds=args.sync_interval, perf_enabled=args.perf,
                 perf_bytes=0, perf_durable_bytes=0)
    stopped = False
    child = None
    files = {}
    last_sync = time.monotonic()
    dirty = set()

    def request_stop(signum, frame):
        nonlocal stopped
        state['stop_signal'] = signum
        stopped = True

    for signum in (signal.SIGTERM, signal.SIGINT):
        signal.signal(signum, request_stop)

    def save_state():
        temp = args.output / '.status.json.tmp'
        temp.write_text(json.dumps(state, indent=2) + '\n')
        temp.replace(args.output / 'status.json')

    def sync_outputs(force=False):
        nonlocal last_sync
        if not force and time.monotonic() - last_sync < args.sync_interval:
            return
        if dirty:
            for channel in dirty:
                files[channel].flush()
                os.fdatasync(files[channel].fileno())
            dirty.clear()
            state['last_disk_sync'] = utc()
            state['perf_durable_bytes'] = state['perf_bytes']
        last_sync = time.monotonic()

    def record(channel, data):
        if channel == 'perf':
            try:
                payload = json.loads(data.get('text', ''))
                chunk = base64.b64decode(payload['data_b64'], validate=True)
            except (ValueError, KeyError, TypeError):
                record('events', dict(event='perf_diagnostic', **data))
                return
            key = 'perf-%04d' % state['connection']
            if key not in files:
                files[key] = (args.output / (key + '.data')).open('xb')
                record('events', dict(event='perf_stream_received', file=key + '.data',
                       note='Binary stream received; sample decoding still needs verification'))
            files[key].write(chunk)
            files[key].flush()
            dirty.add(key)
            state['perf_bytes'] += len(chunk)
            state['last_perf_received'] = utc()
            state['last_received'] = state['last_perf_received']
            sync_outputs()
            return
        if channel not in ('events', 'kernel', 'sensors', 'android', 'ssh_stderr',
                           'reset_trace', 'maps'):
            channel = 'events'
        if channel not in files:
            files[channel] = (args.output / (channel + '.jsonl')).open('x')
        received = utc()
        files[channel].write(json.dumps(dict(local_received=received,
                              connection=state['connection'], **data),
                              ensure_ascii=False) + '\n')
        files[channel].flush()
        dirty.add(channel)
        sync_outputs()
        if 'remote_unix' in data or channel == 'ssh_stderr':
            state['last_received'] = received
        if channel in ('kernel', 'sensors', 'android', 'reset_trace'):
            state['last_' + channel] = received
        if data.get('event') == 'connected':
            state['boot_id'] = data['boot_id']
            state['remote_collector_pid'] = data['collector_pid']
        if data.get('event') == 'armed':
            state.update(armed=True, status='armed')
            print('ARMED ' + json.dumps(dict(output=str(args.output),
                   boot_id=state.get('boot_id'), deadline=state['deadline'])),
                  flush=True)
        if data.get('event') in ('stream_started', 'stream_ended'):
            state.setdefault('streams', {})[data['stream']] = data['event']
            if data['stream'] == 'kernel' and data['event'] == 'stream_ended':
                state.update(armed=False, status='degraded')

    save_state()
    print(str(args.output), flush=True)
    try:
        while not stopped and time.monotonic() < deadline:
            state.update(connection=state['connection'] + 1,
                         status='connecting', armed=False, streams={})
            config = dict(duration=max(0.1, deadline - time.monotonic()),
                          interval=args.interval, packages=state['packages'],
                          perf=args.perf, perf_event=args.perf_event,
                          perf_frequency=args.perf_frequency,
                          trace_reset=args.trace_reset,
                          perf_max_bytes=args.perf_max_mib * 1048576 - state['perf_bytes'])
            command = ['ssh', '-T', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=5',
                       '-o', 'ServerAliveInterval=2', '-o', 'ServerAliveCountMax=2',
                       args.host, shlex.join(['python3', '-u', '-c', REMOTE_PROGRAM,
                                             json.dumps(config)])]
            child = subprocess.Popen(command, stdin=subprocess.DEVNULL,
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                     start_new_session=True)
            state['active_ssh_pid'] = child.pid
            save_state()
            selector = selectors.DefaultSelector()
            selector.register(child.stdout, selectors.EVENT_READ, 'stdout')
            selector.register(child.stderr, selectors.EVENT_READ, 'stderr')
            buffers = dict(stdout=b'', stderr=b'')
            last_status = 0
            try:
                while (not stopped and time.monotonic() < deadline
                       and selector.get_map()):
                    for key, mask in selector.select(min(0.2, max(
                            0, deadline - time.monotonic()))):
                        stream = key.data
                        data = os.read(key.fileobj.fileno(), 65536)
                        if not data:
                            selector.unregister(key.fileobj)
                            continue
                        buffers[stream] += data
                        lines = buffers[stream].split(b'\n')
                        buffers[stream] = lines.pop()
                        for raw in lines:
                            text = raw.decode(errors='replace')
                            if stream == 'stderr':
                                record('ssh_stderr', dict(text=text))
                                continue
                            try:
                                row = json.loads(text)
                                record(row.get('channel', 'events'), row)
                            except (ValueError, TypeError, AttributeError):
                                record('events', dict(event='invalid_remote_line',
                                                      text=text))
                    if time.monotonic() - last_status >= 1:
                        save_state()
                        last_status = time.monotonic()
                    sync_outputs()
                for stream, buffer in buffers.items():
                    if buffer:
                        record('events', dict(event='partial_line', stream=stream,
                                              text=buffer.decode(errors='replace')))
            finally:
                selector.close()
                stop_child(child)
                child.stdout.close()
                child.stderr.close()
            record('events', dict(event='ssh_ended', returncode=child.returncode))
            sync_outputs(force=True)
            child = None
            state.update(armed=False, status='reconnecting', active_ssh_pid=None)
            save_state()
            retry_at = min(deadline, time.monotonic() + 2)
            while not stopped and time.monotonic() < retry_at:
                time.sleep(max(0, min(0.1, retry_at - time.monotonic())))
    except Exception as error:
        state['error'] = str(error)
        raise
    finally:
        stop_child(child)
        sync_outputs(force=True)
        state.update(armed=False, status='stopped', stopped=utc(),
                     reason=('error' if 'error' in state else
                             'signal' if stopped else 'deadline'), active_ssh_pid=None)
        save_state()
        for output in files.values():
            output.close()
        print('STOPPED ' + str(args.output), flush=True)


if __name__ == '__main__':
    main()
