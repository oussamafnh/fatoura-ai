"""LayoutLMv3 for vendor, date and total: train it and use it.

Owned by ml-agent. Needs torch + transformers (not the PaddleOCR environment). No Streamlit.

HOW IT WORKS (read this before an interview)
--------------------------------------------
Training. The model sees the receipt image, its words and the box of each word, and must
give every word one tag (O, B-VENDOR, I-VENDOR, ...). The tags come from src/layout_data.py
and only from the TRAIN split. Words are cut into sub-word pieces (tokens); only the first
piece of each word is scored. A receipt with more than 512 tokens is cut into overlapping
windows (stride 128), so no word is lost. We train in 16-bit (fp16) with a small batch and
gradient accumulation (we add up the gradients of a few small batches, then do one update)
so it fits in 6 GB of GPU memory. After every epoch we score the VAL split with
src.evaluate.score and keep the best epoch.

Reading a field. For each word the model gives a probability for every tag. A word belongs
to a field when its best tag is B- or I- of that field. Neighbouring words of one field form
a group (a new B- starts a new group). The group with the highest mean probability wins and
its words are joined with spaces. If no word is tagged, the field is None.
"""

import math
import os
import random
import time

import numpy as np
import pandas as pd
import torch
from PIL import Image
from transformers import AutoProcessor, LayoutLMv3ForTokenClassification, get_linear_schedule_with_warmup

from src.evaluate import FIELDS, score
from src.layout_data import LABEL2ID, LABELS

MODEL_NAME = "microsoft/layoutlmv3-base"
MAX_LENGTH = 512
STRIDE = 128

_state = {"model": None, "processor": None}


def load_processor():
    """The LayoutLMv3 processor with its own OCR switched off (we bring our own words)."""
    return AutoProcessor.from_pretrained(MODEL_NAME, apply_ocr=False)


def load_model(path):
    """Load a trained model from a folder and remember it for predict()."""
    model = LayoutLMv3ForTokenClassification.from_pretrained(path, use_kernels=False).to("cuda").eval()
    _state["model"] = model
    if _state["processor"] is None:
        _state["processor"] = load_processor()
    return model


def set_seed(seed):
    """Same seed everywhere so a run can be repeated."""
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)


def encode_receipt(receipt, processor, with_labels, image=None):
    """Cut one receipt into windows of at most 512 tokens.

    Returns (windows, encoding). Each window is a dict of tensors: input_ids, attention_mask,
    bbox, pixel_values (and labels when with_labels). encoding gives the word index of each token.
    """
    if image is None:
        image = Image.open(receipt["image_path"]).convert("RGB")
    kwargs = {}
    if with_labels:
        kwargs["word_labels"] = [LABEL2ID[t] for t in receipt["labels"]]
    enc = processor(image, text=receipt["words"], boxes=receipt["boxes"], truncation=True,
                    stride=STRIDE, max_length=MAX_LENGTH, return_overflowing_tokens=True,
                    padding=False, **kwargs)
    windows = []
    for i in range(len(enc["input_ids"])):
        w = {"input_ids": torch.tensor(enc["input_ids"][i]), "attention_mask": torch.tensor(enc["attention_mask"][i]),
             "bbox": torch.tensor(enc["bbox"][i]), "pixel_values": torch.tensor(np.array(enc["pixel_values"][i])).half()}
        if with_labels:
            w["labels"] = torch.tensor(enc["labels"][i])
        windows.append(w)
    return windows, enc


def count_long_receipts(receipts, processor):
    """How many receipts need more than one 512-token window."""
    n_long = 0
    for r in receipts:
        words = r["words"]
        ids = processor.tokenizer(words, boxes=r["boxes"], truncation=False)["input_ids"]
        n_long += int(len(ids) > MAX_LENGTH)
    return n_long


def _batch(windows, pad_id):
    """Stack windows into one batch, padding to the longest one."""
    longest = max(len(w["input_ids"]) for w in windows)
    out = {k: [] for k in windows[0]}
    for w in windows:
        gap = longest - len(w["input_ids"])
        for k, v in w.items():
            if k == "pixel_values":
                out[k].append(v.float())
            elif k == "bbox":
                out[k].append(torch.cat([v, torch.zeros(gap, 4, dtype=v.dtype)]))
            else:
                fill = {"input_ids": pad_id, "attention_mask": 0, "labels": -100}[k]
                out[k].append(torch.cat([v, torch.full((gap,), fill, dtype=v.dtype)]))
    return {k: torch.stack(v).to("cuda") for k, v in out.items()}


def _word_probabilities(receipt, model, processor, image=None):
    """Average probability of every tag for every word. Array (n_words, n_labels)."""
    windows, enc = encode_receipt(receipt, processor, with_labels=False, image=image)
    n_words = len(receipt["words"])
    total = np.zeros((n_words, len(LABELS)))
    seen = np.zeros(n_words)
    batch = _batch(windows, processor.tokenizer.pad_token_id)
    with torch.no_grad(), torch.autocast("cuda", dtype=torch.float16):
        probs = torch.softmax(model(**batch).logits.float(), dim=-1).cpu().numpy()
    for i in range(len(windows)):
        previous = None
        for t, word_id in enumerate(enc.word_ids(i)):
            if word_id is not None and word_id != previous:
                total[word_id] += probs[i, t]
                seen[word_id] += 1
            previous = word_id
    seen[seen == 0] = 1
    return total / seen[:, None]


def _read_fields(words, probs):
    """Turn word probabilities into {"vendor": str|None, "date": ..., "total": ...}."""
    best = probs.argmax(axis=1)
    result = {}
    for field in FIELDS:
        b_id, i_id = LABEL2ID["B-" + field.upper()], LABEL2ID["I-" + field.upper()]
        groups, current = [], []
        for k, tag in enumerate(best):
            if tag not in (b_id, i_id):
                if current:
                    groups.append(current)
                current = []
                continue
            if tag == b_id and current:
                groups.append(current)
                current = []
            current.append(k)
        if current:
            groups.append(current)
        if not groups:
            result[field] = None
            continue
        chosen = max(groups, key=lambda g: float(np.mean(probs[g, b_id] + probs[g, i_id])))
        result[field] = " ".join(words[k] for k in chosen)
    return result


def predict(receipt_words, boxes, image, model=None):
    """Vendor, date and total of one receipt, in the same format as extract_fields.

    receipt_words = list of words, boxes = their boxes scaled to 0..1000, image = PIL image.
    Uses the model given, or the last one loaded with load_model / trained with train.
    Returns {"vendor": str|None, "date": str|None, "total": str|None}.
    """
    model = model or _state["model"]
    if _state["processor"] is None:
        _state["processor"] = load_processor()
    receipt = {"words": receipt_words, "boxes": boxes}
    probs = _word_probabilities(receipt, model, _state["processor"], image=image)
    return _read_fields(receipt_words, probs)


def predict_many(receipts, model, processor):
    """Predictions for a list of receipts (dicts from layout_data). Returns a DataFrame."""
    _state["processor"] = processor
    model.eval()
    rows = []
    for r in receipts:
        probs = _word_probabilities(r, model, processor)
        rows.append({"image_id": r["image_id"], **_read_fields(r["words"], probs)})
    return pd.DataFrame(rows, columns=["image_id", *FIELDS])


def train(train_receipts, val_receipts, val_gold, out_dir, lr, epochs, batch_size=2,
          accumulation=4, seed=42, on_epoch=None):
    """Fine-tune LayoutLMv3 on the train receipts, scoring the val receipts after each epoch.

    val_gold = DataFrame with image_id, vendor, date, total (true labels, used only to score).
    The best epoch by val macro F1 is saved in out_dir. on_epoch(info_dict) is called after
    each epoch. Returns {"history": [...], "best_epoch": int, "best_macro_f1": float,
    "train_seconds": float}.
    """
    set_seed(seed)
    processor = load_processor()
    windows = []
    for r in train_receipts:
        windows += encode_receipt(r, processor, with_labels=True)[0]
    model = LayoutLMv3ForTokenClassification.from_pretrained(
        MODEL_NAME, num_labels=len(LABELS), id2label=dict(enumerate(LABELS)), label2id=LABEL2ID, use_kernels=False).to("cuda")
    optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.01)
    steps_per_epoch = math.ceil(len(windows) / (batch_size * accumulation))
    total_steps = steps_per_epoch * epochs
    scheduler = get_linear_schedule_with_warmup(optimizer, int(0.1 * total_steps), total_steps)
    scaler = torch.amp.GradScaler("cuda")
    generator = torch.Generator().manual_seed(seed)
    pad_id = processor.tokenizer.pad_token_id

    history, best, best_epoch = [], -1.0, 0
    started = time.time()
    for epoch in range(1, epochs + 1):
        model.train()
        order = torch.randperm(len(windows), generator=generator).tolist()
        losses = []
        for step, start in enumerate(range(0, len(order), batch_size), 1):
            batch = _batch([windows[i] for i in order[start:start + batch_size]], pad_id)
            with torch.autocast("cuda", dtype=torch.float16):
                loss = model(**batch).loss
            scaler.scale(loss / accumulation).backward()
            losses.append(float(loss))
            if step % accumulation == 0 or start + batch_size >= len(order):
                scaler.unscale_(optimizer)
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                scaler.step(optimizer)
                scaler.update()
                optimizer.zero_grad(set_to_none=True)
                scheduler.step()
        pred = predict_many(val_receipts, model, processor)
        s = score(pred, val_gold)
        info = {"epoch": epoch, "train_loss": float(np.mean(losses)), "macro_f1": s["macro_f1"],
                **{f"{f}_f1": s[f]["f1"] for f in FIELDS}, **{f"{f}_correct": s[f]["n_correct"] for f in FIELDS},
                "seconds": time.time() - started}
        history.append(info)
        if s["macro_f1"] > best:
            best, best_epoch = s["macro_f1"], epoch
            os.makedirs(out_dir, exist_ok=True)
            model.save_pretrained(out_dir)
        if on_epoch:
            on_epoch(info)
    seconds = time.time() - started
    del model, optimizer
    torch.cuda.empty_cache()
    return {"history": history, "best_epoch": best_epoch, "best_macro_f1": best, "train_seconds": seconds}
