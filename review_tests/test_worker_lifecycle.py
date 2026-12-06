import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch

import heavy_gate
import operating_policy
import research_jobs
import test_review
import worker_lifecycle as lifecycle


class DrainTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)

    def test_timeout_keeps_admission_paused_and_resume_preserves_policy(self):
        operating_policy.set_mode(self.root, 'nightly')
        with heavy_gate.slot(self.root) as acquired:
            self.assertTrue(acquired)
            lifecycle.set_draining(self.root, True)
            self.assertFalse(lifecycle.wait_for_drain(self.root, 0))
            self.assertTrue(lifecycle.status(self.root)['drain_requested'])
            self.assertFalse(operating_policy.decision(self.root).allows('ingestion'))
        self.assertTrue(lifecycle.wait_for_drain(self.root, 0))
        lifecycle.set_draining(self.root, False)
        self.assertFalse(lifecycle.status(self.root)['drain_requested'])
        self.assertTrue(operating_policy.decision(self.root).allows('ingestion'))

    def test_drain_status_survives_another_cli_invocation(self):
        command = [sys.executable, '-B', '-m', 'worker_lifecycle', '--root', str(self.root)]
        subprocess.run([*command, 'drain', '--timeout', '0'], check=True, capture_output=True, timeout=10)
        status = subprocess.check_output([*command, 'status'], text=True, timeout=10)
        self.assertIn('"drain_requested": true', status)
        subprocess.run([*command, 'resume'], check=True, capture_output=True, timeout=10)
        self.assertFalse(lifecycle.status(self.root)['drain_requested'])

    def test_thread_join_shares_the_shutdown_deadline(self):
        first = Mock()
        second = Mock()
        first.is_alive.return_value = False
        second.is_alive.return_value = True
        second.name = 'still-running'
        with patch.object(lifecycle.time, 'monotonic', side_effect=(100, 101, 109)):
            self.assertEqual(lifecycle.wait_for_threads([first, second], 10), ['still-running'])
        first.join.assert_called_once_with(9)
        second.join.assert_called_once_with(1)


class WorkerStopTests(unittest.TestCase):
    setUp = test_review.ReviewTests.setUp
    action = test_review.ReviewTests.action

    def test_drain_preserves_audio_intake(self):
        worker = test_review.worker
        lifecycle.set_draining(self.root, True)
        session = worker.create_session('alice', 'intake-during-maintenance')
        self.assertEqual(worker.get_job(session['id'])['state'], 'waiting_upload')
        with worker.connect() as db:
            db.execute("UPDATE jobs SET state='queued' WHERE id=?", (session['id'],))
        with patch.dict(os.environ, {'SMARTINIS_NOTES_ENABLED': '0'}), patch.object(worker, 'process') as process:
            self.assertFalse(worker.worker_step())
            process.assert_not_called()
        self.assertEqual(worker.get_job(session['id'])['state'], 'queued')

    def test_recap_interruption_can_retry_without_failure_notice(self):
        key = self.action('regenerate')['task']
        review = test_review.review
        review.process_next(self.root, Mock(side_effect=InterruptedError('Stopping')))
        pending = review.view(self.root, self.job['id'], 'alice')
        self.assertEqual(pending['pending'], key)
        self.assertEqual(pending['queue_attempts'][0]['status'], 'interrupted')
        with review.connection(self.root) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM notices WHERE key LIKE 'revision-failed:%'").fetchone()[0], 0)
        generate = Mock(return_value='Resumed draft')
        self.assertTrue(review.process_next(self.root, generate))
        self.assertIn('Resumed draft', review.view(self.root, self.job['id'], 'alice')['report'])

    def test_research_checks_shutdown_before_claim(self):
        research_jobs.init(self.root)
        job = research_jobs.submit(self.root, 'alice', 'shutdown', 'Find museum hours', 'web')
        stop = threading.Event()
        stop.set()
        with patch('traffic_control.memory', return_value={'available_mb': 9000}), \
                patch.object(research_jobs, 'run') as run:
            self.assertFalse(research_jobs.tick(self.root, None, None, None, stop=stop))
        run.assert_not_called()
        self.assertEqual(research_jobs.get(self.root, 'alice', job)['status'], 'queued')

    @unittest.skipUnless(os.name == 'posix', 'Systemd signal handling uses Linux flock')
    def test_real_sigterm_waits_for_cooperative_requeue_and_excludes_duplicate_worker(self):
        worker = test_review.worker
        session = worker.create_session('alice', 'audio-process-stop')
        folder = self.root / 'audio-process-stop'
        folder.mkdir()
        worker.update(session['id'], state='queued', folder=str(folder), filename='smoke.wav')
        env = dict(os.environ, MEETING_ROOT=str(self.root), MEETING_PORT='0', MEETING_API_KEY='s'*40,
                   SMARTINIS_NOTES_ENABLED='0', SMARTINIS_TEXT_ENABLED='0',
                   SMARTINIS_RESEARCH_ENABLED='0', SMARTINIS_MIN_HEAVY_HEADROOM_MIB='')
        entry = """
import time
import meeting_worker as worker
def transcribe(*args, **kwargs):
    (worker.ROOT / 'asr-running').touch()
    if not kwargs['stop'].wait(20):
        raise RuntimeError('Test SIGTERM did not arrive')
    time.sleep(0.15)
    raise InterruptedError('Cooperative shutdown')
worker.asr.transcribe = transcribe
worker.main()
"""
        child = subprocess.Popen([sys.executable, '-B', '-c', entry], env=env,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        with child:
            try:
                deadline = time.monotonic() + 10
                while not (self.root/'asr-running').exists():
                    if child.poll() is not None or time.monotonic() >= deadline:
                        self.fail('Worker did not start its synthetic processing')
                    time.sleep(0.05)
                other = subprocess.run([sys.executable, '-B', '-c', 'import meeting_worker; meeting_worker.main()'],
                                       env=env, capture_output=True, text=True, timeout=10)
                self.assertNotEqual(other.returncode, 0)
                self.assertIn('already owns this archive', other.stderr)
                self.assertEqual(worker.get_job(session['id'])['state'], 'transcribing')
                child.send_signal(signal.SIGTERM)
                output, error = child.communicate(timeout=14)
                self.assertEqual(child.returncode, 0, output + error)
            finally:
                if child.poll() is None:
                    child.kill()
                    child.communicate(timeout=5)
        self.assertEqual(worker.get_job(session['id'])['state'], 'queued')
        with heavy_gate.slot(self.root) as acquired:
            self.assertTrue(acquired)
        resume = r"""
import meeting_worker as worker
def transcribe(*args, **kwargs):
    with (worker.ROOT / 'asr-resumed').open('a') as log:
        log.write('processed\n')
    return {'audio_duration_seconds': 1.0,
            'segments': [{'start': 0, 'end': 1, 'text': 'Synthetic resumed recording.'}]}
worker.asr.transcribe = transcribe
worker.main()
"""
        child = subprocess.Popen([sys.executable, '-B', '-c', resume], env=env,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        with child:
            try:
                deadline = time.monotonic() + 10
                while worker.get_job(session['id'])['state'] != 'completed':
                    if child.poll() is not None or time.monotonic() >= deadline:
                        self.fail('Restarted worker did not finish its existing queued audio')
                    time.sleep(0.05)
                child.send_signal(signal.SIGTERM)
                output, error = child.communicate(timeout=14)
                self.assertEqual(child.returncode, 0, output + error)
            finally:
                if child.poll() is None:
                    child.kill()
                    child.communicate(timeout=5)
        self.assertEqual((self.root/'asr-resumed').read_text().splitlines(), ['processed'])
        self.assertEqual(worker.get_job(session['id'])['state'], 'completed')
