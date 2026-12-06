"""Enabled Notes uses the existing single worker, oldest ready heavy stage first."""
import os
from heavy_gate import claim_audio, worker_slot
import meeting_review as review
import notes_store as notes
import notes_models
import operating_policy
import recap_resources


def enabled():
    return os.environ.get('SMARTINIS_NOTES_ENABLED') == '1'


def validate_settings():
    from PIL import Image
    memory=int(os.environ.get('NOTES_MIN_AVAILABLE_MB','8192'))
    context=int(os.environ.get('NOTES_CONTEXT','16384'))
    tokens=int(os.environ.get('NOTES_OUTPUT_TOKENS','4096'))
    if not 512<=memory<=65536 or not 8192<=context<=32768 or not 1024<=tokens<=8192 or tokens>=context-2000:
        raise ValueError('Invalid bounded Notes memory/context settings')
    backend=os.environ.get('NOTES_EXTRACT_BACKEND','legacy')
    if backend not in ('legacy','paddle-qwen'):raise ValueError('Unknown Notes extraction backend')
    if backend=='paddle-qwen':
        from pathlib import Path
        import notes_ocr_pipeline as ocr
        interpreter=Path(os.environ.get('NOTES_OCR_PYTHON',''))
        if not interpreter.is_absolute() or not interpreter.is_file():raise ValueError('Install and configure the isolated OCR environment')
        if os.environ.get('NOTES_MODEL')!=ocr.MODEL or not 8192<=ocr.minimum_mb()<=32768:
            raise ValueError('Configure the reviewed Qwen 9B model and bounded OCR memory admission')
        for key in ['NOTES_OCR_DET_DIR','NOTES_OCR_REC_DIR']:
            if not Path(os.environ.get(key,'')).is_absolute() or not Path(os.environ.get(key,'')).is_dir():
                raise ValueError('Configure installed local OCR model directories')
        if not Path(os.environ.get('NOTES_OCR_MODEL_MANIFEST','')).is_file():raise ValueError('Configure the pinned OCR model manifest')


def choose(audio, recap, note):
    candidates=[(stamp,index,kind) for index,(kind,stamp) in enumerate(
        [('audio',audio),('meeting-recap',recap),('notes',note)]) if stamp is not None]
    return min(candidates)[2] if candidates else None


def step(worker):
    with worker_slot(worker.ROOT) as acquired:
        if not acquired or worker.STOP.is_set():
            return False
        policy = operating_policy.decision(worker.ROOT, report_memory=True)
        audio = None
        if policy.allows('audio'):
            with worker.connect() as db:
                audio = db.execute("SELECT min(created) FROM jobs WHERE state='queued'").fetchone()[0]
        recap = review.oldest_ready(worker.ROOT) if policy.allows('meeting-recap') else None
        note = notes.oldest(worker.ROOT) if policy.allows('notes') else None
        kind=choose(audio,recap,note)
        if kind is None:
            return False
        available=notes_models.available_mb()
        if kind=='notes':
            import notes_ocr_pipeline as ocr
            if ocr.enabled() and (available is None or available<ocr.minimum_mb()):return False
        recap_admission=kind=='meeting-recap' and recap_resources.enabled()
        if not recap_admission and (available is None or available<int(os.environ.get('NOTES_MIN_AVAILABLE_MB','8192'))):
            # No model is loaded and no task is claimed; the durable queue remains intact.
            return False
        if kind=='audio':
            job = claim_audio(worker.connect)
            if job is None:
                return False
            worker.process(job)
            return True
        if kind=='meeting-recap':
            return review.process_next(worker.ROOT,worker.revisions.generate)
        return notes.process_next(worker.ROOT,lambda job,stage,payload,work:
            notes_models.generate(worker.ROOT,job,stage,payload,work,worker.STOP))
