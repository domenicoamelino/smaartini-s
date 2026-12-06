import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

import heavy_gate
import meeting_worker as worker
import resource_monitor


class HeavyDispatch(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        for fixture in (
            patch.object(worker, 'ROOT', self.root),
            patch.object(worker, 'DB', self.root / 'jobs.sqlite3'),
            patch.dict(os.environ, {'SMARTINIS_NOTES_ENABLED': '0',
                                    'SMARTINIS_TEXT_ENABLED': '0',
                                    'SMARTINIS_MIN_HEAVY_HEADROOM_MIB': '8'}),
        ):
            fixture.start()
            self.addCleanup(fixture.stop)
        worker.init()

    def queue(self, key):
        with worker.connect() as db:
            db.execute("INSERT INTO jobs (id,created,state) VALUES (?,1,'queued')", (key,))

    def test_low_or_unknown_headroom_defers_audio_and_recap(self):
        self.queue('queued')
        with patch.object(resource_monitor, 'current_memory_headroom') as headroom, \
                patch.object(worker, 'process') as process, \
                patch.object(worker.review, 'process_next') as recap:
            for value in (None, 0, 8 * 1024 ** 2 - 1):
                with self.subTest(headroom=value):
                    headroom.return_value = value
                    self.assertFalse(worker.worker_step())
                    self.assertEqual(worker.get_job('queued')['state'], 'queued')
            process.assert_not_called()
            recap.assert_not_called()

    def test_both_dispatch_modes_hold_existing_lock_during_recap(self):
        def recap(root, _):
            with heavy_gate.slot(root) as acquired:
                self.assertFalse(acquired)
            return True

        with patch.object(resource_monitor, 'current_memory_headroom', return_value=8 * 1024 ** 2), \
                patch.object(worker.review, 'process_next', side_effect=recap):
            self.assertTrue(worker.worker_step())
            with patch.dict(os.environ, {'SMARTINIS_NOTES_ENABLED': '1'}), \
                    patch('notes_dispatch.review.oldest_ready', return_value=1), \
                    patch('notes_dispatch.notes.oldest', return_value=None), \
                    patch('notes_dispatch.recap_resources.enabled', return_value=True):
                self.assertTrue(worker.worker_step())

    def test_interrupted_process_cannot_overlap_and_recovers_one_claim(self):
        self.queue('job')
        script = """
import sys
from pathlib import Path
import heavy_gate
import meeting_worker as worker
worker.ROOT = Path(sys.argv[1])
worker.DB = worker.ROOT / 'jobs.sqlite3'
with heavy_gate.slot(worker.ROOT) as acquired:
    if not acquired or heavy_gate.claim_audio(worker.connect)['id'] != 'job':
        raise SystemExit(2)
    sys.stdin.read()
"""
        child = subprocess.Popen([sys.executable, '-B', '-c', script, str(self.root)],
                                 stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                 stderr=subprocess.PIPE, text=True)
        self.addCleanup(child.stderr.close)
        self.addCleanup(child.stdout.close)
        self.addCleanup(child.stdin.close)
        try:
            deadline = time.monotonic() + 8
            while worker.get_job('job')['state'] != 'transcribing':
                if child.poll() is not None or time.monotonic() >= deadline:
                    self.fail('Competing process did not claim the synthetic job')
                time.sleep(0.02)
            with patch.object(resource_monitor, 'current_memory_headroom', return_value=16 * 1024 ** 2), \
                    patch.object(worker, 'process') as process:
                self.assertFalse(worker.worker_step())
                process.assert_not_called()
        finally:
            if child.poll() is None:
                child.kill()
            child.wait(timeout=8)
        worker.recover()
        self.assertEqual(worker.get_job('job')['state'], 'queued')

        def finish(job):
            with worker.connect() as db:
                db.execute("UPDATE jobs SET state='completed' WHERE id=?", (job['id'],))

        with patch.object(resource_monitor, 'current_memory_headroom', return_value=16 * 1024 ** 2), \
                patch.object(worker, 'process', side_effect=finish) as process:
            self.assertTrue(worker.worker_step())
            self.assertFalse(worker.worker_step())
            process.assert_called_once()
        self.assertEqual(worker.get_job('job')['state'], 'completed')
        with worker.connect() as db:
            self.assertEqual(db.execute('SELECT count(*) FROM jobs').fetchone()[0], 1)

    def test_intake_and_reads_stay_available_during_heavy_work(self):
        with heavy_gate.slot(self.root) as acquired:
            self.assertTrue(acquired)
            session = worker.create_session('owner', 'request')
            self.assertEqual(session['state'], 'waiting_upload')
            self.assertEqual(worker.get_job(session['id'])['state'], 'waiting_upload')
            self.assertFalse(worker.worker_step())

    def test_absent_floor_preserves_existing_admission(self):
        with patch.dict(os.environ, {'SMARTINIS_MIN_HEAVY_HEADROOM_MIB': ''}), \
                patch.object(resource_monitor, 'current_memory_headroom') as headroom:
            with heavy_gate.worker_slot(self.root) as acquired:
                self.assertTrue(acquired)
            headroom.assert_not_called()

    def test_invalid_floors_are_rejected(self):
        for setting in ('0', '-1', 'invalid'):
            with self.subTest(setting=setting), \
                    patch.dict(os.environ, {'SMARTINIS_MIN_HEAVY_HEADROOM_MIB': setting}), \
                    self.assertRaisesRegex(ValueError, 'positive integer'):
                heavy_gate.worker_memory_floor()
