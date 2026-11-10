"""Isolated CPU PaddleOCR command. Local input/output files; no source leaves the server."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import time


def main():
    parser=argparse.ArgumentParser();parser.add_argument('image',type=Path);parser.add_argument('output',type=Path)
    args=parser.parse_args()
    if args.image.is_symlink() or not args.image.is_file():raise ValueError('Unsafe OCR input')
    from PIL import Image
    from paddleocr import PaddleOCR
    import paddleocr,paddle
    started=time.monotonic()
    if (manifest:=os.environ.get('NOTES_OCR_MODEL_MANIFEST')):
        for name,expected in json.loads(Path(manifest).read_text())['files'].items():
            path=Path(name)
            if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest()!=expected:
                raise ValueError('Pinned OCR model files changed')
    # No deskew/unwarping/rotation: boxes must refer to the exact oriented cached image.
    engine=PaddleOCR(text_detection_model_name='PP-OCRv5_server_det',
        text_recognition_model_name='latin_PP-OCRv5_mobile_rec',
        text_detection_model_dir=os.environ.get('NOTES_OCR_DET_DIR'),
        text_recognition_model_dir=os.environ.get('NOTES_OCR_REC_DIR'),
        use_doc_orientation_classify=False,use_doc_unwarping=False,use_textline_orientation=False,
        device='cpu',cpu_threads=4,enable_mkldnn=False,text_rec_score_thresh=0.0)
    outputs=list(engine.predict(str(args.image)))
    if len(outputs)!=1:raise ValueError('Expected exactly one OCR page')
    raw=outputs[0].json
    if callable(raw):raw=raw()
    if isinstance(raw,str):raw=json.loads(raw)
    data=raw.get('res',raw)
    with Image.open(args.image) as image:width,height=image.size
    value={'schema':'smartinis-paddle-ocr/1','image_sha256':hashlib.sha256(args.image.read_bytes()).hexdigest(),
        'width':width,'height':height,'texts':data['rec_texts'],'scores':data['rec_scores'],
        'boxes':data['rec_boxes'],'detected_polygons':data.get('dt_polys',[]),
        'versions':{'paddleocr':paddleocr.__version__,'paddlepaddle':paddle.__version__},
        'models':['PP-OCRv5_server_det','latin_PP-OCRv5_mobile_rec'],
        'elapsed_seconds':time.monotonic()-started}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    temporary=args.output.with_suffix('.tmp')
    temporary.write_text(json.dumps(value,ensure_ascii=False,allow_nan=False),encoding='utf-8')
    os.replace(temporary,args.output)


if __name__=='__main__':main()
