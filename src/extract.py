"""Rule-based extraction of vendor, date and total from OCR output. Owned by ml-agent.

No machine learning here: only simple, readable rules ("baseline").
No Streamlit code. Pure Python (standard library only).

INPUT  : the list returned by src.ocr.run_ocr, one dict per text piece:
         {"text": str, "confidence": float, "box": [[x, y], x4 corners]}
OUTPUT : extract_fields(ocr_lines) -> {"vendor": str|None, "date": str|None, "total": str|None}
         Each value is the RAW text as printed (we do NOT clean it here;
         src/evaluate.py cleans both sides before comparing).

HOW IT WORKS (read before an interview)
---------------------------------------
Step 0  clean_items   : turn each OCR piece into a simple record with its
                        position (x0, y0, x1, y1) taken from the 4 corners.
Step 1  group_lines   : sort top to bottom, then glue pieces that sit on the
                        same row into one line of text ("reading order").
Step 2  three small finders, each with its own rules:
        extract_vendor : score the header lines and "NAME SARL" lines, keep the best one.
        extract_date   : regex patterns, prefer the one next to the word DATE.
        extract_total  : look for TOTAL-like words, then read the amount
                         on the same row or just below (uses box positions).
"""

import re
import unicodedata
from statistics import median

FIELDS = ("vendor", "date", "total")


# ============================================================ small utilities

def _strip_accents(text):
    """'Échéance' -> 'Echeance' (so we can match French words without accents)."""
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def _norm(text):
    """Upper case, no accents, dots removed, dashes become spaces.

    Removing dots turns "T.T.C." into "TTC", "H.T." into "HT", "S.A.R.L" into "SARL",
    so one simple word match covers all the ways a shop prints them.
    """
    t = _strip_accents(str(text)).upper().replace(".", "").replace("-", " ")
    return re.sub(r"\s+", " ", t).strip()


def _words(text):
    """Upper-case words (letters/digits) of a text, accents and dots removed."""
    return re.findall(r"[A-Z0-9]+", _norm(text))


# ====================================================== step 0 + 1: lines/rows

def clean_items(ocr_lines):
    """Turn raw OCR dicts into records {text, conf, x0, y0, x1, y1, h}.

    Bad entries (no text, no usable box) are skipped, so this never raises.
    """
    items = []
    for d in ocr_lines or []:
        try:
            text = str(d["text"]).strip()
            xs = [float(p[0]) for p in d["box"]]
            ys = [float(p[1]) for p in d["box"]]
            conf = float(d.get("confidence", 1.0))
        except (KeyError, TypeError, ValueError, IndexError, AttributeError):
            continue
        if not text or not xs or not ys:
            continue
        items.append({"text": text, "conf": conf,
                      "x0": min(xs), "x1": max(xs), "y0": min(ys), "y1": max(ys),
                      "h": max(max(ys) - min(ys), 1.0)})
    return items


def group_lines(ocr_lines, max_gap_ratio=None):
    """Sort pieces in reading order and group pieces on the same row into lines.

    - Sort by top y, then by x.
    - A piece joins the current line if its vertical centre is close to the line's
      centre (closer than half of the smaller text height).
    - max_gap_ratio (optional): do NOT glue two pieces if the empty space between
      them is larger than max_gap_ratio x text height (keeps a left logo and a
      right-hand address apart). None = glue everything on the same row.

    Returns a list of lines (top to bottom). Each line is a dict:
    {text, conf (mean), x0, y0, x1, y1, h, items}.
    """
    items = sorted(clean_items(ocr_lines), key=lambda i: (i["y0"], i["x0"]))
    rows = []  # each row: {"items": [...], "yc": running mean of y centres, "h": text height}
    for it in items:
        yc = (it["y0"] + it["y1"]) / 2
        row = rows[-1] if rows else None
        if row is not None:
            tol = 0.5 * min(it["h"], row["h"])
            same_row = abs(yc - row["yc"]) <= tol
            if same_row and max_gap_ratio is not None:
                gap = it["x0"] - max(i["x1"] for i in row["items"])
                same_row = gap <= max_gap_ratio * max(it["h"], row["h"])
            if same_row:
                row["items"].append(it)
                n = len(row["items"])
                row["yc"] = (row["yc"] * (n - 1) + yc) / n
                row["h"] = median(i["h"] for i in row["items"])
                continue
        rows.append({"items": [it], "yc": yc, "h": it["h"]})

    lines = []
    for row in rows:
        its = sorted(row["items"], key=lambda i: i["x0"])
        lines.append({
            "text": " ".join(i["text"] for i in its),
            "conf": sum(i["conf"] for i in its) / len(its),
            "x0": min(i["x0"] for i in its), "x1": max(i["x1"] for i in its),
            "y0": min(i["y0"] for i in its), "y1": max(i["y1"] for i in its),
            "h": row["h"], "items": its,
        })
    return lines


# ==================================================================== DATE

# Month names: a word counts as a month if it is the start (3+ letters) of a
# full English or French month name. So JAN, JANV, FEVR, SEPT, JUIL, AOUT all work,
# but MARCHE (market) does not.
_MONTH_NAMES = {
    1: ["JANUARY", "JANVIER"], 2: ["FEBRUARY", "FEVRIER"], 3: ["MARCH", "MARS"],
    4: ["APRIL", "AVRIL"], 5: ["MAY", "MAI"], 6: ["JUNE", "JUIN"],
    7: ["JULY", "JUILLET"], 8: ["AUGUST", "AOUT"], 9: ["SEPTEMBER", "SEPTEMBRE"],
    10: ["OCTOBER", "OCTOBRE"], 11: ["NOVEMBER", "NOVEMBRE"], 12: ["DECEMBER", "DECEMBRE"],
}

_SEP = r"[-/.]"
# Each pattern has lookarounds so we never cut a longer number in the middle.
_RE_YMD = re.compile(r"(?<!\d)(\d{4})\s*[-/.]\s*(\d{1,2})\s*[-/.]\s*(\d{1,2})(?![\d]|[-/.]\d)")
# Spaces around the separators are accepted only with a 4-digit year ("05 / 02 / 2018"),
# otherwise noise like "02 - 12/48" would look like a date.
_RE_DMY4 = re.compile(r"(?<!\d)(\d{1,2})\s*[-/.]\s*(\d{1,2})\s*[-/.]\s*(\d{4})(?![\d]|[-/.]\d)")
_RE_DMY2 = re.compile(r"(?<!\d)(\d{1,2})[-/.](\d{1,2})[-/.](\d{2})(?![\d]|[-/.]\d)")
_RE_D_MONTH_Y = re.compile(r"(?<!\d)(\d{1,2})(?:ST|ND|RD|TH|ER)?[\s\-/.,]*([A-Za-zÀ-ÿ]{3,9})\.?[\s\-/.,]*(\d{4}|\d{2})(?!\d)")
_RE_MONTH_D_Y = re.compile(r"(?<![A-Za-z])([A-Za-zÀ-ÿ]{3,9})\.?\s*(\d{1,2})\s*,\s*(\d{4})(?!\d)")


def _month_number(word):
    """'FEVR' -> 2, 'Sept' -> 9, 'MARCHE' -> None."""
    w = _strip_accents(word).upper()
    if len(w) < 3:
        return None
    for number, names in _MONTH_NAMES.items():
        if any(name.startswith(w) for name in names):
            return number
    return None


def _year_ok(year_text):
    """2-digit years are accepted; 4-digit years must be 1990-2099."""
    return len(year_text) == 2 or 1990 <= int(year_text) <= 2099


def _numeric_date_ok(a, b):
    """a/b are the first two numbers. Day-first is the default (Morocco).
    The date is also accepted month-first when the second number cannot be a month."""
    day_first = 1 <= a <= 31 and 1 <= b <= 12
    month_first = 1 <= a <= 12 and 13 <= b <= 31
    return day_first or month_first


def find_dates(text):
    """Return every date-like piece of `text` as a list of (raw_text, start_index).

    Patterns: dd/mm/yyyy, dd-mm-yy, dd.mm.yyyy, yyyy-mm-dd, "5 FEB 2018",
    "5 JANV 2022", "OCT 3, 2016". Times like 12:45 never match (no : in patterns).
    """
    found = []
    for m in _RE_YMD.finditer(text):
        if 1 <= int(m.group(2)) <= 12 and 1 <= int(m.group(3)) <= 31 and _year_ok(m.group(1)):
            found.append((m.group(0).strip(), m.start()))
    for pattern in (_RE_DMY4, _RE_DMY2):
        for m in pattern.finditer(text):
            if _numeric_date_ok(int(m.group(1)), int(m.group(2))) and _year_ok(m.group(3)):
                found.append((m.group(0).strip(), m.start()))
    for m in _RE_D_MONTH_Y.finditer(text):
        if 1 <= int(m.group(1)) <= 31 and _month_number(m.group(2)) and _year_ok(m.group(3)):
            found.append((m.group(0).strip(), m.start()))
    for m in _RE_MONTH_D_Y.finditer(text):
        if _month_number(m.group(1)) and 1 <= int(m.group(2)) <= 31 and _year_ok(m.group(3)):
            found.append((m.group(0).strip(), m.start()))
    return sorted(found, key=lambda f: f[1])


# Words that tell us the date is NOT the invoice date.
_NOT_INVOICE_DATE = {"ECHEANCE", "ECH", "VALIDITE", "LIVRAISON", "NAISSANCE", "EXPIRATION", "EXPIRE"}
# Phone-like lines can contain "05.22.60" which looks like a date.
_PHONE_WORDS = {"TEL", "GSM", "FAX", "TELEPHONE", "MOBILE", "PHONE"}


def extract_date(rows):
    """Pick the best date from grouped rows (see group_lines).

    Score of each candidate (highest wins, ties go to the earliest in reading order):
      +3  the word DATE is on the same row            ("Date: 15/09/2022")
      +2  the word DATE is on the row just above      (label above the value)
      -4  the row says echeance / validite / livraison (a due date, not the invoice date)
       +1 the year has 4 digits
    Rows about phone numbers are ignored.
    """
    best = None  # (score, -index, raw)
    index = 0
    for r, row in enumerate(rows):
        words = set(_words(row["text"]))
        if words & _PHONE_WORDS:
            continue
        above = set(_words(rows[r - 1]["text"])) if r > 0 else set()
        for raw, _ in find_dates(row["text"]):
            score = 0
            if "DATE" in words:
                score += 3
            elif "DATE" in above:
                score += 2
            if words & _NOT_INVOICE_DATE:
                score -= 4
            if re.search(r"\d{4}", raw):
                score += 1
            key = (score, -index)
            if best is None or key > best[0]:
                best = (key, raw)
            index += 1
    return best[1] if best else None


# ==================================================================== TOTAL
#
# PRIORITY ORDER (the first tier that has a candidate wins; inside a tier the
# largest amount wins):
#   tier 5  "NET A PAYER", "A PAYER", "TOTAL DUE", "NET TTC"   (what the client really pays)
#   tier 4  "TOTAL TTC", "TTC", "GRAND TOTAL"
#   tier 3  plain "TOTAL"
#   tier 2  "MONTANT", "AMOUNT"
#   tier 1  "SUBTOTAL" (last resort: a shop with no tax prints only a sub-total)
# A keyword is IGNORED when it also says: sub-total, HT (before tax), TVA/TAX amount,
# cash given / change (ESPECES, RENDU, MONNAIE, CASH, CHANGE), discount, quantity...
#
# Where is the amount? For each keyword piece of text we look, in this order:
#   a) inside the same piece ("TOTAL: 25.15")
#   b) on the same row, to the right ("TOTAL TTC ....... 16950,00")
#   c) just below, in the same column (header row, values on the next row)
#   d) just below, any column, if the next row has a lone amount

# An amount has 2 decimals; thousands may be separated by space, dot or comma.
# Some invoices print 3 decimals ("125 000.000"). We accept that ONLY when the thousands
# are separated by a space, because "1,234" or "125.000" alone could mean thousands.
_THREE_DEC = r"\d{1,3}(?: \d{3})+[.,]\d{3}"
_TWO_DEC = r"\d{1,3}(?:[ .,]\d{3})+[.,]\d{2}|\d+[.,]\d{2}"
_AMOUNT = re.compile(r"(?<![\d.,])(?:" + _THREE_DEC + "|" + _TWO_DEC + r")(?!\d)")
_ONLY_AMOUNT = re.compile(r"^[^\d]{0,4}(" + _THREE_DEC + "|" + _TWO_DEC + r"|\d{1,7})[^\d%]{0,4}$")

_EXCLUDE = re.compile(
    r"\b(SOUS|HT|TVA|BRUT|CASH|ESPECES?|RENDU|MONNAIE|CHANGE|REMISE|DISCOUNT|QTY|QUANTITE|"
    r"ARTICLES?|ITEMS?|EXCL\w*|SOMME|ARRETEE|TRANSPORT|TIMBRE)\b|SUBTOTAL")
_TAX_WORDS = re.compile(r"\b(GST|SST|TAX|TAXE)\b")
_TAX_OK = re.compile(r"\b(INC\w*|TTC)\b")   # "Incl", "Including", and the OCR slip "Inc1"
_SUBTOTAL = re.compile(r"\bSUB ?TOTAL\b|\bSUBTOTAL\b")


def _keyword_tier(text):
    """How good a 'total' keyword is this text? 0 = not a total keyword (or excluded)."""
    t = _norm(text)
    if _EXCLUDE.search(t):
        return 0
    if _SUBTOTAL.search(t):
        return 1                           # last resort, only if nothing better exists
    if _TAX_WORDS.search(t) and not _TAX_OK.search(t):
        return 0
    if re.search(r"\bPAYER\b|\bNET TTC\b|\bTOTAL DUE\b|\bAMOUNT DUE\b", t):
        return 5
    if re.search(r"\bTTC\b|\bGRAND TOTAL\b", t):
        return 4
    if re.search(r"\bTOTAL\b", t):
        return 3
    if re.search(r"\bMONTANT\b|\bAMOUNT\b", t):
        return 2
    return 0


def parse_amount(raw):
    """'23 000,00' -> 23000.0 ; '12.50' -> 12.5 ; '500' -> 500.0 ; None if not a number."""
    s = re.sub(r"[^\d.,]", "", str(raw))
    if not s:
        return None
    m = re.search(r"[.,](\d{2})$", s)       # two decimals at the end
    if not m and re.search(_THREE_DEC, str(raw)):
        m = re.search(r"[.,](\d{3})$", s)   # "125 000.000": three decimals
    if m:
        int_part, dec = s[:m.start()], m.group(1)
    else:
        int_part, dec = s, "00"
    int_part = re.sub(r"[.,]", "", int_part)
    if not int_part:
        return None
    return float(f"{int_part}.{dec}")


def find_amounts(text):
    """All amounts with decimals in a text, as raw strings (printed form)."""
    return [m.group(0) for m in _AMOUNT.finditer(text)]


def _overlap_ratio(a0, a1, b0, b1):
    """Horizontal overlap divided by the narrower of the two ranges (0..1)."""
    inter = min(a1, b1) - max(a0, b0)
    return max(inter, 0.0) / max(min(a1 - a0, b1 - b0), 1.0)


def _amount_for_keyword(kw, items, allow_integer):
    """Find the amount that goes with the keyword piece `kw`. Returns raw text or None."""
    # a) amount inside the keyword piece itself
    # (not when the text has a "%": "Total GST @ 6%: 1.42" holds the TAX amount)
    inside = [] if "%" in kw["text"] else find_amounts(kw["text"])
    if inside:
        return inside[0]

    others = [i for i in items if i is not kw]
    kw_yc = (kw["y0"] + kw["y1"]) / 2

    def same_row(i):
        return abs((i["y0"] + i["y1"]) / 2 - kw_yc) <= 0.6 * max(i["h"], kw["h"])

    # b) same row, to the right (nearest first)
    right = sorted((i for i in others if same_row(i) and i["x0"] >= kw["x0"] + 0.5 * (kw["x1"] - kw["x0"])),
                   key=lambda i: i["x0"])
    for i in right:
        amounts = find_amounts(i["text"])
        if amounts:
            return amounts[-1]
    if allow_integer:
        for i in right:
            m = _ONLY_AMOUNT.match(i["text"])
            if m and "%" not in i["text"]:
                return m.group(1)

    # c) below, same column (nearest first), at most 4 text heights away
    below = [i for i in others
             if (i["y0"] + i["y1"]) / 2 > kw_yc + 0.6 * kw["h"]
             and (i["y0"] + i["y1"]) / 2 - kw_yc <= 4 * max(kw["h"], i["h"]) + 20]
    below.sort(key=lambda i: i["y0"])
    column = [i for i in below if _overlap_ratio(kw["x0"], kw["x1"], i["x0"], i["x1"]) >= 0.3]
    for i in column:
        amounts = find_amounts(i["text"])
        if amounts:
            return amounts[0]
    if allow_integer:
        for i in column:
            m = _ONLY_AMOUNT.match(i["text"])
            if m and "%" not in i["text"]:
                return m.group(1)

    # d) next row only, any column, lone amounts only
    near = [i for i in below if (i["y0"] + i["y1"]) / 2 - kw_yc <= 2.5 * kw["h"]
            and find_amounts(i["text"]) and _ONLY_AMOUNT.match(i["text"])]
    if near:
        return max(near, key=lambda i: i["x1"])["text"].strip()
    return None


def extract_total(items):
    """Pick the final amount to pay from cleaned items (see clean_items)."""
    best = None  # ((tier, value), raw)
    for kw in items:
        tier = _keyword_tier(kw["text"])
        if tier == 0:
            continue
        raw = _amount_for_keyword(kw, items, allow_integer=tier >= 4)
        value = parse_amount(raw) if raw else None
        if value is None or value <= 0 or value > 10_000_000:
            continue
        key = (tier, value)
        if best is None or key > best[0]:
            best = (key, raw)
    return best[1] if best else None


# =================================================================== VENDOR

# Lines made only of these (or containing them) are not a shop name.
_SKIP_WORDS = {
    # contact / legal ids
    "TEL", "TELEPHONE", "GSM", "FAX", "MOBILE", "PHONE", "ICE", "IF", "RC", "RCS", "PATENTE",
    "CNSS", "TP", "IDENTIFIANT", "REG", "GST", "SST",
    # address words (French + a few Malay ones for SROIE)
    "RUE", "AV", "AVE", "AVENUE", "BD", "BLVD", "BOULEVARD", "LOT", "IMM", "IMMEUBLE", "ROUTE",
    "RTE", "QUARTIER", "HAY", "RES", "RESIDENCE", "ANGLE", "ETAGE", "APPT",
    "JALAN", "TAMAN", "LORONG", "KAWASAN", "BANDAR",
    # generic receipt words
    "TICKET", "FACTURE", "BON", "CAISSE", "BIENVENUE", "MERCI", "RECU", "RECEIPT", "INVOICE",
    "DEVIS", "DATE", "CLIENT", "EMETTEUR", "DESIGNATION", "DESCRIPTION", "TOTAL", "QTE",
    "ARRETEE", "DUPLICATA", "COPIE", "ORIGINAL", "WELCOME", "THANK", "TAX", "CASHIER",
    # words that address the customer or name a department: slogans and admin lines
    "VOTRE", "VOS", "NOTRE", "NOS", "DIRECTION", "VISITEZ",
}
_CITY_WORDS = {"MAROC", "MOROCCO", "CASABLANCA", "CASA", "RABAT", "MARRAKECH", "TANGER", "FES",
               "AGADIR", "MEKNES", "OUJDA", "KENITRA", "TETOUAN", "ROYAUME", "DU"}
# Words that often appear in a company name: small bonus.
_COMPANY_WORDS = {"SDN", "BHD", "SARL", "SA", "STE", "SOCIETE", "RESTAURANT", "CAFE", "PHARMACIE",
                  "MARKET", "SUPERMARCHE", "BOUTIQUE", "TRADING", "ENTERPRISE", "MART", "SB",
                  "COMPANY", "CO", "LTD", "STATIONERY", "BAKERIES", "HARDWARE", "RESTORAN"}
# A second line holding only these continues the name on the line above ("SDN" / "BHD").
_SUFFIX_ONLY = {"SDN", "BHD", "SB", "SARL", "SA", "LTD", "CO", "M", "AU", "CAPITAL"}


# A legal form closes a French / Moroccan company name: "ACME SARL", "ACME S.A".
# "SA" must be in capitals so that the French word "sa" (his/her) is not matched.
_LEGAL_FORM = re.compile(
    r"(?<![A-Za-z])(?:(?i:S\s?\.?\s?A\s?\.?\s?R\s?\.?\s?L)\.?(?:\s?A\.?U(?![A-Za-z])\.?)?|S\.\s?A\.?|SA|SNC)"
    r"(?![A-Za-z])")

# Mail providers: their domain is not the shop's name.
_PUBLIC_DOMAINS = {"GMAIL", "HOTMAIL", "YAHOO", "OUTLOOK", "LIVE", "MENARA", "ORANGE", "WANADOO", "FREE"}
_DOMAIN = re.compile(r"(?:www\.|@)\s*([a-z0-9-]{3,})\.(?:co\.)?[a-z]{2,4}", re.IGNORECASE)


def _key(text):
    """Only the letters and digits: "Acme-Trading" and "ACMETRADING" become equal."""
    return "".join(_words(text))


def _core_key(text):
    """_key of the name without its legal form ("ACME S.A.R.L" -> "ACME")."""
    return _key(_LEGAL_FORM.sub(" ", text))


def _cut_after_legal_form(text):
    """"ACME SARL - Zone Industrielle..." -> "ACME SARL".

    What follows a legal form is an address, the capital, or another company (the client).
    Nothing is cut if there is no real name before the legal form.
    """
    m = _LEGAL_FORM.search(text)
    if m and sum(c.isalpha() for c in text[:m.start()]) >= 3:
        return text[:m.end()].strip()
    return text


def _site_names(lines):
    """Names found in websites and e-mail domains: "info@acme.ma" -> "ACME"."""
    names = set()
    for ln in lines:
        for label in _DOMAIN.findall(ln["text"]):
            name = _key(label)
            if len(name) >= 4 and name not in _PUBLIC_DOMAINS:
                names.add(name)
    return names


def is_vendor_candidate(text):
    """True if a line of text could be a shop name (not a date, phone, address, id...)."""
    t = _norm(text)
    compact = t.replace(" ", "")
    letters = sum(c.isalpha() for c in compact)
    digits = sum(c.isdigit() for c in compact)
    if letters < 3 or letters / max(len(compact), 1) < 0.6:
        return False
    if digits >= 6:                                   # phone, ICE, RC numbers
        return False
    if re.search(r"\b\d{5}\b", t):                    # postcode -> address line
        return False
    if len(t.split()) > 6:                            # a sentence, not a shop name
        return False
    if "@" in t or "WWW" in t or re.search(r"\.(COM|MA|FR)\b", str(text).upper()):
        return False
    if find_dates(text):
        return False
    if re.search(r"\bN\s*[^\w\s]?\s*\d", t):          # "N 65", "N°65"
        return False
    words = _words(text)
    if ("C", "EST") in zip(words, words[1:]):         # slogan: "C'est ..."
        return False
    if set(words) & _SKIP_WORDS:
        return False
    if words and set(words) <= _CITY_WORDS:
        return False
    return True


def _vendor_candidates(lines):
    """List (rank, line, name) for everything that could be the shop name.

    The first 10 lines (the header of the receipt), plus any "NAME SARL / NAME SA" line
    further down: the legal footer often repeats the company name.
    """
    found = []
    for rank, ln in enumerate(lines):
        name = _cut_after_legal_form(ln["text"])
        has_legal = bool(_LEGAL_FORM.search(name)) and len(_core_key(name)) >= 3
        if (rank < 10 or has_legal) and is_vendor_candidate(name):
            found.append((rank, ln, name))
    return found


def _vendor_score(rank, ln, name, max_h, lines, sites):
    """Score of one candidate (higher is better). Each line below is one clue."""
    compact = re.sub(r"\s", "", name)
    letters = sum(c.isalpha() for c in compact)
    upper = sum(c.isupper() for c in compact)
    core = _core_key(name)
    score = (3 * max(0.0, 1 - rank / 10)                      # near the top
             + 2 * letters / max(len(compact), 1)             # mostly letters
             + 1 * ln["conf"]                                 # OCR is sure
             + 1 * min(ln["h"] / max_h, 1.0))                 # printed big
    if set(_words(name)) & _COMPANY_WORDS:
        score += 1.5                                          # SARL, STE, RESTAURANT ...
    if _LEGAL_FORM.search(name) and len(core) >= 3:
        score += 1                                            # "NAME SARL" is a full legal name
    if letters and upper / letters >= 0.8:
        score += 0.5
    if any(len(core) >= 4 and (site in core or core in site) for site in sites):
        score += 2                                            # same as the website name
    # printed again elsewhere (logo + footer). Short words repeat by chance, so 6+ letters.
    if len(core) >= 6 and sum(core in _key(other["text"]) for other in lines) >= 2:
        score += 0.5
    return score


def _add_long_name(name, ln, lines):
    """A big short logo with "Societe ..." written small under it: keep both.

    "ABC" (big) + "Societe Atlas de Boissons" (small, same column) -> one name.
    """
    for other in lines:
        for logo, long_name in ((ln, other), (other, ln)):
            if (long_name["text"].upper().startswith(("SOCIETE ", "SOCIÉTÉ "))
                    and is_vendor_candidate(long_name["text"])    # short, not a sentence
                    and len(logo["text"].split()) == 1
                    and logo["h"] >= 2 * long_name["h"]
                    and 0 <= long_name["y0"] - logo["y0"] <= 1.5 * logo["h"]
                    and _overlap_ratio(logo["x0"], logo["x1"], long_name["x0"], long_name["x1"]) >= 0.5
                    and name in (logo["text"], long_name["text"])):
                return logo["text"] + " " + long_name["text"]
    return name


def _best_spelling(name, lines, sites):
    """Repair the chosen name with other text of the same receipt."""
    # the same letters printed with more separators ("ACMEFOODS" -> "ACME-FOODS")
    for ln in lines:
        other = ln["text"].strip()
        if _key(other) == _key(name) and len(_words(other)) > len(_words(name)):
            name = other
    # one letter misread in a big logo: the website (small, clean print) has the right one.
    # Only for long names (8+ letters) where exactly one letter differs.
    core = _core_key(name)
    for site in sites:
        if len(core) >= 8 and len(site) == len(core) and sum(a != b for a, b in zip(core, site)) == 1:
            wrong, right = next((a, b) for a, b in zip(core, site) if a != b)
            position = next(i for i, (a, b) in enumerate(zip(core, site)) if a != b)
            chars = list(name)
            alnum = [i for i, c in enumerate(chars) if c.isalnum()]
            if position < len(alnum) and _key(chars[alnum[position]]) == wrong:
                chars[alnum[position]] = right if chars[alnum[position]].isupper() else right.lower()
                name = "".join(chars)
    return name


def _drop_stray_letters(name):
    """"B ACME" -> "ACME": a lone letter at an edge is usually a piece of the logo drawing.

    "S A" (a spaced legal form) is kept, because its neighbour is also a single letter.
    """
    parts = name.split()
    if len(parts) > 1 and len(parts[0]) == 1 and parts[0].isalpha() and len(parts[1]) >= 3:
        parts = parts[1:]
    if len(parts) > 1 and len(parts[-1]) == 1 and parts[-1].isalpha() and len(parts[-2]) >= 3:
        parts = parts[:-1]
    return " ".join(parts)


def extract_vendor(lines):
    """Pick the shop name from grouped lines (see group_lines).

    Candidates come from _vendor_candidates, the best one by _vendor_score wins (ties go to
    the first). Then the name is completed (suffix line, long "Societe ..." line) and cleaned.
    """
    sites = _site_names(lines)
    candidates = _vendor_candidates(lines)
    if not candidates:
        return None
    # size is compared inside the header (footer lines only count if there is no header)
    max_h = max([ln["h"] for rank, ln, _ in candidates if rank < 10] or [c[1]["h"] for c in candidates])
    _, rank, ln, text = max(
        ((_vendor_score(r, l, n, max_h, lines, sites), r, l, n) for r, l, n in candidates),
        key=lambda c: c[0])
    # A line that is only the end of a name ("CO. (M) SDN BHD", "SDN BHD") is joined to
    # the line above it when that line is also a valid candidate.
    if set(_words(text)) <= _SUFFIX_ONLY and rank > 0 and is_vendor_candidate(lines[rank - 1]["text"]):
        text = lines[rank - 1]["text"] + " " + text
    if rank + 1 < len(lines):
        nxt = _words(lines[rank + 1]["text"])
        if nxt and set(nxt) <= _SUFFIX_ONLY and not (set(_words(text)) & {"SDN", "BHD", "SARL"}):
            text = text + " " + lines[rank + 1]["text"]
    text = _add_long_name(text, ln, lines)
    text = _best_spelling(text, lines, sites)
    return _drop_stray_letters(text.strip())


# ================================================================== CURRENCY

# Each currency is a list of whole-token spellings. Letters need a non-letter on both
# sides ("MAD" is not inside "MADAME", "DH" is not inside "ADHESIF"); digits next to
# them are fine ("100DH"). Symbols ($, euro sign) need no boundary.
_NOT_LETTER_BEFORE = r"(?<![A-Z\u0600-\u06FF])"
_NOT_LETTER_AFTER = r"(?![A-Z\u0600-\u06FF])"
_MAD_WORDS = r"MAD|DHS?|DHM|\u062f\.\s?\u0645|\u062f\u0631\u0647\u0645|\u062f\u0631\u0627\u0647\u0645"
_CURRENCY_RES = {
    "MAD": re.compile(_NOT_LETTER_BEFORE + "(?:" + _MAD_WORDS + ")" + _NOT_LETTER_AFTER),
    "USD": re.compile(r"US\$|\$|" + _NOT_LETTER_BEFORE + "(?:USD|DOLLARS?)" + _NOT_LETTER_AFTER),
    "EUR": re.compile("\u20ac|" + _NOT_LETTER_BEFORE + "(?:EUR|EUROS?)" + _NOT_LETTER_AFTER),
}
_TOTAL_ROW_WORDS = {"TOTAL", "NET", "TTC", "MONTANT"}


def extract_currency(ocr_lines):
    """Guess the currency of a receipt: "MAD", "EUR", "USD" or None.

    Every match of a currency spelling scores points for that currency:
      +3  the match is on a row that holds the total (the word TOTAL, NET, TTC or
          MONTANT, or the amount that extract_fields picks as the total)
      +1  the match is on any other row
    The currency with the strictly highest score wins. No match, or a tie, gives None.
    Pure function, never raises on odd input.
    """
    try:
        rows = group_lines(ocr_lines)
        total = extract_fields(ocr_lines).get("total")
        scores = {name: 0 for name in _CURRENCY_RES}
        for row in rows:
            text = _strip_accents(row["text"]).upper()
            on_total = bool(set(_words(text)) & _TOTAL_ROW_WORDS) or bool(total and total in row["text"])
            for name, pattern in _CURRENCY_RES.items():
                scores[name] += len(pattern.findall(text)) * (3 if on_total else 1)
    except Exception:
        return None
    best = max(scores.values())
    winners = [name for name, score in scores.items() if score == best]
    return winners[0] if best > 0 and len(winners) == 1 else None


# ===================================================================== MAIN

def extract_fields(ocr_lines):
    """Extract vendor, date and total from the OCR lines of one receipt.

    Returns {"vendor": str|None, "date": str|None, "total": str|None}.
    Values are raw strings as printed. Never raises on empty input.
    """
    items = clean_items(ocr_lines)
    if not items:
        return {f: None for f in FIELDS}
    rows = group_lines(ocr_lines)                       # full rows, for the date
    name_lines = group_lines(ocr_lines, max_gap_ratio=2.0)  # keeps logo and address apart
    return {
        "vendor": extract_vendor(name_lines),
        "date": extract_date(rows),
        "total": extract_total(items),
    }
