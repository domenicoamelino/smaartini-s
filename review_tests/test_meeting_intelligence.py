"""Meeting Intelligence unit and review-queue integration checks."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import meeting_intelligence as intelligence
from meeting_vocabulary import Vocabulary
import test_review

SOURCE = {'segments': [
    {'start':0,'text':'A Project Management Office (PMO) pilot was proposed for June.'},
    {'start':35,'text':'We have not approved the PMO pilot.'},
    {'start':65,'text':'Alex will share the risk register by Friday.'},
    {'start':92,'text':'Correction: Alex will share the risk register by Monday.'},
    {'start':120,'text':'Secret excluded statement.','excluded_from_recap':True},
]}


class FixtureModel:
    def __init__(self):
        self.stages = []

    def generate(self, prompt, stage, system):
        self.stages.append(stage)
        if stage.startswith('Stage 1'):
            return {'findings':[
                {'kind':'decision','topic':'Pilot','claim':'The PMO pilot was proposed for June.',
                 'evidence':[{'id':'S1.1','quote':'pilot was proposed for June.'}]},
                {'kind':'action','topic':'Risk register','claim':'Alex will share the risk register by Friday.',
                 'evidence':[{'id':'S3.1','quote':'Alex will share the risk register by Friday.'}]},
                {'kind':'action','topic':'Risk register','claim':'Alex will share the risk register by Monday.',
                 'evidence':[{'id':'S4.1','quote':'Alex will share the risk register by Monday.'}]},
                {'kind':'update','topic':'Pilot','claim':'The pilot is complete.',
                 'evidence':[{'id':'S2.1','quote':'We have not approved the PMO pilot.'}]},
                {'kind':'update','topic':'Pilot','claim':'Invented evidence.',
                 'evidence':[{'id':'S5.1','quote':'Secret excluded statement.'}]},
            ]}
        if stage.startswith('Stage 2'):
            return {'groups':[{'topic':'Pilot','ids':['F1','F4']},
                              {'topic':'Risk register','ids':['F2','F3']}],
                    'relationships':[{'id':'F2','related':'F3','status':'superseded'}]}
        if stage.startswith('Stage 4'):
            request = json.loads(prompt.split('DATA:\n',1)[1])
            if 'written' in request:
                return {'checks':{code:True for code in request['written']}}
            prose = {
                'F1':'The PMO pilot was proposed for June. The discussion distinguished the proposed schedule from a decision to proceed.',
                'F2':'The initial plan was for Alex to share the risk register by Friday. That deadline was later superseded.',
                'F3':'The timing changed to Monday, when Alex committed to sharing the risk register.',
            }
            return {'sections':[{'id':packet['id'],'paragraphs':[
                {'ids':[row['id']], 'text':prose[row['id']]} for row in packet['findings']
            ]} for packet in request['topics']]}
        return {'verdicts':[
            {'id':'F1','kind':'proposal','status':'supported'},
            {'id':'F2','kind':'action','status':'superseded','related':'F3','owner':'Alex','deadline':'Friday'},
            {'id':'F3','kind':'action','status':'supported','owner':'Alex','deadline':'Monday'},
            {'id':'F4','kind':'update','status':'unsupported'},
        ]}


class IntelligenceTests(unittest.TestCase):
    def test_runs_all_stages_and_renders_verified_management_recap(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            model = FixtureModel()
            vocabulary = Vocabulary(path/'words.sqlite3')
            recap = intelligence.run(SOURCE,path/'run',model,vocabulary,'alice')
            self.assertIn('## Pilot\n\nThe PMO pilot was proposed for June.',recap)
            self.assertIn('deadline was later superseded',recap)
            self.assertIn('The timing changed to Monday',recap)
            self.assertIn('distinguished the proposed schedule from a decision to proceed',recap)
            self.assertNotIn('### ',recap)
            self.assertFalse(any(line.startswith('- ') for line in recap.splitlines()))
            self.assertIn('00:01:32',recap)
            self.assertNotIn('pilot is complete',recap)
            self.assertNotIn('Invented evidence',recap)
            self.assertNotIn('Secret excluded statement',recap)
            self.assertEqual(len(model.stages),5)
            self.assertEqual(intelligence.read(path/'run'/'narrative.json')['accepted_parts'],2)
            self.assertEqual(vocabulary.entries('alice'),[
                {'observed':'PMO','replacement':'Project Management Office','approved':False},
            ])
            fresh = FixtureModel()
            self.assertEqual(intelligence.run(SOURCE,path/'run',fresh,vocabulary,'alice'),recap)
            self.assertEqual(fresh.stages,[])

    def test_meeting_type_changes_only_the_writing_prompt(self):
        class CapturingModel(FixtureModel):
            def __init__(self):
                super().__init__()
                self.prompts = {}
            def generate(self, prompt, stage, system):
                self.prompts[stage] = prompt
                return super().generate(prompt, stage, system)

        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            general, interview = CapturingModel(), CapturingModel()
            intelligence.run(SOURCE, path/'general', general)
            intelligence.run(SOURCE, path/'interview', interview, meeting_type='interview')
            self.assertEqual(list(general.prompts), list(interview.prompts))
            for stage, prompt in general.prompts.items():
                if stage.startswith('Stage 4 explanatory writing'):
                    self.assertIn('questions, answers', interview.prompts[stage])
                else:
                    self.assertEqual(prompt, interview.prompts[stage])

    def test_unaudited_expansion_falls_back_to_verified_findings(self):
        class RejectingWriter(FixtureModel):
            def generate(self,prompt,stage,system):
                if stage.startswith('Stage 4 prose evidence audit'):
                    request = json.loads(prompt.split('DATA:\n',1)[1])
                    return {'checks':{key:False for key in request['written']}}
                return super().generate(prompt,stage,system)

        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            recap = intelligence.run(SOURCE,path,RejectingWriter())
            self.assertIn('Alex will share the risk register by Monday.',recap)
            self.assertNotIn('The timing changed to Monday',recap)
            self.assertEqual(intelligence.read(path/'narrative.json'),
                             {'accepted_parts':0,'fallback_parts':2})

    def test_editable_json_detects_acronyms_only_in_included_segments(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            vocabulary = Vocabulary(path/'words.sqlite3')
            snapshot = path/'vocabulary-review.json'
            transcript = {'segments':[
                {'text':'PMO completed the review.'},
                {'text':'NDA belongs to an excluded segment.', 'excluded_from_recap':True},
            ]}
            data = vocabulary.meeting_review('alice',snapshot,transcript,3)
            self.assertEqual(data['detected'],['PMO'])
            self.assertFalse(snapshot.exists())
            data = vocabulary.meeting_review('alice',snapshot,transcript,3,{
                'action':'suggest','observed':'PMO','replacement':'Project Management Office',
            })
            self.assertEqual(data['detected'],['PMO'])
            self.assertEqual(json.loads(snapshot.read_text(encoding='utf-8')),data)
            self.assertFalse(data['entries'][0]['approved'])

    def test_vocabulary_requires_owner_approval_and_persists(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'words.sqlite3'
            vocabulary = Vocabulary(path)
            vocabulary.suggest('alice','Pare Me','Parami')
            vocabulary.suggest('alice','Pare Me','Paramy')
            with self.assertRaises(ValueError):
                vocabulary.approve('bob','Pare Me','Parami')
            vocabulary.approve('alice','Pare Me','Parami')
            vocabulary.approve('alice','Pare Me','Paramy')
            self.assertEqual([x['replacement'] for x in Vocabulary(path).entries('alice') if x['approved']],['Paramy'])
            self.assertEqual(Vocabulary(path).entries('bob'),[])

    def test_repeated_acronym_variant_is_only_a_suggestion(self):
        with tempfile.TemporaryDirectory() as temp:
            vocabulary = Vocabulary(Path(temp)/'words.sqlite3')
            vocabulary.suggest('alice','PMO','Project Management Office')
            vocabulary.approve('alice','PMO','Project Management Office')
            self.assertEqual(vocabulary.detect('alice',['PMQ reports to PMQ today.']), ['PMQ'])
            entry = next(item for item in vocabulary.entries('alice') if item['observed'] == 'PMQ')
            self.assertEqual(entry, {'observed':'PMQ','replacement':'PMO','approved':False})

    def test_anchor_recovery_keeps_unassigned_ids_under_original_topics(self):
        inventory = [
            {'id':'F1','topic':'DR'}, {'id':'F2','topic':'Resilience'}, {'id':'F3','topic':'Staffing'},
        ]
        def ask(label, instruction, data, validate):
            if 'anchors' in label:
                return validate({'topics':[{'anchor':'F1','title':'Disaster recovery'}]})
            return validate({'assignments':{'F1':'F1','F2':'F1','F99':'F1'}})
        groups, relationships = intelligence.recover_global_groups(ask, inventory)
        self.assertEqual(groups, [
            {'topic':'Disaster recovery','ids':['F1','F2']},
            {'topic':'Staffing','ids':['F3']},
        ])
        self.assertEqual(relationships, {})

    def test_peer_verdicts_are_not_counted_as_verified_findings(self):
        rows = [{'id':'F1','peers':[{'id':'F2','source':[{'seconds':8}]}],
                 'source':[{'seconds':5,'text':'Review the draft.','speaker':None}]}]
        response = {'verdicts':[
            {'id':'F1','kind':'action','status':'supported'},
            {'id':'F2','kind':'action','status':'supported'},
        ]}
        self.assertEqual(list(intelligence.checked_verdicts(response,rows)),['F1'])
        response['verdicts'][1]['id'] = 'F99'
        with self.assertRaisesRegex(ValueError,'identifier'):
            intelligence.checked_verdicts(response,rows)

    def test_reuses_only_completed_recorded_model_replies(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            settings = SimpleNamespace(model='fixture',context=16384,output_tokens=2000)
            for number,reason in ((1,'stop'),(2,'length')):
                request = {'model':settings.model,'options':{'num_ctx':settings.context,'num_predict':settings.output_tokens},
                           'messages':[{'content':'system'},{'content':str(number)}]}
                intelligence.report.save(path/f'request_{number:04}.json',request)
                intelligence.report.save(path/f'response_{number:04}.json',{
                    'content':'{"ok":true}', 'metrics':{'done_reason':reason},
                })
            self.assertEqual(intelligence.recorded_responses(path,settings),{('system','1'):{'ok':True}})
            settings.model = 'different'
            self.assertEqual(intelligence.recorded_responses(path,settings),{})

    def test_coverage_and_temporal_relationship_validation(self):
        with self.assertRaisesRegex(ValueError,'exactly once'):
            intelligence.reconciled_groups({'groups':[{'topic':'Pilot','ids':['F1']}]},['F1','F2'])
        rows = [{'id':'F1','peers':[{'id':'F2','source':[{'seconds':1}]}],
                 'source':[{'seconds':5,'text':'Alex will follow up.','speaker':None}]}]
        with self.assertRaisesRegex(ValueError,'later'):
            intelligence.checked_verdicts({'verdicts':[{
                'id':'F1','kind':'action','status':'superseded','related':'F2',
            }]},rows)
        output = intelligence.checked_verdicts({'verdicts':[{
            'id':'F1','kind':'action','status':'supported','owner':'Unmentioned','deadline':'Friday',
        }]},rows)
        self.assertEqual(output['F1']['owner'],'')
        self.assertEqual(output['F1']['deadline'],'')


class LoopbackEndToEnd(unittest.TestCase):
    def test_real_client_reads_stream_and_saves_verified_artifacts(self):
        fixture = FixtureModel()
        requested_models = []
        stages = ['Stage 1 mock', 'Stage 2 mock', 'Stage 3 mock', 'Stage 4 write', 'Stage 4 audit']

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_POST(self):
                request = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                requested_models.append(request['model'])
                if self.path == '/api/show':
                    result = {}
                else:
                    answer = fixture.generate(request['messages'][1]['content'], stages.pop(0), '')
                    result = {'message':{'content':json.dumps(answer)}, 'done':True, 'done_reason':'stop'}
                raw = (json.dumps(result)+'\n').encode()
                self.send_response(200)
                self.send_header('Content-Length',str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

        with tempfile.TemporaryDirectory() as temp, ThreadingHTTPServer(('127.0.0.1',0),Handler) as server:
            thread = threading.Thread(target=server.serve_forever)
            thread.start()
            try:
                path = Path(temp)
                intelligence.generate({'transcript':SOURCE,'recap_model':'qwen3.5:9b'},path,url=f'http://127.0.0.1:{server.server_port}')
                self.assertEqual(stages,[])
                self.assertEqual(requested_models, ['qwen3.5:9b'] * 6)
                self.assertTrue((path/'verification.json').is_file())
                self.assertIn('The timing changed to Monday',(path/'recap.md').read_text(encoding='utf-8'))
            finally:
                server.shutdown()
                thread.join()


class QueueIntegration(unittest.TestCase):
    setUp = test_review.ReviewTests.setUp
    action = test_review.ReviewTests.action

    def test_opt_in_publishes_only_a_reviewable_draft_and_preserves_transcript(self):
        raw = (self.folder/'transcript.json').read_bytes()
        captures = []
        def generate(payload, archive, vocabulary, owner):
            self.assertEqual(owner,'alice')
            self.assertTrue(payload['meeting_intelligence'])
            captures.append(archive)
            return '# Management recap\n\nVerified fixture.'
        with patch.dict(os.environ, {'SMARTINIS_MEETING_INTELLIGENCE':'1'}):
            queued = self.action('regenerate',detail_level='medium')
        with patch.object(intelligence,'generate',generate):
            self.assertTrue(test_review.review.process_next(self.root,None))
        self.assertEqual(captures,[self.folder/'review-work'/queued['task']])
        self.assertEqual((self.folder/'transcript.json').read_bytes(),raw)
        self.assertIsNone(test_review.ingestion.document(self.folder,self.root,True))
        self.assertIn('Verified fixture.',test_review.review.view(self.root,self.job['id'],'alice')['report'])


if __name__ == '__main__':
    unittest.main()
