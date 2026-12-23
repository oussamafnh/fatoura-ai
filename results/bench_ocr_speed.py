"""OCR speed benchmark. Prints times, line counts and scores only (never receipt text).

Run from the project root, one setting per process:
  .venv/Scripts/python.exe results/bench_ocr_speed.py --tag t1 --split dev --n 6 --side 960
Options: --det/--rec model names, --side (0 = library default), --limit-type, --threads,
--rec-batch, --out folder (default data/processed/ocr_cache_fast/<tag>), --score.
"""
import argparse
import ctypes
import json
import os
import statistics
import sys
import time

sys.path.insert(0, ".")


def lower_priority():
    """Run this process at below-normal priority (Windows)."""
    try:
        ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)
    except Exception:
        pass


class Timed:
    """Wrap a sub-model so we can add up the time spent inside it."""

    def __init__(self, model):
        self.model, self.total = model, 0.0

    def __call__(self, *a, **k):
        t = time.perf_counter()
        out = list(self.model(*a, **k))
        self.total += time.perf_counter() - t
        return iter(out)

    def __getattr__(self, name):
        return getattr(self.model, name)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", required=True)
    ap.add_argument("--split", default="dev")
    ap.add_argument("--n", type=int, default=0)
    ap.add_argument("--ids", default="")
    ap.add_argument("--det", default=None)
    ap.add_argument("--rec", default=None)
    ap.add_argument("--side", type=int, default=0)
    ap.add_argument("--limit-type", default="max")
    ap.add_argument("--threads", type=int, default=0)
    ap.add_argument("--rec-batch", type=int, default=0)
    ap.add_argument("--out", default=None)
    ap.add_argument("--score", action="store_true")
    a = ap.parse_args()
    lower_priority()

    import cv2
    import pandas as pd
    from paddleocr import PaddleOCR

    out = a.out or f"data/processed/ocr_cache_fast/{a.tag}"
    os.makedirs(out, exist_ok=True)
    m = pd.read_csv("data/labels/moroccan_map.csv")
    ids = m[m.split == a.split].image_id.tolist()
    if a.ids:
        ids = a.ids.split(",")
    if a.n:
        ids = ids[:a.n]

    kw = dict(use_doc_orientation_classify=False, use_doc_unwarping=False,
              use_textline_orientation=False, enable_mkldnn=False)
    if a.det:
        kw["text_detection_model_name"] = a.det
    if a.rec:
        kw["text_recognition_model_name"] = a.rec
    if a.side:
        kw["text_det_limit_side_len"] = a.side
        kw["text_det_limit_type"] = a.limit_type
    if a.threads:
        kw["cpu_threads"] = a.threads
    if a.rec_batch:
        kw["text_recognition_batch_size"] = a.rec_batch

    t0 = time.perf_counter()
    eng = PaddleOCR(**kw)
    load = time.perf_counter() - t0
    pipe = eng.paddlex_pipeline._pipeline
    pipe.text_det_model = det = Timed(pipe.text_det_model)
    pipe.text_rec_model = rec = Timed(pipe.text_rec_model)
    eng.predict("data/processed/moroccan/" + os.listdir("data/processed/moroccan")[0])
    det.total = rec.total = 0.0

    times, dets, recs, nlines, oob = [], [], [], [], 0
    for i in ids:
        p = f"data/processed/moroccan/{i}.jpg"
        h, w = cv2.imread(p).shape[:2]
        d0, r0 = det.total, rec.total
        t = time.perf_counter()
        res = eng.predict(p)
        times.append(time.perf_counter() - t)
        dets.append(det.total - d0)
        recs.append(rec.total - r0)
        lines = []
        for page in res:
            for tx, sc, bx in zip(page["rec_texts"], page["rec_scores"], page["rec_polys"]):
                pts = [[int(x), int(y)] for x, y in bx]
                oob += any(x < -w * .05 or x > w * 1.05 or y < -h * .05 or y > h * 1.05 for x, y in pts)
                lines.append({"text": tx, "confidence": float(sc), "box": pts})
        nlines.append(len(lines))
        with open(f"{out}/{i}.json", "w", encoding="utf-8") as fh:
            json.dump(lines, fh, ensure_ascii=False)

    print(f"TAG {a.tag} | n={len(ids)} | load {load:.1f}s | per image median {statistics.median(times):.1f}s "
          f"max {max(times):.1f}s | det median {statistics.median(dets):.1f}s | rec median "
          f"{statistics.median(recs):.1f}s | lines median {statistics.median(nlines)} "
          f"total {sum(nlines)} | boxes outside image {oob}")
    if a.score:
        score_dir(out, a.split, ids)


def score_dir(cache, split, ids=None):
    """Score a folder of OCR json files with the same code as results/run_baseline.py."""
    import pandas as pd
    from src.evaluate import score
    from src.extract import extract_fields
    mor = pd.read_csv("data/labels/moroccan_labels.csv", dtype=str, encoding="utf-8-sig")
    sp = pd.read_csv("data/labels/moroccan_map.csv")[["image_id", "split"]]
    mor = mor.drop(columns="split").merge(sp, on="image_id")
    gold = mor[mor.split == split]
    gold = gold[[os.path.exists(f"{cache}/{i}.json") for i in gold.image_id]]
    preds = []
    for i in gold.image_id:
        with open(f"{cache}/{i}.json", encoding="utf-8") as fh:
            preds.append({"image_id": i, **extract_fields(json.load(fh))})
    s = score(pd.DataFrame(preds), gold)
    print(f"SCORE {cache} split={split} n={len(gold)} " + " ".join(
        f"{f}={s[f]['n_correct']}/{s[f]['n_gold']} F1={s[f]['f1']:.2f}" for f in ["vendor", "date", "total"])
        + f" macro={s['macro_f1']:.2f}")


if __name__ == "__main__":
    main()
