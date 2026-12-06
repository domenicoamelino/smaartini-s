import subprocess
import sys
import unittest
from unittest.mock import Mock, patch

import recap_resources
import test_review
import traffic_control


review = test_review.review


class RecapQueue(unittest.TestCase):
    setUp = test_review.ReviewTests.setUp
    action = test_review.ReviewTests.action

    def view(self):
        return review.view(self.root, self.job['id'], 'alice')

    def test_process_exit_after_publish_write_reuses_checkpoint(self):
        self.action('approve')
        task = self.action('regenerate')['task']
        script = """
import os
from pathlib import Path
import sys
import meeting_review as review
publish = review._publish
def crash_before_commit(*args, **kwargs):
    publish(*args, **kwargs)
    os._exit(73)
review._publish = crash_before_commit
review.process_next(Path(sys.argv[1]), lambda *unused: 'A generated and checkpointed draft.')
"""
        child = subprocess.run([sys.executable, '-B', '-c', script, str(self.root)], timeout=15)
        self.assertEqual(child.returncode, 73)
        with review.connection(self.root) as db:
            self.assertEqual(db.execute('SELECT status FROM tasks WHERE key=?', (task,)).fetchone()[0], 'running')
            self.assertEqual(db.execute('SELECT count(*) FROM revisions').fetchone()[0], 1)
            self.assertEqual(db.execute('SELECT count(*) FROM recap_checkpoints').fetchone()[0], 1)
            self.assertEqual(db.execute("SELECT count(*) FROM notices WHERE key LIKE 'revision:%'").fetchone()[0], 0)
        review.recover(self.root)
        self.assertEqual(self.view()['pending'], task)
        generate = Mock(side_effect=AssertionError('Checkpoint must avoid rerunning inference'))
        self.assertTrue(review.process_next(self.root, generate))
        self.assertFalse(review.process_next(self.root, generate))
        generate.assert_not_called()
        final = self.view()
        self.assertIn('generated and checkpointed draft', final['report'])
        self.assertEqual(final['last_approved']['revision'], 1)
        self.assertIsNone(final['pending'])
        self.assertEqual([(a['attempt'], a['status']) for a in final['queue_attempts']],
                         [(2, 'completed'), (1, 'interrupted')])
        with review.connection(self.root) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM revisions').fetchone()[0], 2)
            self.assertEqual(db.execute('SELECT count(*) FROM recap_checkpoints').fetchone()[0], 0)
            self.assertEqual(db.execute("SELECT count(*) FROM notices WHERE key LIKE 'revision:%'").fetchone()[0], 1)

    def test_memory_deferral_does_not_depend_on_diagnostic_file(self):
        key = self.action('regenerate')['task']
        defer = Mock(side_effect=recap_resources.ResourceWait('Pressure', 100, 1000))
        self.assertTrue(review.process_next(self.root, defer))
        (self.folder/'review-work'/key/'resource-wait.json').unlink()
        review.recover(self.root)
        self.assertEqual(self.view()['queue_attempts'][0]['status'], 'deferred')
        self.assertIsNone(review.oldest_ready(self.root))
        generate = Mock(return_value='Result after waiting.')
        self.assertFalse(review.process_next(self.root, generate))
        generate.assert_not_called()
        with review.connection(self.root) as db:
            db.execute('UPDATE recap_attempts SET retry_at=0 WHERE task_key=?', (key,))
        self.assertTrue(review.process_next(self.root, generate))
        generate.assert_called_once()

    def test_manual_retry_keeps_attempt_history(self):
        self.action('regenerate')
        self.assertTrue(review.process_next(self.root, Mock(side_effect=ValueError('Synthetic failure'))))
        self.assertEqual(self.view()['queue_attempts'][0]['status'], 'failed')
        self.assertFalse(review.process_next(self.root, Mock()))
        self.action('retry')
        self.assertTrue(review.process_next(self.root, Mock(return_value='A manually retried draft.')))
        self.assertEqual([(a['attempt'], a['status']) for a in self.view()['queue_attempts']],
                         [(2, 'completed'), (1, 'failed')])

    def test_legacy_queued_task_preserves_existing_wait_after_schema_upgrade(self):
        task = self.action('regenerate')['task']
        work = self.folder/'review-work'/task
        work.mkdir(parents=True)
        review.report.save(work/'resource-wait.json', {'waiting': True, 'retry_after': 10**12})
        with review.connection(self.root) as db:
            db.execute('DROP TABLE recap_attempts')
            db.execute('DROP TABLE recap_checkpoints')
        review.init(self.root)
        generate = Mock(return_value='Legacy queued recap.')
        self.assertFalse(review.process_next(self.root, generate))
        review.report.save(work/'resource-wait.json', {'waiting': True, 'retry_after': 0})
        self.assertTrue(review.process_next(self.root, generate))
        self.assertEqual(self.view()['queue_attempts'][0]['attempt'], 1)

    def test_diagnostic_failure_cannot_reverse_completion(self):
        key = self.action('regenerate')['task']
        work = self.folder/'review-work'/key
        work.mkdir(parents=True)
        wait_file = work/'resource-wait.json'
        review.report.save(wait_file, {'waiting': False})
        save = review.report.save

        def fail_only_for_diagnostic(path, value):
            if path == wait_file:
                raise OSError('Synthetic disk error for diagnostic')
            return save(path, value)

        with patch.object(review.report, 'save', side_effect=fail_only_for_diagnostic):
            self.assertTrue(review.process_next(self.root, Mock(return_value='A committed draft.')))
        final = self.view()
        self.assertIsNone(final['error'])
        self.assertEqual(final['queue_attempts'][0]['status'], 'completed')
        self.assertIn('A committed draft', final['report'])

    def test_owner_cancellation_discards_only_unpublished_checkpoint(self):
        self.action('approve')
        key = self.action('regenerate')['task']
        with review.connection(self.root) as db:
            db.execute('INSERT INTO recap_checkpoints VALUES (?,?,?)',
                       (key, 'synthetic-fingerprint', 'Unpublished draft'))
        with self.assertRaises(KeyError):
            traffic_control.cancel(test_review.worker, 'bob', 'meeting-recap', key)
        traffic_control.cancel(test_review.worker, 'alice', 'meeting-recap', key)
        final = self.view()
        self.assertIsNone(final['pending'])
        self.assertEqual(final['last_approved']['revision'], 1)
        with review.connection(self.root) as db:
            self.assertEqual(db.execute('SELECT status FROM tasks WHERE key=?', (key,)).fetchone()[0], 'cancelled')
            self.assertEqual(db.execute('SELECT count(*) FROM recap_checkpoints').fetchone()[0], 0)
