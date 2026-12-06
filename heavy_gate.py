"""Non-blocking, process-safe resource slot shared by SMARTINI and ingestion."""
from contextlib import contextmanager
import os
import time
from pathlib import Path


def worker_memory_floor():
    """Optional minimum effective memory headroom for new worker claims."""
    setting = os.environ.get('SMARTINIS_MIN_HEAVY_HEADROOM_MIB', '').strip()
    if not setting:
        return None
    try:
        floor = int(setting)
    except ValueError as exc:
        raise ValueError('SMARTINIS_MIN_HEAVY_HEADROOM_MIB must be a positive integer') from exc
    if floor <= 0:
        raise ValueError('SMARTINIS_MIN_HEAVY_HEADROOM_MIB must be a positive integer')
    return floor * 1024 ** 2


@contextmanager
def worker_slot(root):
    """Hold the archive slot through the durable claim and heavy execution."""
    with slot(root) as acquired:
        if acquired:
            required = worker_memory_floor()
            if required is not None:
                from resource_monitor import current_memory_headroom
                available = current_memory_headroom()
                acquired = available is not None and available >= required
        yield acquired


def claim_audio(connect):
    """Claim the oldest queued audio row while the caller owns the archive slot."""
    with connect() as db:
        db.execute('BEGIN IMMEDIATE')
        row = db.execute(
            "SELECT * FROM jobs WHERE state='queued' ORDER BY created,id LIMIT 1"
        ).fetchone()
        if row is None:
            return None
        db.execute("UPDATE jobs SET state='transcribing',updated=? WHERE id=?",
                   (time.time(), row['id']))
        return dict(row)


@contextmanager
def slot(root):
    path = Path(root) / '.smartinis-heavy.lock'
    fd = os.open(path, os.O_RDWR | os.O_CREAT | getattr(os,'O_NOFOLLOW',0), 0o600)
    handle = os.fdopen(fd,'r+b',buffering=0)
    acquired = False
    try:
        try:
            if os.name == 'nt':
                import msvcrt
                if path.stat().st_size == 0:
                    handle.write(b'0')
                handle.seek(0)
                msvcrt.locking(handle.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(handle,fcntl.LOCK_EX | fcntl.LOCK_NB)
            acquired = True
        except (BlockingIOError, PermissionError, OSError) as exc:
            if isinstance(exc,OSError) and exc.errno not in (11,13,35,36):
                raise
        yield acquired
    finally:
        if acquired:
            if os.name=='nt':
                import msvcrt
                handle.seek(0)
                msvcrt.locking(handle.fileno(),msvcrt.LK_UNLCK,1)
            else:
                import fcntl
                fcntl.flock(handle,fcntl.LOCK_UN)
        handle.close()
