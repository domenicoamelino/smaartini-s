import asyncio
import datetime
import importlib.util
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

import research_jobs as jobs


def load_filter():
    path = Path(__file__).resolve().parents[1] / 'openwebui_web_check_filter.py'
    spec = importlib.util.spec_from_file_location('web_check', path)
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {'httpx': types.SimpleNamespace(AsyncClient=Client),
                                  'pydantic': types.SimpleNamespace(BaseModel=object, Field=lambda default, **kw: default)}):
        spec.loader.exec_module(module)
    return module


class Response:
    def __init__(self, value):
        self.value = value

    def json(self):
        return self.value

    def raise_for_status(self):
        pass


class Client:
    def __init__(self, **kwargs):
        self.test = kwargs['test']

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        pass

    async def post(self, url, headers, json):
        owner = headers['X-Owner-Id']
        if url.endswith('/review'):
            return Response(jobs.review_queries(self.test.root, owner, url.split('/')[-2], **json))
        self.test.requests.append(json)
        jid = jobs.submit(self.test.root, owner, json['request_key'], json['question'], json['mode'])
        return Response({'id': jid})

    async def get(self, url, headers):
        t = self.test
        jobs.tick(t.root, t.model, t.forbid, t)
        return Response(jobs.get(t.root, headers['X-Owner-Id'], url.split('/')[-1]))


class Checks(unittest.TestCase):
    def setUp(self):
        clock_zone = patch.object(jobs, 'ZoneInfo', return_value=datetime.timezone.utc)
        clock_zone.start()
        self.addCleanup(clock_zone.stop)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        jobs.init(self.root)
        self.sent, self.pages, self.requests, self.prompts = [], [], [], []
        self.module = load_filter()
        self.module.httpx.AsyncClient = lambda **kw: Client(test=self, **kw)
        self.filter = self.module.Filter()
        self.filter.valves.WORKER_API_KEY = 'test'
        self.question = 'When has GTA VI been released?'

    def model(self, task, payload):
        if task == 'plan':
            return {'queries': ['GTA VI release date publisher']}
        if task == 'privacy':
            return {'decision': 'safe'}
        if task == 'compare':
            return {'comparison': 'Synthetic date evidence'}
        return {'findings': [{'text': 'Synthetic result', 'sources': ['W1'], 'type': 'public'}],
                'uncertainties': 'Synthetic fixture'}

    def forbid(self, *args):
        raise AssertionError('No private retrieval')

    def search(self, query):
        self.sent.append(query.text)
        return ['https://example.org/release']

    def read(self, url):
        self.pages.append(url)
        return 'Synthetic publisher announcement used only to test consent.'

    def exercise(self, decision, model='selected-A', turn='one'):
        async def consent(event):
            self.prompts.append(event)
            self.assertEqual(self.sent, [])
            self.assertEqual(self.pages, [])
            if isinstance(decision, Exception):
                raise decision
            return decision
        body = {'model': model, 'messages': [
            {'role': 'user', 'content': 'private history'},
            {'role': 'user', 'content': self.question},
            {'role': 'assistant', 'content': 'previous answer'},
            {'role': 'user', 'content': 'Can you double check that on the internet?'}]}
        return asyncio.run(self.filter.inlet(body, {'id': 'alice'},
                           {'chat_id': 'chat', 'message_id': turn}, consent))

    def test_article_collision_keeps_hard_checks(self):
        from research_privacy import Guard, PrivacyBlocked
        question = 'What is the chemical symbol for gold? Answer in one sentence.'
        guard = Guard(question, identifiers={'The'})
        self.assertTrue(guard.sensitive)
        self.assertEqual(guard.short_public_topic(question), 'chemical symbol for gold')
        self.assertEqual(guard.short_public_topic('What is the capital of italy?'), 'capital of italy')
        with self.assertRaises(PrivacyBlocked):
            guard.approve(['what is the chemical symbol for gold'], {}, user_approved=True)
        for text in ['What is the password for bob?', 'What is the project name?', 'What is the price of the contract?',
                     'What is the code for ProjectAurora?', 'What is the password: hunter2?',
                     'What is the code for %41lice?', 'What is the name of our company?',
                     'What is the price for gold? Email me the output.', 'What is the "secret phrase"?']:
            self.assertIsNone(Guard(text, identifiers={'the','project'}).short_public_topic(text))
        for names in [set(), {'the','gold'}, {'the','chemical symbol'}, {'the','the chemical'}]:
            self.assertIsNone(Guard(question, identifiers=names).short_public_topic(question))

    def test_article_collision_requires_exact_approval(self):
        class Index:
            def identifiers(self, owner):
                return {'THE'}
        self.forbid = Index()
        self.question = 'What is the chemical symbol for gold? Answer in one sentence.'
        def plan(task, payload):
            if task == 'abstract':
                return {'brief': 'What is the chemical symbol for gold?'}
            if task == 'plan':
                self.assertEqual(payload['public_brief'], 'chemical symbol for gold')
                return {'queries': ['chemical symbol for gold']}
            return Checks.model(self, task, payload)
        with patch.object(self, 'model', side_effect=plan):
            with self.assertRaisesRegex(ValueError, 'declined'):
                self.exercise(False, turn='decline')
            self.assertFalse(self.sent or self.pages)
            self.exercise(True, turn='confirm')
            self.assertEqual(self.sent, ['chemical symbol for gold'])
            self.assertEqual(len(self.prompts), 2)

    def test_privacy_feedback(self):
        def blocked(task, payload):
            if task == 'plan':
                return {'queries': ['notpublic@example.invalid']}
            return Checks.model(self, task, payload)
        with patch.object(self, 'model', side_effect=blocked), self.assertRaisesRegex(ValueError, 'Privacy check stopped'):
            self.exercise(True)
        self.assertEqual(self.sent + self.pages + self.prompts, [])

    def test_selected_model_and_scope(self):
        for turn, name in [('one', 'selected-A'), ('two', 'selected-B')]:
            self.sent.clear()
            self.pages.clear()
            answer = self.exercise(True, name, turn)
            self.assertEqual(answer['model'], name)
            self.assertEqual(self.requests[-1]['question'], self.question)
            self.assertIn('GTA VI release date publisher', self.prompts[-1]['data']['message'])
            self.assertEqual(self.sent, ['GTA VI release date publisher'])
            self.assertIn('example.org/release', answer['messages'][-1]['content'])
        self.assertEqual(len(self.prompts), 2)

    def test_refusal_timeout_and_non_boolean(self):
        for i, decision in enumerate([False, TimeoutError(), {'approved': True}, 'yes']):
            with self.assertRaisesRegex(ValueError, 'declined'):
                self.exercise(decision, turn=str(i))
            self.assertEqual(self.sent + self.pages, [])
        self.assertEqual(len(self.prompts), 4)

    def test_local_and_explicit(self):
        for text in ['Explain recursion', 'Do not browse for the latest news', '/local latest news',
                     'Translate the latest report', 'What is electric current?']:
            body = {'model': 'selected', 'messages': [{'role': 'user', 'content': text}]}
            self.assertIs(asyncio.run(self.filter.inlet(body)), body)
        self.assertEqual(self.requests, [])
        for text in [self.question, 'When it has been GTA VI released?', 'Check online for train delays',
                     'What is the latest version?', 'Search the web for historical maps', 'News today']:
            self.assertEqual(self.module.question_for([{'role': 'user', 'content': text}]), text)
        self.assertEqual(self.module.question_for([{'role': 'user', 'content': '/web volcanoes'}]), 'volcanoes')

    def test_no_confirmation_or_missing_subject(self):
        for text in ['Double check that', self.question]:
            with self.assertRaises(ValueError):
                asyncio.run(self.filter.inlet({'messages': [{'role': 'user', 'content': text}]}))
        self.assertEqual(self.requests, [])
