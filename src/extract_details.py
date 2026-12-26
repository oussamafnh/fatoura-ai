"""Rule-based readers for HT, TVA, TTC, TVA rate, ICE, invoice number, phone and line items.

Everything here works on the OCR text only. Values are returned as printed on the receipt
(raw strings), never converted or guessed. If a reader finds nothing it returns None
(or [] for the items). Nothing in this file raises on odd input.

Public functions:
    extract_details(ocr_lines) -> dict
    check_details(details, total=None) -> list of short warnings
"""
import re

from src.evaluate import normalize_total
from src.extract import _norm, group_lines

TOLERANCE = 0.05
KNOWN_RATES = {0.0, 7.0, 10.0, 14.0, 20.0}

_ARABIC_DIGITS = str.maketrans("\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669", "0123456789")

# ------------------------------------------------------------------ number patterns

_NOT_AFTER = r"(?![\d]|[.,]\d|\s?%)"
_AMT = (r"(?<![\d.,/])(?:\d{1,3}(?: \d{3})+[.,]\d{2,3}|\d{1,3}(?:[.,]\d{3})+[.,]\d{2}|\d+[.,]\d{2,3})"
        + _NOT_AFTER)
_INT = r"(?<![\w.,/*+-])\d{1,6}(?![\d*/]|[.,]\d|\s?%|[A-Za-z])"
_TOKEN = re.compile(_AMT + "|" + _INT)
_AMT_RE = re.compile(_AMT)
_RATE_RE = re.compile(r"(?<![\d.,])(\d{1,2}(?:[.,]\d{1,2})?)\s?%")
_AMOUNT_ONLY = re.compile(r"^\W{0,4}(?:" + _AMT + r"|\d{1,7})\W{0,4}(?:MAD|DHS?|DH)?\W{0,3}$", re.IGNORECASE)
_INT_AFTER_LABEL = re.compile(r"^\D{0,12}?(\d{1,3}(?: \d{3})+|\d+)(?![\d]|[.,]\d|\s?%)")

# ------------------------------------------------------------------ label patterns

_LB = r"(?<![A-Za-z])(?<![A-Za-z]\.)"
_LABELS = [
    ("HT", re.compile(_LB + r"(?:H\.?\s?T(?![A-Za-z])|HORS\s+TAXES?(?![A-Za-z]))", re.IGNORECASE)),
    ("TVA", re.compile(_LB + r"T\.?\s?V\.?\s?A(?![A-Za-z])", re.IGNORECASE)),
    ("TTC", re.compile(_LB + r"T\.?\s?T\.?\s?C(?![A-Za-z])", re.IGNORECASE)),
    ("PAYER", re.compile(r"(?<![A-Za-z])[A\u00c0]\s?PAYER(?![A-Za-z])", re.IGNORECASE)),
    ("TOTAL", re.compile(r"(?<![A-Za-z])TOTAL(?![A-Za-z])", re.IGNORECASE)),
]
_TIER = {"TTC": 4, "PAYER": 5, "TOTAL": 1}


def _clean_text(lines):
    """Text of each grouped line, with Arabic-Indic digits turned into 0-9."""
    return [str(ln["text"]).translate(_ARABIC_DIGITS) for ln in lines]


def _find_labels(text):
    """All HT / TVA / TTC / PAYER / TOTAL labels in a text as (start, end, name), left to right."""
    found = []
    for name, rx in _LABELS:
        for m in rx.finditer(text):
            found.append((m.start(), m.end(), name))
    found.sort()
    out = []
    for item in found:
        if out and item[0] < out[-1][1]:
            continue
        out.append(item)
    return out


def _first_amount(segment, allow_integer):
    """First amount in a text segment as printed, or None. Integers only if allowed."""
    m = _AMT_RE.search(segment)
    if m:
        return m.group(0)
    if allow_integer:
        m = _INT_AFTER_LABEL.match(segment)
        if m:
            return m.group(1)
    return None


def _rate_in(text):
    """The TVA rate printed as 'NN %' in a text, if it is a usual Moroccan rate."""
    for m in _RATE_RE.finditer(text):
        try:
            if float(m.group(1).replace(",", ".")) in KNOWN_RATES:
                return m.group(1)
        except ValueError:
            pass
    return None


def _sum_text(values):
    """Sum of printed amounts, written with 2 decimals."""
    return f"{sum(values):.2f}"


# ------------------------------------------------------------------ HT / TVA / TTC

def _read_amounts(texts):
    """Read HT, TVA, TTC and the TVA rate. Returns a dict with ht, tva, ttc, tva_rate."""
    cand = {"HT": [], "TVA": [], "TTC": []}
    tva_total = []
    rates = []
    for i, text in enumerate(texts):
        labels = _find_labels(text)
        if not labels:
            continue
        names = [n for _, _, n in labels]
        if "TVA" in names:
            r = _rate_in(text)
            if r:
                rates.append(r)
        has_amount = bool(_AMT_RE.search(text))
        if len(labels) >= 2 and not has_amount and i + 1 < len(texts):
            if _read_header_row(text, labels, texts[i + 1], cand, rates):
                continue
        for k, (start, end, name) in enumerate(labels):
            stop = labels[k + 1][0] if k + 1 < len(labels) else len(text)
            seg = text[end:stop]
            raw = _first_amount(seg, allow_integer=name in ("HT", "TTC", "PAYER", "TOTAL"))
            if raw is None and k == len(labels) - 1 and not has_amount and i + 1 < len(texts):
                nxt = texts[i + 1].strip()
                if _AMOUNT_ONLY.match(nxt):
                    raw = _first_amount(nxt, allow_integer=name != "TVA")
            if raw is None:
                continue
            before = _norm(text[:start])
            if name == "PAYER" and re.search(r"\bHORS\b", _norm(text)):
                continue
            if name in ("TTC", "TOTAL") and re.search(r"\b(SOUS|IMPAYES?)\b", before):
                continue
            if name == "TOTAL" and (before.endswith("SOUS") or "SOUS TOTAL" in _norm(text[:end])):
                continue
            if name == "TOTAL" and re.search(r"\b(HT|TVA)\b", _norm(text[end:stop + 0])):
                continue
            if name in ("PAYER", "TOTAL", "TTC"):
                cand["TTC"].append((_TIER[name], i, raw))
            elif name == "HT":
                cand["HT"].append((1, i, raw))
            else:
                total_line = bool(re.search(r"\b(TOTAL|MONTANT)\b", _norm(text[:start])))
                cand["TVA"].append((1, i, raw, _rate_in(text), total_line))
                if total_line:
                    tva_total.append(raw)

    ht = max(cand["HT"], key=lambda c: (c[0], c[1]))[2] if cand["HT"] else None
    ttc = max(cand["TTC"], key=lambda c: (c[0], c[1]))[2] if cand["TTC"] else None
    tva = _pick_tva(cand["TVA"], tva_total)
    rate = rates[0] if rates else None
    return {"ht": ht, "tva": tva, "ttc": ttc, "tva_rate": rate}


def _pick_tva(cands, tva_total):
    """One TVA amount from the TVA lines. A 'total TVA' line wins; several rates are summed."""
    if not cands:
        return None
    if tva_total:
        return tva_total[-1]
    raws = []
    for c in cands:
        if c[2] not in raws:
            raws.append(c[2])
    if len(raws) == 1:
        return raws[0]
    rates = {c[3] for c in cands if c[3]}
    if len(rates) > 1:
        values = [normalize_total(r) for r in raws]
        if None not in values:
            return _sum_text(values)
    return cands[-1][2]


def _read_header_row(text, labels, next_text, cand, rates):
    """Labels on one line (HT, TVA, TTC as column titles) and the values on the next line."""
    names = []
    for _, _, name in labels:
        if name in ("HT", "TVA", "TTC", "PAYER"):
            names.append("TTC" if name == "PAYER" else name)
    if labels[-1][2] == "TOTAL" and names and "TTC" not in names:
        names.append("TTC")
    names = [n for n in names if n in ("HT", "TVA", "TTC")]
    if len(names) < 2:
        return False
    values = [m.group(0) for m in _AMT_RE.finditer(next_text)]
    if len(values) < len(names):
        return False
    values = values[-len(names):]
    for name, raw in zip(names, values):
        if name == "TVA":
            cand["TVA"].append((1, 0, raw, None, True))
        else:
            cand[name].append((4, 0, raw))
    r = _rate_in(text) or _rate_in(next_text)
    if r:
        rates.append(r)
    else:
        for m in re.finditer(r"(?<![\d.,])(\d{1,2})(?![\d.,])", next_text):
            if float(m.group(1)) in KNOWN_RATES and float(m.group(1)) != 0:
                rates.append(m.group(1))
                break
    return True


# ------------------------------------------------------------------ ICE

_ICE_RE = re.compile(
    r"(?<![A-Za-z])I\.?\s?C\.?\s?E\.?(?![A-Za-z])[^0-9]{0,24}?(?P<digits>(?:\d[ .\-]?){14}\d)(?!\d)",
    re.IGNORECASE)
_ICE_LABEL = re.compile(r"(?<![A-Za-z])I\.?\s?C\.?\s?E\.?(?![A-Za-z])", re.IGNORECASE)
_ICE_NEXT = re.compile(r"^\W{0,3}((?:\d[ .\-]?){14}\d)(?!\d)")
_OTHER_IDS = re.compile(r"(?<![A-Za-z])(I\.?\s?F|R\.?\s?C|CNSS|C\.N\.S\.S|PATENTE|T\.?P)(?![A-Za-z])", re.IGNORECASE)


def _read_ice(texts):
    """15-digit ICE of the receipt. Skips the client's ICE and prefers the footer with IF/RC/CNSS."""
    found = []
    for i, text in enumerate(texts):
        footer = bool(_OTHER_IDS.search(text))
        for m in _ICE_RE.finditer(text):
            digits = re.sub(r"\D", "", m.group("digits"))
            client = bool(re.search(r"CLIENT", _norm(text[:m.start("digits")])))
            found.append((digits, client, footer))
        if i + 1 < len(texts) and _ICE_LABEL.search(text) and not _ICE_RE.search(text):
            m = _ICE_NEXT.match(texts[i + 1].strip())
            if m:
                client = bool(re.search(r"CLIENT", _norm(text)))
                found.append((re.sub(r"\D", "", m.group(1)), client, False))
    own = [f for f in found if not f[1]]
    for f in own:
        if f[2]:
            return f[0]
    return own[0][0] if own else None


# ------------------------------------------------------------------ invoice number

_VALUE = r"([A-Za-z0-9][A-Za-z0-9/\-_.]*)"
_NO = r"(?:N\s?[\u00b0\u00ba]|N\.|NO\b|NUM\w*)?"
_INVOICE_RES = [
    re.compile(r"(?<![A-Za-z])FACTURE(?![A-Za-z])\s*(?:CAISSE\s*)?" + _NO + r"\s*[:.\-]?\s*" + _VALUE, re.IGNORECASE),
    re.compile(r"N\s?[\u00b0\u00ba]\s*(?:DE\s*)?FACTURE\s*[:.\-]?\s*" + _VALUE, re.IGNORECASE),
]
_BARE_NO = re.compile(r"^N\s?[\u00b0\u00ba]\s*[:.\-]?\s*" + _VALUE, re.IGNORECASE)
_REF = re.compile(r"(?<![A-Za-z])R[\u00e9eE]F\.?\s*[:.\-]?\s*" + _VALUE, re.IGNORECASE)
_TICKET = re.compile(r"(?<![A-Za-z])(?:TICKET|RE[C\u00c7]U)(?![A-Za-z])\s*" + _NO + r"\s*[:.\-]?\s*" + _VALUE, re.IGNORECASE)
_BL = re.compile(r"(?<![A-Za-z])BL(?![A-Za-z])\s*(?:N\s?[\u00b0\u00ba]\s*[:.]?|[:.])\s*" + _VALUE, re.IGNORECASE)
_DATE_LIKE = re.compile(r"^\d{1,4}[/.\-]\d{1,2}[/.\-]\d{1,4}$")


def _good_invoice_value(value):
    """True if a captured value looks like an invoice number (digits, not a date, not an ICE or phone)."""
    value = value.strip(".-/_")
    digits = re.sub(r"\D", "", value)
    if len(value) < 2 or not digits:
        return False
    if _DATE_LIKE.match(value):
        return False
    if len(digits) >= 10 and len(digits) == len(re.sub(r"[^A-Za-z0-9]", "", value)):
        return False
    return True


def _read_invoice_no(texts):
    """Invoice number: after 'Facture' first, then a bare 'N' line under it, then Ref, Ticket, BL."""
    for i, text in enumerate(texts):
        for rx in _INVOICE_RES:
            for m in rx.finditer(text):
                if _good_invoice_value(m.group(1)):
                    return m.group(1).strip(".-/_")
    for i, text in enumerate(texts):
        if i and re.search(r"(?<![A-Za-z])FACTURE(?![A-Za-z])", texts[i - 1], re.IGNORECASE):
            m = _BARE_NO.match(text.strip())
            if m and _good_invoice_value(m.group(1)):
                return m.group(1).strip(".-/_")
    for rx in (_REF, _TICKET, _BL):
        for text in texts:
            for m in rx.finditer(text):
                if _good_invoice_value(m.group(1)):
                    return m.group(1).strip(".-/_")
    return None


# ------------------------------------------------------------------ phone

_PHONE_RE = re.compile(
    r"(?<![\d])(?:(?:\+|00)\s?212[\s.\-()]*0?\s?[5-7](?:[\s.\-]?\d){8}|0[5-7](?:[\s.\-]?\d){8})(?!\d)")
_PHONE_WORDS = re.compile(r"(?<![A-Za-z])(T[E\u00c9]L|GSM|MOBILE|PHONE|T[E\u00c9]L[E\u00c9]PHONE|WHATSAPP)", re.IGNORECASE)
_FAX_BEFORE = re.compile(r"(?<![A-Za-z/])FAX\s*[:.\-]*\s*$", re.IGNORECASE)


def _read_phone(texts):
    """First Moroccan phone number as printed. Numbers right after 'Fax' are skipped."""
    plain = []
    for text in texts:
        for m in _PHONE_RE.finditer(text):
            if _FAX_BEFORE.search(text[:m.start()]):
                continue
            value = m.group(0).strip()
            if _PHONE_WORDS.search(text[:m.start()]):
                return value
            plain.append(value)
    return plain[0] if plain else None


# ------------------------------------------------------------------ line items

_HEADER_KINDS = {
    "desc": re.compile(r"^(DESIGNATIONS?|ARTICLES?|DESCRIPTION|PRODUITS?|LIBELLE|DETAIL)$"),
    "qty": re.compile(r"^(QTE|QTY|QT|QUANTITES?|NBR|QUANT)$"),
    "price": re.compile(r"^(PU\w{0,3}|PRIX|PRIXUNIT\w*)$"),
    "amount": re.compile(r"^(MONTANT|TOTAL|PT|TOTALHT|TOTALTTC)$"),
}
_STOP_ROW = re.compile(r"\b(TOTAL|NET|TVA|HT|TTC|TAXE|HORS|ARRETE\w*|TAUX|MODE|CONDITIONS?)\b")
_SKIP_CONTINUATION = re.compile(r"\b(ICE|IF|RC|CNSS|PATENTE|CHQ|CHEQUE|ARRETE\w*|RIB|TEL|FAX|EMAIL)\b")
_UNIT_WORDS = {"U", "UN", "ST", "M", "M2", "M3", "ML", "KG", "L", "PCS", "PC", "P", "G"}
_GAP_OK = re.compile(r"^\s*(?:[A-Za-z]{1,3}\d?)?\s*$")
_REST_OK = re.compile(r"^\s*(?:MAD|DHS?|DH)?\s*$", re.IGNORECASE)
_LEAD_QTY = re.compile(r"^\s*(\d{1,4}(?:[.,]\d{1,3})?)\s*[\u2022\u00b7*\-]?\s+(?=\S)")


def _header_info(text):
    """Return (set of column kinds, position of qty word, position of price word) of a header-like line."""
    if _AMT_RE.search(text):
        return set(), None, None
    kinds, qty_pos, price_pos = set(), None, None
    for pos, word in enumerate(re.findall(r"[A-Z0-9]+", _norm(text))):
        for kind, rx in _HEADER_KINDS.items():
            if rx.match(word):
                kinds.add(kind)
                if kind == "qty" and qty_pos is None:
                    qty_pos = pos
                if kind == "price" and price_pos is None:
                    price_pos = pos
    return kinds, qty_pos, price_pos


def _is_header(kinds):
    """A header row names at least two kinds of columns, one of them a description or a quantity."""
    return len(kinds) >= 2 and bool(kinds & {"desc", "qty"})


def _value(token):
    """Numeric value of a printed number. '5.000' and '583,333' are read as decimals."""
    t = token.strip()
    if re.fullmatch(r"\d+[.,]\d{3}", t) and "." not in t[:-4] and "," not in t[:-4]:
        return float(t.replace(",", "."))
    return normalize_total(t)


def _product_ok(qty, price, amount):
    """True if qty x price is the amount, within a small rounding tolerance."""
    if qty is None or price is None or amount is None:
        return False
    return abs(qty * price - amount) <= max(TOLERANCE, 0.005 * abs(amount))


def _trailing_tokens(text):
    """Numbers at the end of a row (right to left, at most 4), as (start, end, text) in reading order."""
    tokens = []
    for m in _TOKEN.finditer(text):
        start, raw = m.start(), m.group(0)
        if " " in raw and start > 0 and text[start - 1].isalpha():
            cut = raw.index(" ") + 1
            start, raw = start + cut, raw[cut:]
        tokens.append((start, m.end(), raw))
    if not tokens or not _REST_OK.match(text[tokens[-1][1]:]):
        return []
    block = [tokens[-1]]
    for tok in reversed(tokens[:-1]):
        if len(block) >= 4:
            break
        if not _GAP_OK.match(text[tok[1]:block[0][0]]):
            break
        block.insert(0, tok)
    if len(block) >= 3 and block[-1][2].lstrip("0") in ("7", "10", "14", "20") and re.fullmatch(r"\d+", block[-1][2]):
        block = block[:-1]
    return block


def _split_variants(tokens):
    """The tokens as read, then versions where one '1 490,00' is split into '1' and '490,00'."""
    yield tokens
    for i, (s, e, raw) in enumerate(tokens):
        if " " in raw and _AMT_RE.fullmatch(raw):
            cut = raw.index(" ")
            yield tokens[:i] + [(s, s + cut, raw[:cut]), (s + cut + 1, e, raw[cut + 1:])] + tokens[i + 1:]


def _build_item(desc_text, block, price_first):
    """Make one item dict from a row text and its trailing numbers, or None if unclear."""
    tokens = list(block)
    amount = tokens[-1]
    if len(tokens) == 1 and not _AMT_RE.fullmatch(amount[2]):
        return None
    lead = _LEAD_QTY.match(desc_text)
    qty_text = price_text = None
    cut = tokens[0][0]
    strip_lead = False
    for variant in _split_variants(tokens):
        if len(variant) < 3:
            continue
        a, b = variant[-3], variant[-2]
        first, second = (b, a) if price_first else (a, b)
        if _product_ok(_value(first[2]), _value(second[2]), _value(variant[-1][2])):
            qty_text, price_text, cut, amount = first[2], second[2], a[0], variant[-1]
            break
    if qty_text is None and len(tokens) >= 2:
        p = tokens[-2]
        if lead and _product_ok(_value(lead.group(1)), _value(p[2]), _value(amount[2])):
            qty_text, price_text, cut, strip_lead = lead.group(1), p[2], p[0], True
    description = re.sub(r"\s+", " ", desc_text[:cut]).strip(" :-.*\u2022\u00b7")
    if strip_lead:
        description = re.sub(r"^\d[\d.,]*\s*[\u2022\u00b7*\-]?\s*", "", description)
    words = description.split(" ")
    if len(words) > 1 and words[-1].upper() in _UNIT_WORDS:
        description = " ".join(words[:-1])
    if not description or not re.search(r"[A-Za-z\u0600-\u06FF]", description):
        return None
    return {"description": description, "qty": qty_text, "unit_price": price_text, "amount": amount[2]}


def _read_items(texts):
    """Find the item table (header row, then rows until the totals) and read each row."""
    start = None
    price_first = False
    for i, text in enumerate(texts):
        kinds, qpos, ppos = _header_info(text)
        if _is_header(kinds):
            start = i
            j = i
            all_text = text
            while j + 1 < len(texts) and _is_header(_header_info(texts[j + 1])[0]):
                j += 1
                all_text += " " + texts[j]
            kinds, qpos, ppos = _header_info(all_text)
            price_first = qpos is not None and ppos is not None and ppos < qpos
            start = j + 1
            break
    if start is None:
        return []
    items = []
    pending_text = ""
    pending_block = None
    last_own = False
    extra = 0
    for text in texts[start:]:
        if _STOP_ROW.search(_norm(text)):
            break
        row = re.sub(r"\d{1,2}(?:[.,]\d+)?\s?%", "", text)
        block = _trailing_tokens(row)
        has_letters = bool(re.search(r"[A-Za-z\u0600-\u06FF]", row))
        decimal_last = bool(block) and bool(_AMT_RE.fullmatch(block[-1][2]))
        enough = decimal_last or (bool(block) and not has_letters and len(block) >= 2
                                  and any(_AMT_RE.fullmatch(t[2]) for t in block))
        if block and enough and has_letters:
            item = _build_item(row, block, price_first)
            if item:
                items.append(item)
                last_own, extra, pending_text, pending_block = True, 0, "", None
                continue
        if block and enough and not has_letters and len(block) >= 2:
            if pending_text:
                item = _build_item(pending_text + " " + row, _shift(block, len(pending_text) + 1), price_first)
                if item:
                    items.append(item)
                    last_own, extra, pending_text, pending_block = False, 0, "", None
                    continue
            pending_block = (row, block)
            continue
        if not has_letters:
            continue
        if pending_block:
            prow, pblock = pending_block
            item = _build_item(text + " " + prow, _shift(pblock, len(text) + 1), price_first)
            pending_block = None
            if item:
                items.append(item)
                last_own, extra = False, 0
                continue
        if items and last_own and extra < 2 and not _SKIP_CONTINUATION.search(_norm(text)) and len(text) <= 60 \
                and not re.search(r"\d{5}|\b(BD|RUE|AVENUE|CASABLANCA)\b", _norm(text)):
            items[-1]["description"] = (items[-1]["description"] + " " + text.strip())[:200]
            extra += 1
        else:
            pending_text = text.strip()
            last_own = False
    return items


def _shift(block, offset):
    """Move token positions by offset (used when a description is put in front of a numbers row)."""
    return [(s + offset, e + offset, t) for s, e, t in block]


# ------------------------------------------------------------------ public API

def _empty():
    return {"ht": None, "tva": None, "tva_rate": None, "ttc": None, "ice": None,
            "invoice_no": None, "phone": None, "items": []}


def _safe(fn, default, *args):
    """Run a reader; if it fails for any reason, give back the default."""
    try:
        return fn(*args)
    except Exception:
        return default


def extract_details(ocr_lines):
    """Read HT, TVA, TTC, TVA rate, ICE, invoice number, phone and items from OCR lines.

    ocr_lines: list of {"text", "confidence", "box"}. Returns a dict with the keys
    ht, tva, tva_rate, ttc, ice, invoice_no, phone (raw strings or None) and items
    (a list of {"description", "qty", "unit_price", "amount"}). Never raises.
    """
    result = _empty()
    try:
        texts = _clean_text(group_lines(ocr_lines))
    except Exception:
        return result
    if not texts:
        return result
    result.update(_safe(_read_amounts, {}, texts))
    result["ice"] = _safe(_read_ice, None, texts)
    result["invoice_no"] = _safe(_read_invoice_no, None, texts)
    result["phone"] = _safe(_read_phone, None, texts)
    result["items"] = _safe(_read_items, [], texts)
    return result


def _num(value):
    """Printed amount to float, or None."""
    if value is None or isinstance(value, bool):
        return None
    try:
        return normalize_total(value)
    except Exception:
        return None


def items_sum(items):
    """Sum of the item amounts that can be read, or None when there is none."""
    values = []
    for it in items or []:
        if isinstance(it, dict):
            v = _num(it.get("amount"))
            if v is not None:
                values.append(v)
    return round(sum(values), 2) if values else None


def check_details(details, total=None):
    """Return short warnings when the details disagree with each other. [] if fine or unknown."""
    warnings = []
    try:
        if not isinstance(details, dict):
            return warnings
        ht, tva, ttc = _num(details.get("ht")), _num(details.get("tva")), _num(details.get("ttc"))
        total_value = _num(total)
        ice = details.get("ice")
        if ice not in (None, "") and len(re.sub(r"\D", "", str(ice))) != 15:
            warnings.append("ICE should have 15 digits")
        if None not in (ht, tva, ttc) and abs(ht + tva - ttc) > TOLERANCE:
            warnings.append("HT + TVA differs from TTC")
        rate = _num(details.get("tva_rate"))
        if None not in (ht, tva, rate) and abs(ht * rate / 100 - tva) > TOLERANCE:
            warnings.append("TVA differs from HT x rate")
        if ttc is not None and total_value is not None and abs(ttc - total_value) > TOLERANCE:
            warnings.append("TTC differs from the total")
        s = items_sum(details.get("items"))
        targets = [v for v in (ht, ttc, total_value) if v is not None]
        if s is not None and targets and all(abs(s - v) > TOLERANCE for v in targets):
            warnings.append(f"Items add up to {s:.2f}, not HT or TTC")
    except Exception:
        return warnings
    return warnings
