"""Read-only Linux resource snapshot for SMARTINI's operators."""

import argparse
from datetime import datetime, timezone
import http.client
import json
import os
from pathlib import Path
import re
import shutil
import time


CGROUP_ROOT = Path('/sys/fs/cgroup')
OLLAMA_RESPONSE_LIMIT = 1024 * 1024


def read_text(path):
    try:
        return path.read_text(encoding='ascii')
    except (OSError, UnicodeError):
        return ''


def integer(value):
    if type(value) not in (int, str):
        return None
    try:
        number = int(value)
    except ValueError:
        return None
    return number if number >= 0 else None


def proc_bytes(text, key):
    match = re.search(rf'^{key}:[ \t]+(\d+) kB$', text, re.MULTILINE)
    return int(match[1]) * 1024 if match else None


def sample_cpu(proc):
    fields = read_text(proc / 'stat').splitlines()
    if not fields or not fields[0].startswith('cpu '):
        return None
    counters = [integer(value) for value in fields[0].split()[1:9]]
    if len(counters) != 8 or None in counters:
        return None
    return sum(counters), counters[3] + counters[4]


def cpu_busy(before, after):
    if before is None or after is None:
        return None
    elapsed = after[0] - before[0]
    idle = after[1] - before[1]
    return round(100 * (elapsed - idle) / elapsed, 2) if 0 <= idle <= elapsed and elapsed else None


def pressure(proc, resource):
    text = read_text(proc / 'pressure' / resource)
    result = {}
    for kind in ('some', 'full'):
        match = re.search(rf'^{kind} avg10=(\d+(?:\.\d+)?)\b', text, re.MULTILINE)
        result[kind] = float(match[1]) if match and float(match[1]) <= 100 else None
    return result


def cgroup_resources(proc, cgroups, pid):
    entry = next((line[3:] for line in read_text(proc / str(pid) / 'cgroup').splitlines()
                  if line.startswith('0::/')), None)
    if entry is None or '..' in Path(entry).parts:
        return None
    current = cgroups / entry.lstrip('/')
    groups = [current, *(parent for parent in current.parents
                          if parent == cgroups or cgroups in parent.parents)]
    limits, headroom, quotas = [], [], []
    memory_observed = True
    cpu_observed = True
    for group in groups:
        memory = read_text(group / 'memory.max').strip()
        limit = integer(memory)
        if limit is not None:
            limits.append(limit)
            used = integer(read_text(group / 'memory.current').strip())
            if used is not None:
                headroom.append(max(0, limit - used))
            else:
                memory_observed = False
        elif memory != 'max' and group != cgroups:
            memory_observed = False
        quota = read_text(group / 'cpu.max').split()
        if len(quota) == 2:
            count, period = map(integer, quota)
            if count is not None and period:
                quotas.append(count / period)
            elif quota[0] != 'max' or not period:
                cpu_observed = False
        elif group != cgroups:
            cpu_observed = False
    return {
        'memory_limit_bytes': min(limits, default=None),
        'memory_headroom_bytes': min(headroom, default=None),
        'memory_constraints_observed': memory_observed,
        'cpu_quota_cores': min(quotas, default=None),
        'cpu_constraints_observed': cpu_observed,
    }


def effective_memory(host_value, cgroup, field):
    if host_value is None or cgroup is None or not cgroup['memory_constraints_observed']:
        return None
    value = cgroup[field]
    return min(host_value, value) if value is not None else host_value


def current_memory_headroom(proc=Path('/proc'), cgroups=CGROUP_ROOT):
    """Read admission headroom without sampling CPU or querying Ollama."""
    host_available = proc_bytes(read_text(proc / 'meminfo'), 'MemAvailable')
    return effective_memory(host_available, cgroup_resources(proc, cgroups, 'self'),
                            'memory_headroom_bytes')


def gpu_resources(drm):
    devices = []
    for card in sorted(drm.glob('card[0-9]*')):
        if not re.fullmatch(r'card\d+', card.name):
            continue
        device = card / 'device'
        if read_text(device / 'vendor').strip() != '0x1002':
            continue
        fields = {
            'vram_total_bytes': 'mem_info_vram_total',
            'vram_used_bytes': 'mem_info_vram_used',
            'gtt_total_bytes': 'mem_info_gtt_total',
            'gtt_used_bytes': 'mem_info_gtt_used',
            'busy_percent': 'gpu_busy_percent',
        }
        sensors = sorted(device.glob('hwmon/hwmon*/temp1_input'))
        temperature = integer(read_text(sensors[0]).strip()) if sensors else None
        readings = {key: integer(read_text(device / name).strip()) for key, name in fields.items()}
        if readings['busy_percent'] is not None and readings['busy_percent'] > 100:
            readings['busy_percent'] = None
        devices.append({'device': card.name, **readings,
                        'temperature_celsius': temperature / 1000 if temperature is not None else None})
    return devices or None


def ollama_get(port, path):
    connection = http.client.HTTPConnection('127.0.0.1', port, timeout=0.5)
    try:
        connection.request('GET', path)
        with connection.getresponse() as response:
            if response.status != 200:
                return None
            body = response.read(OLLAMA_RESPONSE_LIMIT + 1)
            if len(body) > OLLAMA_RESPONSE_LIMIT:
                return None
        result = json.loads(body)
        return result if isinstance(result, dict) else None
    except (OSError, http.client.HTTPException, ValueError, RecursionError):
        return None
    finally:
        connection.close()


def ollama_resources(port):
    version = (ollama_get(port, '/api/version') or {}).get('version')
    models = (ollama_get(port, '/api/ps') or {}).get('models')
    resident = None
    if isinstance(models, list) and all(isinstance(item, dict) and isinstance(item.get('name'), str)
                                        for item in models):
        resident = [{'name': item['name'],
                     'size_bytes': integer(item.get('size')),
                     'vram_bytes': integer(item.get('size_vram')),
                     'context_length': integer(item.get('context_length'))} for item in models]
    return {'version': version if isinstance(version, str) else None, 'resident_models': resident}


def disk_resources(path):
    try:
        usage = shutil.disk_usage(path)
    except OSError:
        return None
    return {'total_bytes': usage.total, 'free_bytes': usage.free}


def snapshot(path, *, port=11434, pids=(), proc=Path('/proc'), cgroups=CGROUP_ROOT,
             drm=Path('/sys/class/drm'), interval=0.2):
    started = time.monotonic()
    before = sample_cpu(proc)
    cgroup = cgroup_resources(proc, cgroups, 'self')
    meminfo = read_text(proc / 'meminfo')
    total = proc_bytes(meminfo, 'MemTotal')
    available = proc_bytes(meminfo, 'MemAvailable')
    try:
        affinity = len(os.sched_getaffinity(0))
    except (AttributeError, OSError):
        affinity = None
    disk = disk_resources(path)
    gpu = gpu_resources(drm)
    ollama = ollama_resources(port) if port is not None else None
    time.sleep(max(0, interval - (time.monotonic() - started)))
    busy = cpu_busy(before, sample_cpu(proc))
    return {
        'schema_version': 1,
        'observed_at': datetime.now(timezone.utc).isoformat(),
        'collection_ms': round(1000 * (time.monotonic() - started)),
        'cpu': {'source': '/proc/stat, scheduler affinity', 'logical_cpus': os.cpu_count(),
                'affinity_cpus': affinity, 'busy_percent': busy},
        'memory': {'source': '/proc/meminfo, cgroup v2',
                   'host_total_bytes': total, 'host_available_bytes': available,
                   'swap_total_bytes': proc_bytes(meminfo, 'SwapTotal'),
                   'swap_free_bytes': proc_bytes(meminfo, 'SwapFree'),
                   'effective_total_bytes': effective_memory(total, cgroup, 'memory_limit_bytes'),
                   'effective_headroom_bytes': effective_memory(available, cgroup, 'memory_headroom_bytes')},
        'cgroup': {'source': 'cgroup v2, collector scope', 'reading': cgroup},
        'pressure': {'source': '/proc/pressure', 'avg10_percent': {
            resource: pressure(proc, resource) for resource in ('cpu', 'memory', 'io')}},
        'disk': {'source': 'filesystem capacity', 'reading': disk},
        'gpu': {'source': 'AMD DRM sysfs', 'devices': gpu},
        'ollama': {'source': 'local Ollama version and residency endpoints', 'reading': ollama},
        'processes': {'source': '/proc/PID/status', 'readings': [
            {'pid': pid, 'rss_bytes': proc_bytes(read_text(proc / str(pid) / 'status'), 'VmRSS')}
            for pid in pids]},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--path', type=Path, default=Path.cwd(), help='Filesystem to measure')
    parser.add_argument('--ollama-port', type=int, default=11434, choices=range(1, 65536), metavar='PORT')
    parser.add_argument('--no-ollama', action='store_true', help='Skip local HTTP metadata reads')
    parser.add_argument('--pid', action='append', type=int, default=[], help='Process RSS to sample, repeatable')
    args = parser.parse_args()
    if any(pid < 1 for pid in args.pid):
        parser.error('--pid must be a positive process ID')
    print(json.dumps(snapshot(args.path, port=None if args.no_ollama else args.ollama_port,
                              pids=args.pid), indent=2))


if __name__ == '__main__':
    main()
