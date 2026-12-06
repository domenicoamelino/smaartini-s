"""Operating policy shared by workers that use the same archive."""

import argparse
from dataclasses import dataclass
import json
import os
from pathlib import Path
import tempfile


POLICY_FILE = '.smartinis-operating-policy.json'
DRAIN_FILE = '.smartinis-drain'
MODES = {
    'normal': frozenset({'audio', 'meeting-recap', 'notes', 'research', 'ingestion', 'coding'}),
    'audio': frozenset({'audio', 'meeting-recap'}),
    'coding': frozenset({'coding'}),
    'nightly': frozenset({'ingestion'}),
    'protection': frozenset(),
}
LIMITS = ('min_available_mib', 'min_free_disk_mib')
MAX_POLICY_CHARS = 4096
MEMORY_WAIT_REASON = 'Effective memory headroom is low or unavailable'


@dataclass(frozen=True)
class Decision:
    configured_mode: str
    effective_mode: str
    reason: str | None = None

    def allows(self, workload):
        return workload in MODES[self.effective_mode]

    def defer_reason(self, workload):
        if self.allows(workload):
            return None
        return self.reason or f'Operating mode {self.effective_mode} defers this workload'


def settings(root):
    root = Path(root)
    if not root.is_dir():
        raise ValueError('Archive directory does not exist')
    path = root / POLICY_FILE
    if path.is_symlink():
        raise ValueError('Operating policy must be a regular file')
    try:
        with path.open(encoding='utf-8') as file:
            data = file.read(MAX_POLICY_CHARS + 1)
    except FileNotFoundError:
        return {'mode': 'normal'}
    if len(data) > MAX_POLICY_CHARS:
        raise ValueError('Operating policy is too large')
    value = json.loads(data)
    if not isinstance(value, dict) or set(value) - {'mode', *LIMITS}:
        raise ValueError('Unexpected operating policy fields')
    mode = value.get('mode')
    if not isinstance(mode, str) or mode not in MODES:
        raise ValueError('Unknown operating mode')
    for key in LIMITS:
        if key in value and (type(value[key]) is not int or value[key] < 0):
            raise ValueError(f'{key} must be a nonnegative integer')
    return value


def drain_requested(root):
    try:
        (Path(root) / DRAIN_FILE).lstat()
    except FileNotFoundError:
        return False
    return True


def decision(root, *, report_memory=False):
    try:
        config = settings(root)
    except (OSError, ValueError, RecursionError):
        return Decision('unknown', 'protection', 'Operating policy is invalid or unreadable')
    mode = config['mode']
    try:
        if drain_requested(root):
            return Decision(mode, 'protection', 'Heavy work paused for maintenance')
    except OSError:
        return Decision(mode, 'protection', 'Maintenance status is unreadable')
    if mode == 'protection':
        return Decision(mode, mode)
    if config.get('min_available_mib'):
        from ram_admission import memory_decision, record
        memory = memory_decision(config['min_available_mib'])
        if report_memory:
            record(root, 'smartinis', memory)
        if not memory['admitted']:
            return Decision(mode, 'protection', MEMORY_WAIT_REASON)
    if config.get('min_free_disk_mib'):
        from resource_monitor import disk_resources
        disk = disk_resources(root)
        if disk is None or disk['free_bytes'] < config['min_free_disk_mib'] * 1024 ** 2:
            return Decision(mode, 'protection', 'Archive storage headroom is low or unavailable')
    return Decision(mode, mode)


def memory_wait_reason(root):
    reason = decision(root).reason
    if reason == MEMORY_WAIT_REASON:
        return 'Waiting for available RAM. Your submission remains queued.'


def set_mode(root, mode, **limits):
    if mode not in MODES:
        raise ValueError('Unknown operating mode')
    if set(limits) - set(LIMITS) or any(type(value) is not int or value < 0 for value in limits.values()):
        raise ValueError('Policy limits must be nonnegative integers')
    root = Path(root)
    if not root.is_dir():
        raise ValueError('Archive directory does not exist')
    try:
        current = settings(root)
    except (OSError, ValueError, RecursionError) as exc:
        if set(limits) != set(LIMITS):
            raise ValueError('Repair invalid policy by setting both limits explicitly') from exc
        current = {}
    file = tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=root,
                                       prefix='.operating-policy-', delete=False)
    pending = Path(file.name)
    try:
        with file:
            json.dump({**current, **limits, 'mode': mode}, file)
            file.write('\n')
            file.flush()
            os.fsync(file.fileno())
        os.replace(pending, root / POLICY_FILE)
        if os.name == 'posix':
            fd = os.open(root, os.O_RDONLY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
    finally:
        pending.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True, help='Shared SMARTINI’s archive directory')
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('status')
    update = commands.add_parser('set')
    update.add_argument('mode', choices=MODES)
    for name in LIMITS:
        update.add_argument('--' + name.replace('_', '-'), type=int)
    args = parser.parse_args()
    if args.command == 'set':
        try:
            set_mode(args.root, args.mode, **{name: value for name in LIMITS
                                             if (value := getattr(args, name)) is not None})
        except (ValueError, OSError) as exc:
            parser.error(str(exc))
    current = decision(args.root)
    print(json.dumps({'configured_mode': current.configured_mode, 'effective_mode': current.effective_mode,
                      'reason': current.reason, 'eligible_workloads': sorted(MODES[current.effective_mode])},
                     indent=2))


if __name__ == '__main__':
    main()
