from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import threading
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request

import heavy_gate
import operating_policy
import system_control
import test_notes_http as fixture
import traffic_control
import worker_lifecycle


class FixtureWebUI(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_GET(self):
        cookie = self.headers.get('Cookie', '')
        if self.path != '/api/v1/auths/' or cookie not in ('token=admin-fixture', 'token=regular-fixture'):
            self.send_error(401)
            return
        role = 'admin' if cookie == 'token=admin-fixture' else 'user'
        data = json.dumps({'id': role, 'name': 'Fixture account', 'role': role,
                           'email': 'fixture@example.invalid', 'token': 'must-not-be-exposed'}).encode()
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class SystemControlHTTP(unittest.TestCase):
    def setUp(self):
        fixture.NotesHTTP.setUp(self)
        self.addCleanup(self.close_fixture_worker)
        self.identity.stop()
        self.server.worker_thread = self.thread
        webui = ThreadingHTTPServer(('127.0.0.1', 0), FixtureWebUI)
        thread = threading.Thread(target=webui.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(webui.server_close)
        self.addCleanup(webui.shutdown)
        environment = patch.dict(os.environ, {'MEETING_WEBUI_URL': 'http://127.0.0.1:' + str(webui.server_port)})
        environment.start()
        self.addCleanup(environment.stop)
        sample = {'observed_at': '2000-01-01T00:00:00+00:00', 'cpu': {'busy_percent': 0},
                  'memory': {'host_available_bytes': 123, 'swap_free_bytes': 0},
                  'disk': {'reading': None}, 'gpu': {'devices': None},
                  'ollama': {'reading': {'resident_models': []}}, 'processes': {'private': 'omitted'}}
        snapshot = patch.object(system_control.resource_monitor, 'snapshot', return_value=sample)
        self.sample = snapshot.start()
        self.addCleanup(snapshot.stop)

    def close_fixture_worker(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.env.stop()
        self.tmp.cleanup()

    def call(self, endpoint, user='admin', body=None, csrf=True, extra=None):
        headers = {'Cookie': f'token={user}-fixture', 'X-Meeting-Origin': self.base}
        if body is not None:
            if csrf:
                token = self.call('api/session', user=user)['csrf']
                headers['X-Meeting-CSRF'] = token
            headers.update({'Content-Type': 'application/json', 'Origin': self.base})
        headers.update(extra or {})
        data = json.dumps(body).encode() if body is not None else None
        request = Request(self.base + '/meeting-ui/dashboard/' + endpoint, data=data, headers=headers)
        with self.client.open(request, timeout=5) as response:
            return json.load(response)

    def test_only_verified_admin_can_read_or_change_global_state(self):
        self.assertTrue(self.call('api/session')['system_control'])
        regular = self.call('api/session', user='regular')
        self.assertEqual(regular['user'], {'id': 'user', 'name': 'Fixture account'})
        self.assertFalse(regular['system_control'])
        cases = (
            ('unknown', None, {}, 401),
            ('regular', None, {'X-Role': 'admin'}, 403),
            ('regular', {'action': 'drain', 'acknowledge': True}, {'X-Role': 'admin'}, 403),
        )
        for user, data, headers, code in cases:
            with self.subTest(user=user, data=data), self.assertRaises(HTTPError) as error:
                self.call('api/system', user=user, body=data, extra=headers)
            self.assertEqual(error.exception.code, code)
            error.exception.close()
        self.sample.assert_not_called()
        self.assertFalse(operating_policy.drain_requested(self.root))

    def test_admin_snapshot_preserves_unknown_and_omits_private_details(self):
        data = self.call('api/system')
        self.assertEqual(data['state']['configured_mode'], 'normal')
        self.assertTrue(data['state']['worker_alive'])
        self.assertEqual(data['cpu']['busy_percent'], 0)
        self.assertIsNone(data['disk'])
        self.assertEqual(data['ollama']['resident_models'], [])
        self.assertNotIn('private', json.dumps(data))

    def test_admin_can_switch_drain_and_resume_without_intake_changes(self):
        change = self.call('api/system', body={'action': 'set-mode', 'acknowledge': True, 'mode': 'nightly'})
        self.assertEqual(change['state']['effective_mode'], 'nightly')
        hold = self.call('api/system', body={'action': 'drain', 'acknowledge': True})
        self.assertTrue(hold['state']['drain_requested'])
        self.assertEqual(hold['state']['effective_mode'], 'protection')
        self.assertEqual(self.worker.create_session('user', 'maintenance-input')['state'], 'waiting_upload')
        resumed = self.call('api/system', body={'action': 'resume', 'acknowledge': True})
        self.assertFalse(resumed['state']['drain_requested'])
        self.assertEqual(resumed['state']['effective_mode'], 'nightly')
        self.sample.assert_not_called()

    def test_csrf_acknowledgement_and_unknown_commands_are_rejected(self):
        drain = {'action': 'drain', 'acknowledge': True}
        cases = ((drain, False, {}, 403), (drain, True, {'Origin': 'http://other.invalid'}, 403),
                 ({'action': 'drain'}, True, {}, 400),
                 ({'action': 'restart', 'acknowledge': True}, True, {}, 400),
                 ({'action': 'set-mode', 'mode': 'test', 'acknowledge': True}, True, {}, 400))
        for data, csrf, headers, code in cases:
            with self.subTest(data=data, csrf=csrf, headers=headers), self.assertRaises(HTTPError) as error:
                self.call('api/system', body=data, csrf=csrf, extra=headers)
            self.assertEqual(error.exception.code, code)
            error.exception.close()
        self.assertFalse(operating_policy.drain_requested(self.root))

    @unittest.skipUnless(os.name == 'posix', 'Live lock status uses Linux procfs')
    def test_drain_status_tracks_the_existing_host_lock(self):
        with heavy_gate.slot(self.root) as acquired:
            self.assertTrue(acquired)
            worker_lifecycle.set_draining(self.root, True)
            self.assertTrue(self.call('api/system')['state']['slot_busy'])
        self.assertFalse(traffic_control.slot_busy(self.root))
        self.assertTrue(self.call('api/system')['state']['drain_requested'])
