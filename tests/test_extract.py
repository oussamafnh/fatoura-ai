"""Tests for src/extract.py. All receipts here are made up (no real receipt content)."""
from src.extract import (extract_currency, extract_date, extract_fields, extract_total, extract_vendor,
                         find_amounts, find_dates, group_lines, clean_items,
                         is_vendor_candidate, parse_amount)


def piece(text, x, y, w=None, h=20, conf=0.99):
    """One fake OCR piece: top-left corner (x, y), width w, height h."""
    w = w if w is not None else 12 * len(text)
    return {"text": text, "confidence": conf,
            "box": [[x, y], [x + w, y], [x + w, y + h], [x, y + h]]}


def fields(pieces):
    return extract_fields(pieces)


# ---- helpers
def test_empty_input_never_raises():
    assert extract_fields([]) == {"vendor": None, "date": None, "total": None}
    assert extract_fields(None) == {"vendor": None, "date": None, "total": None}
    assert extract_fields([{"text": "x"}, {"box": 3}]) == {"vendor": None, "date": None, "total": None}


def test_group_lines_sorts_and_joins_same_row():
    lines = group_lines([piece("B", 200, 102), piece("LOWER", 10, 200), piece("A", 10, 100)])
    assert [l["text"] for l in lines] == ["A B", "LOWER"]


def test_find_dates_formats():
    assert find_dates("le 05/02/2018 a 12:45")[0][0] == "05/02/2018"
    assert find_dates("05-02-18")[0][0] == "05-02-18"
    assert find_dates("05.02.2018")[0][0] == "05.02.2018"
    assert find_dates("2018-02-05")[0][0] == "2018-02-05"
    assert find_dates("5 FEB 2018")[0][0] == "5 FEB 2018"
    assert find_dates("12 JANV 2022")[0][0] == "12 JANV 2022"
    assert find_dates("3 Aout 2021")[0][0] == "3 Aout 2021"
    assert find_dates("OCT 3, 2016")[0][0] == "OCT 3, 2016"


def test_find_dates_ignores_time_and_phone_like_noise():
    assert find_dates("12:45") == []
    assert find_dates("12:45:30") == []
    assert find_dates("05.22.60.27.55") == []
    assert find_dates("32/13/2020") == []


def test_amounts_and_parse():
    assert find_amounts("TOTAL 1 234,50 DH") == ["1 234,50"]
    assert find_amounts("RM12.00") == ["12.00"]
    assert parse_amount("23 000,00") == 23000.0
    assert parse_amount("1.234,50") == 1234.5
    assert parse_amount("500") == 500.0
    assert parse_amount("abc") is None


def test_vendor_candidate_filters():
    assert is_vendor_candidate("SUPERETTE ATLAS")
    for bad in ["12/03/2023", "TEL: 05 22 33 44 55", "25 RUE DES ECOLES", "TICKET DE CAISSE",
                "ICE: 001234567000012", "BIENVENUE", "20300 CASABLANCA", "12345", "www.shop.ma"]:
        assert not is_vendor_candidate(bad), bad


# ---- vendor
def test_vendor_first_real_line_and_skips_generic():
    p = [piece("BIENVENUE", 100, 10), piece("SUPERETTE ATLAS", 80, 40, h=30),
         piece("12 RUE DES FLEURS", 80, 80), piece("TEL: 0522000000", 80, 110),
         piece("TOTAL 10,00", 80, 200)]
    assert fields(p)["vendor"] == "SUPERETTE ATLAS"


def test_vendor_joins_suffix_line():
    p = [piece("DELTA TRADING", 50, 10), piece("SDN BHD", 50, 40)]
    assert fields(p)["vendor"] == "DELTA TRADING SDN BHD"


def test_vendor_arabic_only_line_ignored():
    p = [piece("متجر الأمل", 50, 10), piece("EPICERIE LAMINE", 50, 50)]
    assert fields(p)["vendor"] == "EPICERIE LAMINE"


def test_vendor_none_when_only_junk():
    assert fields([piece("12/03/2023", 10, 10), piece("TEL 0522000000", 10, 40)])["vendor"] is None


# ---- date
def test_date_prefers_word_date_and_skips_due_date():
    p = [piece("Echeance : 31/12/2023", 10, 10), piece("Date : 15/12/2023", 10, 50),
         piece("Merci 01/01/2020", 10, 90)]
    assert fields(p)["date"] == "15/12/2023"


def test_date_label_above_value():
    p = [piece("Date", 500, 10), piece("N facture", 100, 10), piece("20/03/2023", 500, 60)]
    assert fields(p)["date"] == "20/03/2023"


def test_date_time_ignored_and_missing_is_none():
    assert fields([piece("Heure 12:45", 10, 10)])["date"] is None
    assert fields([piece("05 FEB 2018 12:45", 10, 10)])["date"] == "05 FEB 2018"


def test_date_phone_line_ignored():
    assert fields([piece("TEL 05.22.60", 10, 10), piece("GSM 06-12-2020", 10, 40)])["date"] is None


# ---- total
def test_total_comma_decimal_same_line():
    p = [piece("TOTAL", 10, 300), piece("45,50 DH", 300, 302)]
    assert fields(p)["total"] == "45,50"


def test_total_ttc_beats_subtotal_and_ht():
    p = [piece("Total HT", 10, 300), piece("100,00", 400, 300),
         piece("TVA 20%", 10, 330), piece("20,00", 400, 330),
         piece("Total TTC", 10, 360), piece("120,00", 400, 360)]
    assert fields(p)["total"] == "120,00"


def test_total_net_a_payer_beats_total_ttc():
    p = [piece("TOTAL TTC", 10, 300), piece("120,00", 400, 300),
         piece("NET A PAYER", 10, 340), piece("110,00", 400, 340)]   # after a discount
    assert fields(p)["total"] == "110,00"


def test_total_ignores_cash_and_change():
    p = [piece("TOTAL", 10, 300), piece("37,00", 400, 300),
         piece("ESPECES", 10, 340), piece("50,00", 400, 340),
         piece("RENDU", 10, 380), piece("13,00", 400, 380)]
    assert fields(p)["total"] == "37,00"


def test_total_subtotal_ignored_when_total_exists():
    p = [piece("SOUS-TOTAL", 10, 300), piece("39.00", 400, 300),
         piece("TOTAL", 10, 340), piece("32.40", 400, 340)]
    assert fields(p)["total"] == "32.40"


def test_total_value_on_next_line_same_column():
    # header row with values below (typical invoice)
    p = [piece("Total HT", 100, 500, w=100), piece("Total TVA", 300, 500, w=100),
         piece("Total TTC", 500, 500, w=100),
         piece("100,00", 110, 540, w=80), piece("20,00", 310, 540, w=80),
         piece("1 200,00", 505, 540, w=90)]
    assert fields(p)["total"] == "1 200,00"


def test_total_value_on_next_line_right_aligned():
    p = [piece("TOTAL A PAYER", 10, 300), piece("89,90", 400, 330, w=60)]
    assert fields(p)["total"] == "89,90"


def test_total_integer_allowed_for_ttc():
    p = [piece("Total TTC", 10, 300), piece("500", 400, 300)]
    assert fields(p)["total"] == "500"


def test_total_currency_prefix_and_tax_amount_line():
    p = [piece("Total Incl. GST @ 6% : 1.42", 10, 250), piece("TOTAL RM", 10, 300), piece("RM 23.50", 300, 300)]
    assert fields(p)["total"] == "23.50"


def test_total_missing_is_none():
    assert fields([piece("MERCI DE VOTRE VISITE", 10, 10)])["total"] is None


def test_total_words_line_without_number_does_not_crash():
    p = [piece("VINGT MILLE DHS/TTC.", 10, 300), piece("Autre texte", 500, 340)]
    assert extract_total(clean_items(p)) is None


# ---- full receipt
def test_full_synthetic_french_receipt():
    p = [piece("SUPERMARCHE AL AMAL", 60, 20, h=36), piece("45 BD DES ROSES CASABLANCA", 60, 70),
         piece("TEL: 0522123456", 60, 100), piece("DATE: 12/04/2023 10:30", 60, 150),
         piece("LAIT", 60, 200), piece("8,50", 400, 200),
         piece("SOUS TOTAL", 60, 300), piece("25,00", 400, 300),
         piece("TOTAL TTC", 60, 340), piece("20,00 DH", 400, 340),
         piece("ESPECES", 60, 380), piece("50,00", 400, 380),
         piece("MONNAIE", 60, 420), piece("30,00", 400, 420)]
    assert fields(p) == {"vendor": "SUPERMARCHE AL AMAL", "date": "12/04/2023", "total": "20,00"}


# ---- totals with 3 decimals
def test_three_decimals_with_space_thousands():
    assert find_amounts("TOTAL 210 000.000") == ["210 000.000"]
    assert parse_amount("210 000.000") == 210000.0
    assert parse_amount("210.000") == 210000.0          # no space: still thousands
    p = [piece("P.U T.T.C", 300, 100), piece("70 000.00", 300, 140),
         piece("TOTAL T.T.C", 10, 300), piece("210 000.000", 300, 300)]
    assert fields(p)["total"] == "210 000.000"


# ---- vendor: names and legal forms
def test_vendor_cut_after_legal_form():
    p = [piece("ZED BOIS S.A.R.L - Zone Nord", 50, 10)]
    assert fields(p)["vendor"] == "ZED BOIS S.A.R.L"


def test_vendor_legal_name_beats_piece_of_logo():
    p = [piece("ZED", 50, 10, h=40), piece("Facture", 600, 80),
         piece("ZED PLAST SARL STE OMEGA", 50, 200)]
    assert fields(p)["vendor"] == "ZED PLAST SARL"


def test_vendor_taken_from_legal_footer():
    p = [piece("FACTURE", 50, 10)] + [piece("12/03/2023", 50, 40 + 30 * i) for i in range(12)]
    p.append(piece("NOVA TEXTILE SARL au capital", 50, 900))
    assert fields(p)["vendor"] == "NOVA TEXTILE SARL"


def test_vendor_skips_department_and_slogan_lines():
    p = [piece("Votre Direction Regionale", 50, 10), piece("C'est neuf, c'est mieux", 50, 40),
         piece("KAPPA ENERGIE", 50, 70)]
    assert fields(p)["vendor"] == "KAPPA ENERGIE"


def test_vendor_drops_stray_logo_letter():
    p = [piece("B ORIONEX", 50, 10, h=60), piece("S.A.R.L", 300, 90)]
    assert fields(p)["vendor"] == "ORIONEX S.A.R.L"


def test_vendor_long_name_under_logo():
    p = [piece("ZORA", 100, 10, w=300, h=100),
         piece("Societe de Boissons Atlas", 120, 115, w=280, h=24)]
    assert fields(p)["vendor"] == "ZORA Societe de Boissons Atlas"


# ---- vendor: help from the website and repeated text
def test_vendor_one_misread_letter_fixed_with_website():
    p = [piece("CALAXY MEUBLES", 50, 10, h=60), piece("www.galaxymeubles.com", 50, 900)]
    assert fields(p)["vendor"] == "GALAXY MEUBLES"


def test_vendor_website_name_beats_slogan():
    p = [piece("L'ART DU PAIN", 50, 10), piece("FOURNIL", 50, 40), piece("www.fournil.ma", 50, 900)]
    assert fields(p)["vendor"] == "FOURNIL"


def test_vendor_public_mail_domain_is_not_a_name():
    p = [piece("EPICERIE NOUR", 50, 10), piece("GMAIL", 50, 40), piece("nour@gmail.com", 50, 900)]
    assert fields(p)["vendor"] == "EPICERIE NOUR"


def test_vendor_repeated_name_and_spelled_out_form():
    p = [piece("zoom", 900, 10, h=60), piece("zedoil", 50, 90, h=64),
         piece("ZED-Oil", 50, 900), piece("ZED-Oil", 50, 940)]
    assert fields(p)["vendor"] == "ZED-Oil"


# ---- currency
def rows(*texts):
    return [piece(t, 30, 40 + 60 * i) for i, t in enumerate(texts)]


def test_currency_mad_spellings():
    assert extract_currency(rows("SHOP", "TOTAL 123,50 MAD")) == "MAD"
    assert extract_currency(rows("SHOP", "TOTAL 123,50 DH")) == "MAD"
    assert extract_currency(rows("SHOP", "TOTAL 123,50 DHS")) == "MAD"
    assert extract_currency(rows("SHOP", "TOTAL 123,50DH")) == "MAD"
    assert extract_currency(rows("SHOP", "المجموع 123,50 \u062f\u0631\u0647\u0645")) == "MAD"


def test_currency_usd_and_eur():
    assert extract_currency(rows("SHOP", "TOTAL $ 12.50")) == "USD"
    assert extract_currency(rows("SHOP", "TOTAL 12.50 USD")) == "USD"
    assert extract_currency(rows("SHOP", "TOTAL 12.50 \u20ac")) == "EUR"
    assert extract_currency(rows("SHOP", "TOTAL 12.50 EUR")) == "EUR"


def test_currency_none_and_tie():
    assert extract_currency(rows("SHOP", "TOTAL 12.50")) is None
    assert extract_currency(rows("A $", "B EUR")) is None


def test_currency_whole_tokens_only():
    assert extract_currency(rows("MADAME DUPONT", "MADE IN CHINA", "ADHESIF 5.00")) is None


def test_currency_total_line_beats_stray_symbol():
    lines = rows("PRIX $ 3.00", "PRIX $ 4.00", "TOTAL 7.00 MAD")
    assert extract_currency(lines) == "MAD"


def test_currency_odd_input_never_raises():
    assert extract_currency([]) is None
    assert extract_currency(None) is None
    assert extract_currency([{"text": ""}, {"box": 3}, {"text": None}]) is None
