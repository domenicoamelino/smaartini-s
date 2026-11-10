import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import notes_models as models
import notes_repair as repair
from notes_document import validate_page


def page():
    return {'schema':'smartinis-notes-page/1','image_sha256':'a'*64,'edge_clipping':False,
        'blocks':[{'id':'B%06d'%i,'kind':'paragraph','bbox':[0,.1,.4,.2],
            'text':'Synthetic region %d'%i,'uncertainties':[],'reviewed':False,'excluded':False}
            for i in range(1,43)],'relations':[]}


def broken():
    p=page();p['blocks'][32]['bbox']=[.01,.98,.47,1.02];p['blocks'][33]['bbox']=[.01,1.02,.47,1.05]
    return p


def response(p, ids, fix=True):
    blocks=copy.deepcopy([b for b in p['blocks'] if b['id'] in ids])
    if fix:
        for b in blocks:b['bbox']=[.01,.8,.47,.9]
    return {'schema':repair.VERSION,'image_sha256':p['image_sha256'],'blocks':blocks,'unresolved_ids':[]}


class RepairTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.target=Path(self.tmp.name)
        self.source={'sha256':'a'*64};self.job={'image_sha256':'a'*64}
    def tearDown(self):self.tmp.cleanup()
    def run_page(self, initial, responses):
        self.calls=[]
        def infer(root,job,stage,payload,work,stop,**kw):
            feedback=kw.get('content_data');self.calls.append(feedback)
            value=copy.deepcopy(initial if feedback is None else responses.pop(0))
            work=Path(work)
            (work/'partial.txt').write_text(json.dumps(value))
            (work/'metrics.json').write_text(json.dumps({'done_reason':'stop'}))
            (work/'request-metadata.json').write_text(json.dumps({'source_image_sha256':'a'*64,'repair_feedback':feedback}))
            return value
        with patch.object(models,'_generate_single',side_effect=infer):
            return models._extracted_page(self.target,self.job,self.source,self.target)
    def test_valid_initial_no_retry(self):
        self.assertEqual(self.run_page(page(),[]),page());self.assertEqual(len(self.calls),1)
    def test_all_boundary_errors_are_indexed(self):
        for box,code in [([0,0,1,1],None),([0,0,1,1.01],'bbox_range'),([0,1.02,1,1.05],'bbox_range'),
                ([0,0,0,1],'bbox_order'),([True,0,1,1],'bbox_number'),([0,0,float('inf'),1],'bbox_number')]:
            p=page();p['blocks'][0]['bbox']=box
            found=repair.errors(p,'a'*64)
            self.assertEqual(bool(found),code is not None)
            if code:self.assertEqual(found[0]['code'],code)
    def test_original_shape_and_preservation(self):
        p=broken();result=self.run_page(p,[response(p,['B000033','B000034'])])
        self.assertEqual(result['blocks'][:32],p['blocks'][:32]);self.assertEqual(result['blocks'][34:],p['blocks'][34:])
        feedback=self.calls[1];self.assertEqual(len(feedback['validation_errors']),2)
        self.assertEqual(feedback['validation_errors'][1]['bbox'],[.01,1.02,.47,1.05])
        self.assertEqual(len(feedback['preserved_region_ids']),40);validate_page(result)
    def test_two_attempts_preserve_newly_valid_region(self):
        p=broken();first=response(p,['B000033','B000034'],False);first['blocks'][0]['bbox']=[0,.8,.4,.9]
        second=response(p,['B000034'])
        result=self.run_page(p,[first,second]);self.assertEqual(len(self.calls),3)
        self.assertEqual([b['id'] for b in self.calls[2]['regions_DATA']],['B000034'])
        self.assertEqual(result['blocks'][32],first['blocks'][0])
    def test_identical_invalid_stops_and_is_durable(self):
        p=broken()
        with self.assertRaisesRegex(ValueError,'Identical invalid'):
            self.run_page(p,[response(p,['B000033','B000034'],False)])
        self.assertEqual(len(self.calls),2)
        with patch.object(models,'_generate_single') as infer:
            with self.assertRaisesRegex(ValueError,'Identical invalid'):
                models._extracted_page(self.target,self.job,self.source,self.target)
            infer.assert_not_called()
    def test_two_different_failures_exhaust_budget(self):
        p=broken();r1=response(p,['B000033','B000034'],False);r2=copy.deepcopy(r1)
        r1['blocks'][0]['bbox'][3]=1.03;r2['blocks'][0]['bbox'][3]=1.04
        with self.assertRaisesRegex(ValueError,'Two targeted'):
            self.run_page(p,[r1,r2])
        self.assertEqual(len(self.calls),3)
    def test_duplicate_initial_id_never_guesses_identity(self):
        p=broken();p['blocks'][1]['id']=p['blocks'][0]['id']
        with self.assertRaisesRegex(ValueError,'Ambiguous'):
            self.run_page(p,[])
        self.assertEqual(len(self.calls),1)
    def test_repair_id_and_source_integrity(self):
        p=broken()
        for change in ('missing','extra','duplicate','source','reviewed'):
            r=response(p,['B000033','B000034'])
            if change=='missing':r['blocks'].pop()
            elif change=='extra':r['blocks'].append(copy.deepcopy(p['blocks'][0]))
            elif change=='duplicate':r['blocks'][1]['id']=r['blocks'][0]['id']
            elif change=='source':r['image_sha256']='b'*64
            else:r['blocks'][0]['reviewed']=True
            with self.subTest(change=change), self.assertRaises(ValueError):repair.merge(p,r,['B000033','B000034'])
    def test_unresolved_retains_original(self):
        p=broken();r={'schema':repair.VERSION,'image_sha256':'a'*64,'blocks':[],'unresolved_ids':['B000033','B000034']}
        merged,ids=repair.merge(p,r,['B000033','B000034']);self.assertEqual(merged,p);self.assertEqual(len(ids),2)
        with self.assertRaisesRegex(ValueError,'could not ground'):self.run_page(p,[r])
    def test_interrupted_slot_is_not_reissued(self):
        p=broken()
        def interrupt(*args,**kw):
            if kw.get('content_data') is None:return p
            raise InterruptedError('stop')
        # Seed a completed original, then interrupt the first repair call.
        self.run_page(page(),[])
        (self.target/'partial.txt').write_text(json.dumps(p))
        with patch.object(models,'_generate_single',side_effect=interrupt):
            with self.assertRaises(InterruptedError):models._extracted_page(self.target,self.job,self.source,self.target)
        with patch.object(models,'_generate_single') as infer:
            with self.assertRaisesRegex(ValueError,'Interrupted repair'):models._extracted_page(self.target,self.job,self.source,self.target)
            infer.assert_not_called()
    def test_completed_repair_recovers_without_inference(self):
        p=broken();result=self.run_page(p,[response(p,['B000033','B000034'])])
        with patch.object(models,'_generate_single') as infer:
            self.assertEqual(models._extracted_page(self.target,self.job,self.source,self.target),result)
            infer.assert_not_called()

    def bad_envelope(self,p):
        r=response(p,['B000033','B000034'],False)
        r['blocks']+=copy.deepcopy([p['blocks'][34],p['blocks'][35]])
        r['unresolved_ids']=['B000033','B000034']
        return r

    def test_reported_overlap_and_extra_ids_get_exact_second_attempt_feedback(self):
        p=broken();bad=self.bad_envelope(p)
        result=self.run_page(p,[bad,response(p,['B000033','B000034'])])
        self.assertEqual(len(self.calls),3)
        errors=self.calls[2]['previous_response_errors']
        self.assertEqual({e['code'] for e in errors},{'repair_duplicate_ids','repair_unrequested_ids'})
        self.assertEqual(errors[0]['region_ids'],['B000033','B000034'])
        self.assertEqual(errors[1]['region_ids'],['B000035','B000036'])
        self.assertEqual(result['blocks'][:32],p['blocks'][:32])
        self.assertEqual(result['blocks'][34:],p['blocks'][34:]);validate_page(result)
        self.assertEqual(json.loads((self.target/'targeted-repair-1/response.json').read_text()),bad)
        with patch.object(models,'_generate_single') as infer:
            self.assertEqual(models._extracted_page(self.target,self.job,self.source,self.target),result)
            infer.assert_not_called()

    def test_reported_envelope_repeating_stops_at_two_and_never_merges(self):
        p=broken();bad=self.bad_envelope(p)
        with self.assertRaisesRegex(ValueError,'Identical invalid repair response'):
            self.run_page(p,[bad,copy.deepcopy(bad)])
        self.assertEqual(len(self.calls),3)
        self.assertFalse((self.target/'targeted-repair-1/merged.json').exists())
        self.assertFalse((self.target/'targeted-repair-2/merged.json').exists())
        with patch.object(models,'_generate_single') as infer:
            with self.assertRaisesRegex(ValueError,'Identical invalid repair response'):
                models._extracted_page(self.target,self.job,self.source,self.target)
            infer.assert_not_called()

    def test_dynamic_schema_only_allows_requested_ids_and_source(self):
        p=broken();data=repair.feedback(p,repair.errors(p,'a'*64),1)
        schema=models.repair_schema(data,'a'*64)['properties']
        self.assertEqual(schema['blocks']['maxItems'],2)
        self.assertEqual(schema['blocks']['items']['properties']['id']['enum'],['B000033','B000034'])
        self.assertEqual(schema['unresolved_ids']['items']['enum'],['B000033','B000034'])
        self.assertEqual(schema['image_sha256']['enum'],['a'*64])
        self.assertNotIn('Use stable B000001 style IDs in reading order',models.REPAIR_SYSTEM)
        self.assertIn('exactly ONE outcome',models.REPAIR_SYSTEM)

    def test_second_repair_interrupt_never_reissues_or_resets_budget(self):
        p=broken();bad=self.bad_envelope(p)
        def infer(root,job,stage,payload,work,stop,**kw):
            feedback=kw.get('content_data')
            if feedback and feedback['attempt']==2:raise InterruptedError('stop')
            value=copy.deepcopy(p if feedback is None else bad)
            work=Path(work);(work/'partial.txt').write_text(json.dumps(value))
            (work/'metrics.json').write_text(json.dumps({'done_reason':'stop'}))
            (work/'request-metadata.json').write_text(json.dumps({'source_image_sha256':'a'*64,'repair_feedback':feedback}))
            return value
        with patch.object(models,'_generate_single',side_effect=infer):
            with self.assertRaises(InterruptedError):models._extracted_page(self.target,self.job,self.source,self.target)
        with patch.object(models,'_generate_single') as infer:
            with self.assertRaisesRegex(ValueError,'Interrupted repair'):models._extracted_page(self.target,self.job,self.source,self.target)
            infer.assert_not_called()

    def test_completed_legacy_repair_reuses_only_remaining_slot_without_rewriting(self):
        p=broken();bad=self.bad_envelope(p)
        (self.target/'partial.txt').write_text(json.dumps(p))
        (self.target/'metrics.json').write_text(json.dumps({'done_reason':'stop'}))
        (self.target/'request-metadata.json').write_text(json.dumps({'source_image_sha256':'a'*64}))
        old=repair.feedback(p,repair.errors(p,'a'*64),1)
        del old['repair_contract_version'];del old['requested_region_ids'];old['instructions']='Previous repair instructions'
        directory=self.target/'targeted-repair-1';directory.mkdir()
        (directory/'repair-input.json').write_text(json.dumps(old))
        (directory/'partial.txt').write_text(json.dumps(bad))
        (directory/'response.json').write_text(json.dumps(bad))
        (directory/'merge-error.json').write_text(json.dumps({'error':'Legacy diagnostic'}))
        (directory/'metrics.json').write_text(json.dumps({'done_reason':'stop'}))
        (directory/'request-metadata.json').write_text(json.dumps({'source_image_sha256':'a'*64,'repair_feedback':old}))
        immutable={p:p.read_bytes() for p in directory.iterdir()}
        fixed=response(p,['B000033','B000034'])
        with patch.object(models,'_generate_single',return_value=fixed) as infer:
            result=models._extracted_page(self.target,self.job,self.source,self.target)
        self.assertEqual(infer.call_count,1)
        self.assertEqual(infer.call_args.kwargs['content_data']['attempt'],2)
        self.assertIn('previous_response_errors',infer.call_args.kwargs['content_data'])
        self.assertEqual(result['blocks'][32:34],fixed['blocks'])
        self.assertTrue(all(path.read_bytes()==raw for path,raw in immutable.items()))
        changed=copy.deepcopy(old);changed['regions_DATA'][0]['text']='Changed source data'
        self.assertFalse(repair.compatible_cached_feedback(changed,repair.feedback(p,repair.errors(p,'a'*64),1)))


if __name__=='__main__':unittest.main()
