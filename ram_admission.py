"""Shared memory admission and privacy-safe decision reporting."""

import json
import logging
import os
from pathlib import Path
import tempfile
import time

import resource_monitor


APPS = ('smartinis', 'open-webui')
MIB = 1024 ** 2
LOGGER = logging.getLogger(__name__)


def memory_decision(required_mib):
    available = resource_monitor.current_memory_headroom()
    return {
        'available_mib': available // MIB if available is not None else None,
        'required_mib': required_mib,
        'admitted': not required_mib or (
            available is not None and available >= required_mib * MIB
        ),
    }


def record(root, app, result):
    """Persist and log changes in admission state per app."""
    path = Path(root) / f'.smartinis-memory-{app}.json'
    try:
        previous = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
        if (previous.get('admitted'), previous.get('required_mib')) == (
            result['admitted'], result['required_mib'],
        ):
            return
        LOGGER.warning('RAM admission %s %s', app, json.dumps(result))
        with tempfile.NamedTemporaryFile(
            dir=root, prefix='.memory-', mode='w', encoding='utf-8', delete=False,
        ) as file:
            pending = Path(file.name)
            try:
                json.dump({**result, 'time': time.time()}, file)
                file.close()
                os.replace(pending, path)
            finally:
                pending.unlink(missing_ok=True)
    except (OSError, ValueError):
        LOGGER.exception('Could not record RAM admission for %s', app)


def recent(root):
    results = {}
    for app in APPS:
        try:
            path = Path(root) / f'.smartinis-memory-{app}.json'
            results[app] = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
    return results
