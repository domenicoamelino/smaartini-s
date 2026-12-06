"""Drain SMARTINI’s heavy work and bound worker shutdown."""

import argparse
import json
import math
import os
from pathlib import Path
import time

import heavy_gate
import operating_policy


WORKER_SHUTDOWN_SECONDS = 10


def wait_for_threads(threads, timeout=WORKER_SHUTDOWN_SECONDS):
    """Share one deadline across all worker threads."""
    deadline = time.monotonic() + timeout
    for thread in threads:
        thread.join(max(0, deadline - time.monotonic()))
    return [thread.name for thread in threads if thread.is_alive()]


def set_draining(root, enabled):
    root = Path(root)
    if not root.is_dir():
        raise ValueError('Archive directory does not exist')
    marker = root / operating_policy.DRAIN_FILE
    if enabled:
        try:
            fd = os.open(marker, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            return
        os.close(fd)
    else:
        marker.unlink(missing_ok=True)
    if os.name == 'posix':
        fd = os.open(root, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def wait_for_drain(root, timeout):
    """Wait for the existing protected job to release its slot."""
    deadline = time.monotonic() + timeout
    while True:
        if not operating_policy.drain_requested(root):
            raise RuntimeError('The drain was cleared while waiting')
        with heavy_gate.slot(root) as acquired:
            if acquired:
                if not operating_policy.drain_requested(root):
                    raise RuntimeError('The drain was cleared while waiting')
                return True
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return False
        time.sleep(min(0.25, remaining))


def status(root):
    policy = operating_policy.decision(root)
    return {'drain_requested': operating_policy.drain_requested(root),
            'configured_mode': policy.configured_mode, 'effective_mode': policy.effective_mode,
            'reason': policy.reason}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True, help='Shared SMARTINI’s archive directory')
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('status')
    drain = commands.add_parser('drain')
    drain.add_argument('--timeout', type=float, default=60, help='Seconds to wait for the heavy work slot')
    commands.add_parser('resume')
    args = parser.parse_args()
    if not args.root.is_dir():
        parser.error('Archive directory does not exist')
    try:
        drained = None
        if args.command == 'drain':
            if not math.isfinite(args.timeout) or args.timeout < 0:
                parser.error('Drain timeout must be a finite nonnegative number')
            set_draining(args.root, True)
            drained = wait_for_drain(args.root, args.timeout)
        elif args.command == 'resume':
            set_draining(args.root, False)
        result = status(args.root)
        if drained is not None:
            result['heavy_slot_drained'] = drained
        print(json.dumps(result, indent=2))
        return 75 if drained is False else 0
    except (OSError, ValueError, RuntimeError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    raise SystemExit(main())
