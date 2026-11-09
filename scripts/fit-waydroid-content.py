#!/usr/bin/env python3
"""Fit a freeform Waydroid task to a content aspect ratio plus its measured caption.

Run from the development host. The default is a read-only preview. This is a one-time
resize, not an aspect-ratio lock: subsequent user resizing remains unrestricted.
"""
import argparse
import json
import math
from pathlib import Path
import time
import re
import shlex
import subprocess


def android(host, *args):
    command = ['lxc-attach', '-P', '/var/lib/waydroid/lxc', '-n', 'waydroid',
               '--', '/system/bin/' + args[0], *map(str, args[1:])]
    return subprocess.check_output(
        ['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=10', host, shlex.join(command)],
        text=True, timeout=45)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host', default='la64-root')
    parser.add_argument('--desktop-host', default='la64-device', help='SSH alias for the KWin desktop user')
    parser.add_argument('--package', required=True)
    parser.add_argument('--aspect', default='16:9')
    parser.add_argument('--width', type=int, help='Content width; defaults to current task width')
    parser.add_argument('--task', type=int, help='Select when the package has multiple tasks')
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    aw, ah = map(int, args.aspect.split(':'))
    if aw <= 0 or ah <= 0 or (args.width is not None and args.width <= 0):
        parser.error('Aspect and width must be positive')
    # Limit to live displays: the full dump may repeat historical tasks in LAST ANR.
    dump = android(args.host, 'dumpsys', 'window', 'displays')
    tasks = []
    # Only the task's own fields, before any ActivityRecord or child task.
    for match in re.finditer(r'^([ ]*)\* Task\{[^\n]*#(\d+)[^\n]*\n', dump, re.M):
        header = match.group()
        if not re.search(r'A=\d+:' + re.escape(args.package) + r'[ }]', header):
            continue
        if 'mode=freeform' not in header or 'visible=true' not in header:
            continue
        task = int(match[2])
        if args.task is not None and task != args.task:
            continue
        body = dump[match.end():]
        body = re.split(r'^\s*\* (?:Task\{|ActivityRecord\{)', body, maxsplit=1, flags=re.M)[0]
        bounds = re.search(r'bounds=\[(\d+),(\d+)\]\[(\d+),(\d+)\]', body)
        caption = re.search(r'type=captionBar attachedInsets=Insets\{left=0, top=(\d+), right=0, bottom=0\} visible=true', body)
        if bounds and caption:
            tasks.append((task, list(map(int, bounds.groups())), int(caption[1])))
    if len(tasks) != 1:
        raise SystemExit('Expected exactly one visible decorated freeform task; use --task to select')
    task, old, caption = tasks[0]
    size = re.findall(r'(?:Physical|Override) size: (\d+)x(\d+)', android(args.host, 'wm', 'size'))
    if not size:
        raise SystemExit('Cannot read Android display bounds')
    dw, dh = map(int, size[-1])
    width = min(args.width or old[2] - old[0], dw)
    if caption >= dh:
        raise SystemExit('Caption does not fit in the display')
    width = min(width, (dh - caption) * aw // ah)
    height = math.ceil(width * ah / aw) + caption
    x = max(0, min(old[0], dw - width))
    y = max(0, min(old[1], dh - height))
    new = [x, y, x + width, y + height]
    result = dict(package=args.package, task=task, captionHeight=caption,
                  contentSize=[width, height-caption], oldBounds=old,
                  newBounds=new, applied=args.apply)
    if args.apply:
        android(args.host, 'am', 'task', 'resize', task, *new)
        # Host placement is independent of Android task coordinates. A newly created
        # caption surface can briefly be short, then grow below the desktop work area.
        helper = Path(__file__).with_name('waydroid-fit-host.py').read_text()
        for attempt in range(10):
            time.sleep(.3)
            placement = subprocess.check_output(
                ['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=10', args.desktop_host,
                 shlex.join(['python3', '-', args.package, str(width), str(height)])],
                input=helper, text=True, timeout=15)
            result['hostPlacement'] = json.loads(placement)
            if result['hostPlacement']['matchedWindows'] == 1:
                break
        else:
            raise SystemExit('Task resized, but no unique matching host window; placement unchanged')
        if result['hostPlacement']['active']:
            android(args.host, 'am', 'task', 'focus', task)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
