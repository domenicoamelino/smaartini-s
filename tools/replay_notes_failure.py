"""Replay privately saved failure JSON without invoking a model or modifying the note.

Usage: python tools/replay_notes_failure.py PRIVATE_NOTE_DIRECTORY
Only counts, geometry and pass/fail evidence are printed. Source text stays private.
"""
import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import notes_models as models
import notes_repair as repair


def main():
    folder=Path(sys.argv[1]);source=json.loads((folder/'source.json').read_text())
    assert hashlib.sha256((folder/source['original']).read_bytes()).hexdigest()==source['sha256']
    assert hashlib.sha256((folder/source['derivative']).read_bytes()).hexdigest()==source['derivative_sha256']
    original=folder/'work'/'3d9b15f864b340c284371c193645ae70'
    value=json.loads((original/'partial.txt').read_text())
    old_retry=json.loads((original/'validation-retry-1'/'partial.txt').read_text())
    assert len(value['blocks'])==42
    assert [b['bbox'] for b in value['blocks']]==[b['bbox'] for b in old_retry['blocks']]
    value['image_sha256']=source['sha256']
    failures=repair.errors(value,source['sha256'])
    assert [(e['region_id'],e['bbox']) for e in failures]==[
        ('B000033',[.01,.98,.47,1.02]),('B000034',[.01,1.02,.47,1.05])]
    ids=repair.targets(value,failures)
    attempts=[]
    def infer(*args,**kw):
        feedback=kw.get('content_data');attempts.append(feedback)
        if feedback is None:return copy.deepcopy(value)
        assert feedback['validation_errors']==failures
        assert len(feedback['preserved_region_ids'])==40
        return {'schema':repair.VERSION,'image_sha256':source['sha256'],
            'blocks':copy.deepcopy([b for b in value['blocks'] if b['id'] in ids]),'unresolved_ids':[]}
    with tempfile.TemporaryDirectory() as temp, patch.object(models,'_generate_single',side_effect=infer):
        try:models._extracted_page(Path(temp),{},source,Path(temp))
        except ValueError as exc:assert 'Identical invalid' in str(exc)
        else:raise AssertionError('Repeated invalid coordinates accepted')
    assert len(attempts)==2
    print(json.dumps({'regions':42,'preserved_regions':40,'errors':failures,
        'legacy_retry_identical_coordinates':True,'new_flow':'identical-invalid -> recoverable manual review',
        'live_model_calls':0,'historical_note_modified':False},indent=2))


if __name__=='__main__':main()
