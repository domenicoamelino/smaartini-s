from contextlib import closing
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import heavy_gate
import ingest_meetings
import notes_dispatch
import operating_policy
import recap_resources
import research_jobs
import resource_monitor
import test_review
import traffic_control


class PolicySettings(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)

    def test_default_and_mode_matrix(self):
        self.assertEqual(operating_policy.decision(self.root).effective_mode, 'normal')
        expected = {
            'audio': {'audio', 'meeting-recap'},
            'coding': {'coding'},
            'nightly': {'ingestion'},
            'normal': {'audio', 'meeting-recap', 'notes', 'research', 'ingestion', 'coding'},
            'protection': set(),
        }
        for mode, allowed in expected.items():
            operating_policy.set_mode(self.root, mode)
            decision = operating_policy.decision(self.root)
            self.assertEqual(decision.effective_mode, mode)
            self.assertEqual({name for name in expected['normal'] if decision.allows(name)}, allowed)
            self.assertFalse(decision.allows('unregistered-workload'))

    def test_bad_file_protects_and_requires_an_explicit_repair(self):
        (self.root / operating_policy.POLICY_FILE).write_text('{"mode": "nightly", "min_free_disk_mib":true}')
        result = operating_policy.decision(self.root)
        self.assertEqual(result.configured_mode, 'unknown')
        self.assertEqual(result.effective_mode, 'protection')
        with self.assertRaisesRegex(ValueError, 'both limits'):
            operating_policy.set_mode(self.root, 'normal')
        operating_policy.set_mode(self.root, 'normal', min_free_disk_mib=0, min_available_mib=0)
        self.assertTrue(operating_policy.decision(self.root).allows('notes'))

    def test_configured_limits_protect_and_recover_without_a_mode_write(self):
        operating_policy.set_mode(self.root, 'audio', min_available_mib=10, min_free_disk_mib=20)
        operating_policy.set_mode(self.root, 'nightly')
        with patch.object(resource_monitor, 'current_memory_headroom') as memory, \
                patch.object(resource_monitor, 'disk_resources') as disk:
            for ram, free in ((None, 20 * 1024**2), (9 * 1024**2, 20 * 1024**2),
                              (10 * 1024**2, None), (10 * 1024**2, 19 * 1024**2)):
                with self.subTest(ram=ram, free=free):
                    memory.return_value = ram
                    disk.return_value = {'free_bytes': free} if free is not None else None
                    self.assertEqual(operating_policy.decision(self.root).effective_mode, 'protection')
            memory.return_value = 10 * 1024**2
            disk.return_value = {'free_bytes': 20 * 1024**2}
            result = operating_policy.decision(self.root)
            self.assertTrue(result.allows('ingestion'))
            self.assertEqual(result.configured_mode, 'nightly')

    def test_mode_change_does_not_release_an_owned_heavy_slot(self):
        with heavy_gate.slot(self.root) as acquired:
            self.assertTrue(acquired)
            operating_policy.set_mode(self.root, 'coding')
            with heavy_gate.slot(self.root) as second:
                self.assertFalse(second)
        with heavy_gate.slot(self.root) as after:
            self.assertTrue(after)


class PipelinePolicy(unittest.TestCase):
    setUp = test_review.ReviewTests.setUp
    action = test_review.ReviewTests.action

    def test_coding_defers_worker_claims_in_both_paths_and_preserves_intake(self):
        worker = test_review.worker
        operating_policy.set_mode(self.root, 'coding')
        upload = worker.create_session('alice', 'policy-intake')
        self.assertEqual(worker.get_job(upload['id'])['state'], 'waiting_upload')
        with worker.connect() as db:
            db.execute("UPDATE jobs SET state='queued' WHERE id=?", (upload['id'],))
        with patch.object(worker, 'process') as process, patch.object(worker.review, 'process_next') as recap:
            for enabled in ('0', '1'):
                with patch.dict(os.environ, {'SMARTINIS_NOTES_ENABLED': enabled}):
                    self.assertFalse(worker.worker_step())
            process.assert_not_called()
            recap.assert_not_called()
        self.assertEqual(worker.get_job(upload['id'])['state'], 'queued')
        operating_policy.set_mode(self.root, 'normal')
        with patch.dict(os.environ, {'SMARTINIS_NOTES_ENABLED': '0'}), patch.object(worker, 'process') as process:
            self.assertTrue(worker.worker_step())
            self.assertEqual(process.call_args.args[0]['id'], upload['id'])

    def test_audio_mode_ignores_older_notes_and_preserves_memory_checks(self):
        worker = test_review.worker
        self.action('regenerate')
        operating_policy.set_mode(self.root, 'audio')
        with patch.object(notes_dispatch.notes, 'oldest', return_value=0) as older_notes, \
                patch.object(notes_dispatch.notes_models, 'available_mb', return_value=0), \
                patch.object(recap_resources, 'enabled', return_value=False), \
                patch.object(worker.review, 'process_next', return_value=True) as recap:
            self.assertFalse(notes_dispatch.step(worker))
            recap.assert_not_called()
            older_notes.assert_not_called()
        with patch.object(recap_resources, 'enabled', return_value=True), \
                patch.object(worker.review, 'process_next', return_value=True) as recap:
            self.assertTrue(notes_dispatch.step(worker))
            recap.assert_called_once()

    def test_status_explains_policy_deferral_for_own_queue(self):
        worker = test_review.worker
        self.action('regenerate')
        operating_policy.set_mode(self.root, 'nightly')
        state = traffic_control.snapshot(worker, 'alice')
        self.assertEqual(state['operating_policy']['effective_mode'], 'nightly')
        self.assertIn('nightly', state['jobs'][0]['reason'])
        self.assertEqual(traffic_control.snapshot(worker, 'bob')['jobs'], [])

    def test_ingestion_policy_holds_without_contacting_open_webui(self):
        config = {'meetings_root': str(self.root)}
        client = Mock()
        operating_policy.set_mode(self.root, 'coding')
        value = ingest_meetings.sync(client, config, Mock(), apply=True)
        self.assertTrue(value['deferred'])
        self.assertIn('coding', value['deferred_reason'])
        self.assertEqual(client.mock_calls, [])

    def test_nightly_ingestion_excludes_only_active_work_from_admission(self):
        self.action('regenerate')
        config = {'meetings_root': str(self.root)}
        operating_policy.set_mode(self.root, 'nightly')
        worker = test_review.worker
        session = worker.create_session('alice', 'another-upload')
        with patch.object(ingest_meetings, '_sync') as sync:
            ingest_meetings.sync(Mock(), config, Mock(), apply=True)
            busy = sync.call_args.args[-1]
            self.assertFalse(busy(self.root))
            with worker.connect() as db:
                db.execute("UPDATE jobs SET state='transcribing' WHERE id=?", (session['id'],))
            self.assertTrue(busy(self.root))
        self.assertTrue(ingest_meetings.worker_busy(self.root))

    def test_research_policy_pause_preserves_remaining_queue_time(self):
        research_jobs.init(self.root)
        task = research_jobs.submit(self.root, 'alice', 'policy-smoke', 'Find museum hours', 'web')
        with closing(research_jobs.connect(self.root)) as db, db:
            db.execute('UPDATE research_jobs SET ready_at=? WHERE id=?', (1000, task))
        operating_policy.set_mode(self.root, 'nightly')
        run = Mock(return_value={'answer': 'Synthetic answer'})
        with patch.object(research_jobs, 'run', run), patch.object(research_jobs.time, 'time', return_value=2740):
            self.assertFalse(research_jobs.tick(self.root, None, None, None))
        self.assertEqual(research_jobs.get(self.root, 'alice', task)['status'], 'queued')
        run.assert_not_called()
        operating_policy.set_mode(self.root, 'normal')
        with patch.object(research_jobs, 'run', run), patch.object(research_jobs.time, 'time', return_value=6340), \
                patch.object(traffic_control, 'memory', return_value={'available_mb': 9000}):
            self.assertTrue(research_jobs.tick(self.root, None, None, None))
        run.assert_called_once()
        job = research_jobs.get(self.root, 'alice', task)
        self.assertEqual(job['ready_at'], 4600)
        self.assertEqual(job['status'], 'completed')

    def test_expired_external_approval_cannot_resume_after_policy_pause(self):
        research_jobs.init(self.root)
        task = research_jobs.submit(self.root, 'alice', 'paused-approval', 'Find museum hours', 'web')
        with closing(research_jobs.connect(self.root)) as db, db:
            db.execute('UPDATE research_jobs SET ready_at=?,result=? WHERE id=?',
                       (1000, json.dumps({'user_approved': True, 'review': {'expires': 1500}}), task))
        operating_policy.set_mode(self.root, 'coding')
        run = Mock()
        with patch.object(research_jobs.time, 'time', return_value=1100):
            self.assertFalse(research_jobs.tick(self.root, None, None, None))
        operating_policy.set_mode(self.root, 'normal')
        with patch.object(research_jobs, 'run', run), patch.object(research_jobs.time, 'time', return_value=4100), \
                patch.object(traffic_control, 'memory', return_value={'available_mb': 9000}):
            self.assertTrue(research_jobs.tick(self.root, None, None, None))
        run.assert_not_called()
        self.assertIn('approval expired', research_jobs.get(self.root, 'alice', task)['stage'])
