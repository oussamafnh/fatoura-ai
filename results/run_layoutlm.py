"""Train LayoutLMv3 on SROIE train, choose settings on val, score test once. Writes results/layoutlm.md.

Run from the project root with the training environment (needs the GPU):
  E:\\fatoura-ai-env\\venv\\Scripts\\python.exe results/run_layoutlm.py [learning rates] [epochs]
Example: ... results/run_layoutlm.py 2e-5,5e-5 8
Set TMP, TEMP, HF_HOME, HF_HUB_OFFLINE=1 and TOKENIZERS_PARALLELISM=false first.
"""
import ctypes
import json
import os
import sys
import time

import mlflow
import pandas as pd
from PIL import Image

sys.path.insert(0, ".")
from src import layout_model as lm
from src.evaluate import score
from src.layout_data import build_receipt, load_receipts, match_counts

ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)

LEARNING_RATES = [float(x) for x in (sys.argv[1] if len(sys.argv) > 1 else "2e-5,5e-5").split(",")]
EPOCHS = int(sys.argv[2]) if len(sys.argv) > 2 else 8
SEED = 42
CHECKPOINTS = r"E:\fatoura-ai-env\checkpoints"
FAST = "data/processed/ocr_cache_fast"
FIELD_NAMES = ["vendor", "date", "total"]


def load_moroccan(split_name):
    """Moroccan receipts of one split: (receipts without labels, gold DataFrame)."""
    gold = pd.read_csv("data/labels/moroccan_labels.csv", dtype=str, encoding="utf-8-sig")
    split = pd.read_csv("data/labels/moroccan_map.csv")[["image_id", "split"]]
    gold = gold.drop(columns="split").merge(split, on="image_id")
    gold = gold[gold.split == split_name]
    cache = f"{FAST}/final_{split_name}"
    gold = gold[[os.path.exists(f"{cache}/{i}.json") for i in gold.image_id]]
    receipts = []
    for i in gold.image_id:
        path = f"data/processed/moroccan/{i}.jpg"
        width, height = Image.open(path).size
        with open(f"{cache}/{i}.json", encoding="utf-8") as fh:
            receipts.append(build_receipt(i, json.load(fh), width, height, image_path=path))
    return receipts, gold


def read_rules(path="results/baseline_fast.md"):
    """The rule scores already written in baseline_fast.md: {(set, field): (correct/labelled, f1)}."""
    rules = {}
    for line in open(path, encoding="utf-8"):
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == 5 and cells[2] in FIELD_NAMES + ["macro"]:
            rules[(cells[0], cells[2])] = (cells[3], cells[4])
    return rules


def main():
    started = time.time()
    labels = pd.read_csv("data/labels/sroie_labels.csv", dtype=str)
    labels = labels[labels.split.isin(["train", "val", "test"]) & (labels.dup_of_test != "True")]
    parts, counts = {}, {}
    for name in ["train", "val", "test"]:
        parts[name], missing = load_receipts(labels[labels.split == name], f"{FAST}/sroie", keep_labels=name == "train")
        counts[name] = match_counts(parts[name])
        print(name, len(parts[name]), "without OCR:", missing, counts[name], flush=True)
    gold = {n: labels[labels.split == n][["image_id", "vendor", "date", "total"]] for n in ["val", "test"]}
    mor = {n: load_moroccan(n) for n in ["dev", "test"]}
    print("moroccan receipts", {n: len(v[0]) for n, v in mor.items()}, flush=True)

    processor = lm.load_processor()
    long_counts = {n: lm.count_long_receipts(r, processor) for n, r in parts.items()}
    long_counts["moroccan"] = sum(lm.count_long_receipts(v[0], processor) for v in mor.values())
    print("receipts above 512 tokens", long_counts, flush=True)

    mlflow.set_tracking_uri("file:///F:/oussama/fatoura-ai/mlruns")
    mlflow.set_experiment("layoutlmv3-sroie")
    runs = []
    for lr in LEARNING_RATES:
        out_dir = os.path.join(CHECKPOINTS, f"lr_{lr:g}")
        with mlflow.start_run(run_name=f"lr_{lr:g}"):
            mlflow.log_params({"lr": lr, "epochs": EPOCHS, "batch_size": 2, "accumulation": 4,
                               "seed": SEED, "max_length": 512, "stride": 128, "train_receipts": len(parts["train"])})
            result = lm.train(parts["train"], parts["val"], gold["val"], out_dir, lr, EPOCHS, seed=SEED,
                              on_epoch=lambda info: (print(info, flush=True),
                                                     mlflow.log_metrics({k: v for k, v in info.items() if k != "epoch"}, step=info["epoch"])))
            mlflow.log_metrics({"best_macro_f1": result["best_macro_f1"], "best_epoch": result["best_epoch"],
                                "train_seconds": result["train_seconds"]})
        runs.append({"lr": lr, "dir": out_dir, **result})

    best = max(runs, key=lambda r: r["best_macro_f1"])
    print("best run: lr", best["lr"], "epoch", best["best_epoch"], "val macro", best["best_macro_f1"], flush=True)
    model = lm.load_model(best["dir"])

    evaluation = {}
    for name, receipts, gold_df in [("SROIE val", parts["val"], gold["val"]),
                                    ("SROIE test", parts["test"], gold["test"]),
                                    ("Moroccan dev", mor["dev"][0], mor["dev"][1]),
                                    ("Moroccan test", mor["test"][0], mor["test"][1])]:
        evaluation[name] = (len(receipts), score(lm.predict_many(receipts, model, processor), gold_df))
        print(name, evaluation[name][1]["macro_f1"], flush=True)

    rules = read_rules()
    out = ["# LayoutLMv3 against the rule baseline", "",
           "Made by `results/run_layoutlm.py`. Rules = the numbers already in `baseline_fast.md` (not recomputed).",
           "Both use the same fast OCR text and the same `score()` in `src/evaluate.py`.", "",
           "| Set | Receipts | Field | Rules correct / labelled | Rules F1 | LayoutLMv3 correct / labelled | LayoutLMv3 F1 |",
           "|---|---|---|---|---|---|---|"]
    for name, (n, s) in evaluation.items():
        for f in FIELD_NAMES:
            rc, rf = rules[(name, f)]
            out.append(f"| {name} | {n} | {f} | {rc} | {rf} | {s[f]['n_correct']} / {s[f]['n_gold']} | {s[f]['f1']:.2f} |")
        out.append(f"| {name} | {n} | macro | | {rules[(name, 'macro')][1]} | | {s['macro_f1']:.2f} |")

    out += ["", "## Training", "",
            f"- Model: microsoft/layoutlmv3-base (licence CC BY-NC-SA 4.0). Seed {SEED}. fp16, batch 2 x accumulation 4, max 512 tokens, stride 128.",
            f"- Train receipts: {len(parts['train'])} (SROIE train only). Maximum epochs per run: {EPOCHS}.",
            f"- Chosen by val macro F1: learning rate {best['lr']:g}, epoch {best['best_epoch']} (val macro F1 {best['best_macro_f1']:.3f}).",
            f"- Training time: " + ", ".join(f"lr {r['lr']:g}: {r['train_seconds'] / 60:.1f} min" for r in runs)
            + f". Whole script: {(time.time() - started) / 60:.1f} min.",
            f"- Receipts above 512 tokens (need more than one window): {long_counts}.", "",
            "## Val scores per epoch", "", "| lr | epoch | train loss | vendor F1 | date F1 | total F1 | macro F1 |", "|---|---|---|---|---|---|---|"]
    for r in runs:
        for h in r["history"]:
            out.append(f"| {r['lr']:g} | {h['epoch']} | {h['train_loss']:.3f} | {h['vendor_f1']:.2f} | {h['date_f1']:.2f} | {h['total_f1']:.2f} | {h['macro_f1']:.3f} |")

    out += ["", "## Words matched to the gold answer (receipts)", "",
            "Found = the gold answer was located in the OCR words. Not found = the field stays O on that receipt. No gold = nothing to find.",
            "Only train labels were used for training; val and test were only counted.", "",
            "| Split | Receipts | Field | Found | Not found | No gold |", "|---|---|---|---|---|---|"]
    for name in ["train", "val", "test"]:
        for f in FIELD_NAMES:
            c = counts[name][f]
            out.append(f"| {name} | {len(parts[name])} | {f} | {c['found']} | {c['not_found']} | {c['no_gold']} |")

    out += ["", "## Read these numbers with care",
            "- Moroccan test has 10 receipts: one receipt moves a score by 10 points. Moroccan dev has 21.",
            "- The model was trained on SROIE only. The Moroccan receipts are a different kind of document, so those rows test transfer.",
            "- The SROIE test split and the Moroccan test split were scored once, after the settings were chosen on val.",
            "- Settings were chosen among only the learning rates and epochs shown above; val has 93 receipts, so small gaps are noise.",
            "- Fields that were not found in the OCR words are left as O in training, so the model also sees some true answers labelled as O.",
            "- A field the OCR misread cannot be fixed by the model: it only picks words, it does not rewrite them.",
            "- Vendor is exact match after cleaning, as in the rules table."]
    open("results/layoutlm.md", "w", encoding="utf-8").write("\n".join(out) + "\n")
    print("\n".join(out))


main()
