import copy
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import notes_ocr_pipeline as ocr
import notes_models as models
import notes_store as store
import notes_document as document
import meeting_review as review
from test_notes_backend import image,page,recap


def raw():
    return {'schema':'smartinis-paddle-ocr/1','image_sha256':'d'*64,'width':200,'height':250,
        'texts':['Not approved.','Controleer vrijdag.'],'scores':[.98,.7],
        'boxes':[[10,10,190,40],[10,80,180,120]]}


def answer():
    return {'schema':ocr.PROTOCOL,'corrections':{
        'B000001':{'text':'Not approved.','kind':'paragraph','uncertainties':[],'excluded':False},
        'B000002':{'text':'Controleer vrijdag.','kind':'paragraph','uncertainties':[],'excluded':False}},
        'reading_order':['B000001','B000002'],'additional_text':[],'edge_clipping':False}


class OCRContracts(unittest.TestCase):
    def test_measured_geometry_is_math_only_not_clamped(self):
        regions=ocr.measured_regions(raw(),'d'*64)
        self.assertEqual(regions[0]['bbox'],[.05,.04,.95,.16])
        for box in [[0,0,201,20],[0,-1,10,20],[True,0,10,20],[10,0,0,20],[0,0,float('nan'),20]]:
            r=raw();r['boxes'][0]=box
            with self.assertRaises(ValueError):ocr.measured_regions(r,'d'*64)
    def test_source_mismatch_and_count_mismatch_fail(self):
        with self.assertRaises(ValueError):ocr.measured_regions(raw(),'x'*64)
        r=raw();r['scores'].pop()
        with self.assertRaises(ValueError):ocr.measured_regions(r,'d'*64)
    def test_v1_remains_strict_and_v2_explicitly_allows_no_box(self):
        old=page();old['blocks'][0]['bbox']=None
        with self.assertRaises(ValueError):document.validate_page(old)
        old['schema']='smartinis-notes-page/2';document.validate_page(old)
        old['blocks'][0]['uncertainties']=[]
        with self.assertRaisesRegex(ValueError,'uncertainty'):document.validate_page(old)
    def test_vision_cannot_change_measured_positions(self):
        regions=ocr.measured_regions(raw(),'d'*64);result=ocr.assemble('a'*64,regions,answer())
        self.assertEqual(result['blocks'][0]['bbox'],regions[0]['bbox'])
        self.assertFalse(any(b['reviewed'] for b in result['blocks']))
        bad=answer();bad['corrections']['B000001']['bbox']=[0,0,1,1]
        with self.assertRaises(ValueError):ocr.assemble('a'*64,regions,bad)
    def test_handwriting_missing_from_ocr_gets_no_invented_position(self):
        result=answer();result['additional_text']=[{'text':'Non confermato.','kind':'paragraph','uncertainties':['Check handwriting'],'excluded':False}]
        value=ocr.assemble('a'*64,ocr.measured_regions(raw(),'d'*64),result)
        self.assertEqual(value['blocks'][2]['id'],'B000003');self.assertIsNone(value['blocks'][2]['bbox'])
        self.assertIn('No OCR position',value['blocks'][2]['uncertainties'][-1]);document.validate_page(value)
    def test_empty_ocr_can_use_visual_handwriting_without_fake_regions(self):
        r=raw();r.update(texts=[],boxes=[],scores=[])
        a=answer();a.update(corrections={},reading_order=[],additional_text=[{'text':'Readable handwriting','kind':'paragraph','uncertainties':[],'excluded':False}])
        p=ocr.assemble('a'*64,ocr.measured_regions(r,'d'*64),a)
        self.assertIsNone(p['blocks'][0]['bbox'])
    def test_no_missing_or_unknown_ocr_ids_or_duplicate_reading_order(self):
        for kind in ['missing','unknown','duplicate']:
            a=answer()
            if kind=='missing':a['corrections'].pop('B000002')
            elif kind=='unknown':a['corrections']['B000003']=copy.deepcopy(a['corrections']['B000002'])
            else:a['reading_order']=['B000001','B000001']
            with self.subTest(kind=kind),self.assertRaises(ValueError):ocr.assemble('a'*64,ocr.measured_regions(raw(),'d'*64),a)
    def test_no_silent_text_truncation_or_blank_fabrication(self):
        a=answer();a['corrections']['B000001']['text']=' '
        with self.assertRaises(ValueError):ocr.assemble('a'*64,ocr.measured_regions(raw(),'d'*64),a)
        r=raw();r['texts']=['x']*151;r['scores']=[.9]*151;r['boxes']=[[0,0,10,10]]*151
        with self.assertRaisesRegex(ValueError,'no content truncated'):ocr.measured_regions(r,'d'*64)
    def test_multisource_v1_v2_document_and_recap_traceability(self):
        p=ocr.assemble('a'*64,ocr.measured_regions(raw(),'d'*64),answer())
        combined=document.combine_pages([page(),p]);document.validate_page(combined)
        p['blocks'][0]['reviewed']=True
        r={'schema':'smartinis-notes-recap/1','page_sha256':document.fingerprint(p),'items':[{
            'kind':'open-question','text':'Not approved.','evidence':[{'block_id':'B000001','quote':'Not approved.'}]}]}
        document.validate_recap(r,p)

    def test_recap_uses_exact_source_text_without_model_generated_quotations(self):
        p=ocr.assemble('a'*64,ocr.measured_regions(raw(),'d'*64),answer())
        p['blocks'][0]['text']='Word, with punctuation!'
        for b in p['blocks']:b['reviewed']=True
        r={'schema':ocr.RECAP_PROTOCOL,'items':[{'kind':'summary','text':'A brief source description.','source_ids':['B000001']}]}
        value=ocr.referenced_recap(r,p)
        self.assertEqual(value['items'][0]['evidence'],[{'block_id':'B000001','quote':'Word, with punctuation!'}])
        for ids in [['B000099'],['B000001','B000001'],[]]:
            r['items'][0]['source_ids']=ids
            with self.assertRaises(ValueError):ocr.referenced_recap(r,p)
        r['items'][0]['source_ids']=['B000002'];p['blocks'][1]['excluded']=True
        with self.assertRaises(ValueError):ocr.referenced_recap(r,p)


class OCRCache(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);store.init(self.root)
        self.jid=store.submit(self.root,'alice','one','Synthetic','English',image())
        with review.connection(self.root) as db:self.job=dict(db.execute('SELECT * FROM notes_jobs').fetchone())
        self.source=store.source_pages(self.root,self.jid)[0]
        self.work=self.root/'new-work';self.work.mkdir()
        self.config=patch.dict(os.environ,{'NOTES_MODEL':'qwen3.5:9b','NOTES_EXTRACT_BACKEND':'paddle-qwen'});self.config.start()
    def tearDown(self):self.config.stop();self.tmp.cleanup()
    def infer(self,response):
        def call(root,job,stage,payload,work,stop,**kw):
            (work/'partial.txt').write_text(json.dumps(response))
            (work/'metrics.json').write_text(json.dumps({'done_reason':'stop'}))
            (work/'request-metadata.json').write_text(json.dumps({'source_image_sha256':self.source['sha256'],
                'extraction_contract':ocr.PROTOCOL,'content_sha256':document.fingerprint(kw['content_data'])}))
            return copy.deepcopy(response)
        return call
    def test_completed_ocr_and_vision_are_reused_and_originals_preserved(self):
        r=raw();r['image_sha256']=self.source['derivative_sha256']
        with patch.object(ocr,'_ocr',return_value=r),patch.object(models,'available_mb',return_value=20000),patch.object(models,'_generate_single',side_effect=self.infer(answer())) as infer:
            p=ocr.generate_page(self.root,self.job,self.source,self.work)
            again=ocr.generate_page(self.root,self.job,self.source,self.work)
        self.assertEqual(p,again);self.assertEqual(infer.call_count,1)
    def test_ram_wait_leaves_vision_slot_unconsumed(self):
        r=raw();r['image_sha256']=self.source['derivative_sha256']
        with patch.object(ocr,'_ocr',return_value=r),patch.object(models,'available_mb',return_value=1000),patch.object(models,'_generate_single') as infer:
            with self.assertRaises(InterruptedError):ocr.generate_page(self.root,self.job,self.source,self.work)
            infer.assert_not_called()
        self.assertFalse((self.work/'ocr-qwen/vision-1/input.json').exists())
    def test_legacy_failed_job_is_not_switched_to_new_ocr_or_reset(self):
        (self.work/'partial.txt').write_text('{}')
        with patch.object(models,'_extracted_page',side_effect=ValueError('Legacy exhausted')),patch.object(ocr,'generate_page') as fresh:
            with self.assertRaisesRegex(ValueError,'Legacy exhausted'):models._generate_content(self.root,self.job,'extract',None,self.work)
            fresh.assert_not_called()
        self.assertEqual(json.loads((self.work/'extract-backend.json').read_text())['backend'],'legacy')
    def test_review_and_approval_are_still_separate(self):
        p=ocr.assemble(self.job['image_sha256'],ocr.measured_regions(raw(),'d'*64),answer())
        store.process_next(self.root,lambda *a:p)
        value=store.view(self.root,self.jid,'alice');self.assertIsNone(value['job']['approved'])
        with self.assertRaises(KeyError):store.view(self.root,self.jid,'bob')
        for b in value['payload']['page']['blocks']:self.assertFalse(b['reviewed'])
        with self.assertRaises(review.Conflict):store.act(self.root,self.jid,'alice',{'action':'approve','revision':1,'acknowledge_source_review':True})

    def test_recap_requires_exact_source_approval_and_reuses_completed_call(self):
        p=ocr.assemble(self.job['image_sha256'],ocr.measured_regions(raw(),'d'*64),answer())
        payload={'page':p}
        with self.assertRaisesRegex(ValueError,'Approve'):ocr.generate_recap(self.root,self.job,payload,self.work)
        for b in p['blocks']:b['reviewed']=True
        payload['source_approval']={'page_sha256':document.fingerprint(p)}
        response={'schema':ocr.RECAP_PROTOCOL,'items':[{'kind':'summary','text':'No approval yet.','source_ids':['B000001']}]}
        def infer(root,job,stage,payload,work,stop,**kwargs):
            (work/'partial.txt').write_text(json.dumps(response))
            (work/'metrics.json').write_text(json.dumps({'done_reason':'stop'}))
            (work/'request-metadata.json').write_text(json.dumps({'recap_contract':ocr.RECAP_PROTOCOL,
                'content_sha256':document.fingerprint(kwargs['content_data'])}))
            return response
        with patch.object(models,'_generate_single',side_effect=infer) as model:
            value=ocr.generate_recap(self.root,self.job,payload,self.work)
            self.assertEqual(ocr.generate_recap(self.root,self.job,payload,self.work),value)
            self.assertEqual(model.call_count,1)

    def test_v2_unlocated_source_approved_only_ingestion_and_withdrawal(self):
        import notes_presentation as presentation
        import notes_ingestion
        import ingest_meetings as ingest
        import knowledge_lifecycle as life
        from test_notes_integration import Client
        a=answer();a['additional_text']=[{'text':'Handwritten check required.','kind':'paragraph','uncertainties':[],'excluded':False}]
        p=ocr.assemble(self.job['image_sha256'],ocr.measured_regions(raw(),'d'*64),a)
        with patch.dict(os.environ,{'NOTES_TWO_STAGE':'1'}):
            store.process_next(self.root,lambda *args:p)
            store.act(self.root,self.jid,'alice',{'action':'approve-source','revision':1,'acknowledge_source_review':True})
            def final(job,stage,payload,work):
                recap=ocr.referenced_recap({'schema':ocr.RECAP_PROTOCOL,'items':[{
                    'kind':'open-question','text':'A handwritten check remains required.','source_ids':['B000003']}]},payload['page'])
                return presentation.build(store.folder(self.root,self.jid),payload,recap)
            store.process_next(self.root,final)
            config={'base_url':'http://127.0.0.1:8080','collection_id':'kb','meetings_root':str(self.root),
                'include_notes':True,'notes_owner_id':'alice','notes_only':True}
            client=Client();state=ingest.State(self.root/'ledger.json',config)
            sync=lambda:ingest.sync(client,config,state,apply=True,busy=lambda root:False)
            self.assertEqual(sync()['uploaded'],0)
            value=store.view(self.root,self.jid,'alice')
            store.act(self.root,self.jid,'alice',{'action':'approve','revision':value['job']['current'],
                'acknowledge_source_review':True,'acknowledge_final_review':True})
            snapshot=notes_ingestion.document(store.folder(self.root,self.jid),self.root,'alice')
            self.assertEqual(sync()['newly_ingested'],1)
            key='notes-'+self.jid[5:];life.change(self.root,key,'alice','remove',0)
            self.assertEqual(sync()['removed'],1);self.assertFalse(client.members)
            self.assertEqual(sync()['uploaded'],0)
            self.assertEqual(notes_ingestion.document(store.folder(self.root,self.jid),self.root,'alice')['sha256'],snapshot['sha256'])


if __name__=='__main__':unittest.main()
