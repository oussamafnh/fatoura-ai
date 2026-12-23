"""OCR with PaddleOCR. Owned by ocr-agent.

run_ocr(image_path) -> list[dict], each dict has: text, confidence, box.
box is 4 corner points [[x, y], ...]. No Streamlit code here.
"""
import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")

_engine = None

SETTINGS = {
    "text_detection_model_name": "PP-OCRv6_small_det",
    "text_recognition_model_name": "PP-OCRv6_small_rec",
    "text_det_limit_side_len": 1280,
    "text_det_limit_type": "max",
    "text_recognition_batch_size": 1,
    "cpu_threads": 9,
}


def _get_engine():
    """Load the OCR model once (it is slow to load).

    Fast defaults (see SETTINGS): small models, the longest image side is shrunk to 1280 px
    for the detector (boxes are still returned in original pixels), one text line at a time
    for recognition, and at most 9 CPU threads. To get the old slow settings, set
    SETTINGS = {} before the first call.
    """
    global _engine
    if _engine is None:
        from paddleocr import PaddleOCR
        _engine = PaddleOCR(use_doc_orientation_classify=False,
                            use_doc_unwarping=False,
                            use_textline_orientation=False,
                            enable_mkldnn=False,
                            **SETTINGS)
    return _engine


def run_ocr(image_path):
    """Read an image and return the text lines found, in reading order."""
    result = _get_engine().predict(str(image_path))
    lines = []
    for page in result:
        for text, score, box in zip(page["rec_texts"], page["rec_scores"], page["rec_polys"]):
            lines.append({"text": text,
                          "confidence": float(score),
                          "box": [[int(x), int(y)] for x, y in box]})
    return lines


def ocr_to_json(image_path, out_path):
    """OCR one image and save the lines as JSON. If out_path exists, just load it (cache)."""
    out_path = Path(out_path)
    if out_path.exists():
        return json.loads(out_path.read_text(encoding="utf-8"))
    lines = run_ocr(image_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(lines, ensure_ascii=False), encoding="utf-8")
    return lines


def run_batch(image_paths, out_dir):
    """OCR many images. Each result goes to out_dir/<image name>.json.
    One failing image does not stop the batch; failures are listed at the end."""
    out_dir = Path(out_dir)
    failures = []
    start = time.time()
    total = len(image_paths)
    for i, path in enumerate(image_paths, 1):
        path = Path(path)
        try:
            ocr_to_json(path, out_dir / (path.stem + ".json"))
        except Exception as e:  # keep going on any error
            failures.append((str(path), repr(e)))
        if i % 25 == 0 or i == total:
            print(f"{i}/{total} done, {time.time() - start:.0f}s elapsed", flush=True)
    print(f"Finished. {len(failures)} failure(s).")
    for p, err in failures:
        print("FAILED:", p, err)


def _batch_from_csv(csv_path, out_dir, splits):
    """Read the labels CSV and OCR the images of the chosen splits, in the given order."""
    import pandas as pd
    df = pd.read_csv(csv_path)
    paths = []
    for s in splits:  # keeps the order given, e.g. val first
        paths += df[df["split"] == s]["image_path"].tolist()
    run_batch(paths, out_dir)


if __name__ == "__main__":
    args = sys.argv[1:]
    if args and args[0] == "--batch":
        splits = ["val", "train", "test"]
        if "--splits" in args:
            splits = args[args.index("--splits") + 1].split(",")
        _batch_from_csv(args[1], args[2], splits)
    else:
        for line in run_ocr(args[0]):
            print(f'{line["confidence"]:.2f}  {line["text"]}')
