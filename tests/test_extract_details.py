"""Tests for src/extract_details.py. All receipts here are made up (no real receipt content)."""
from src.extract_details import check_details, extract_details


def make(rows):
    """Fake OCR pieces: each row is a string, or a list of strings placed left to right."""
    pieces = []
    for r, row in enumerate(rows):
        parts = [row] if isinstance(row, str) else row
        x = 10
        for text in parts:
            w = 12 * len(text)
            y = 20 + r * 40
            pieces.append({"text": text, "confidence": 0.99,
                           "box": [[x, y], [x + w, y], [x + w, y + 20], [x, y + 20]]})
            x += w + 20
    return pieces


def test_ht_tva_ttc_with_rate():
    d = extract_details(make(["Total HT 1 000,00", "TVA 20% 200,00", "Total TTC 1 200,00"]))
    assert (d["ht"], d["tva"], d["tva_rate"], d["ttc"]) == ("1 000,00", "200,00", "20", "1 200,00")
    assert check_details(d) == []


def test_dotted_labels_and_net_a_payer():
    d = extract_details(make(["TOTAL H.T 100.00", "T.V.A 10% 10.00", "NET A PAYER 110.00"]))
    assert (d["ht"], d["tva"], d["tva_rate"], d["ttc"]) == ("100.00", "10.00", "10", "110.00")


def test_two_rates_are_summed():
    d = extract_details(make(["TVA 20% 20,00", "TVA 10% 5,00", "TOTAL TTC 175,00"]))
    assert d["tva"] == "25.00"
    assert d["tva_rate"] == "20"


def test_total_tva_line_wins():
    d = extract_details(make(["TVA 20% 20,00", "TVA 10% 5,00", "Total TVA 25,00"]))
    assert d["tva"] == "25,00"


def test_three_decimals_amount():
    d = extract_details(make(["TOTAL H.T 104 166.66", "T.V.A 20% 20 833.34", "TOTAL T.T.C 125 000.000"]))
    assert d["ttc"] == "125 000.000"
    assert check_details(d) == []


def test_amount_on_next_line():
    d = extract_details(make(["NET HT", "500,00", "TVA 20% 100,00", "NET T.T.C 600,00"]))
    assert d["ht"] == "500,00"


def test_header_row_with_values_below():
    d = extract_details(make(["Total HT Total TVA Total TTC", "100,00 20,00 120,00"]))
    assert (d["ht"], d["tva"], d["ttc"]) == ("100,00", "20,00", "120,00")


def test_ice_split_over_two_pieces():
    d = extract_details(make([["ICE:", "001234567", "000089"]]))
    assert d["ice"] == "001234567000089"


def test_ice_spaced_and_client_skipped():
    d = extract_details(make(["ICE CLIENT : 009999999000011", "RC 123 IF 456 ICE 001234567 000089"]))
    assert d["ice"] == "001234567000089"


def test_ice_on_next_line():
    d = extract_details(make(["ICE", "001234567000089"]))
    assert d["ice"] == "001234567000089"


def test_invoice_number_not_confused_with_ice():
    d = extract_details(make(["ICE 001234567000089", "IF 12345678 RC 4455", "Facture N° : 156-22"]))
    assert d["invoice_no"] == "156-22"


def test_invoice_number_forms():
    assert extract_details(make(["FACTURE N°:146/2021"]))["invoice_no"] == "146/2021"
    assert extract_details(make(["Facture", "N° F2215 Client"]))["invoice_no"] == "F2215"
    assert extract_details(make(["Ticket N° 00123"]))["invoice_no"] == "00123"
    assert extract_details(make(["Date facture 15/08/22"]))["invoice_no"] is None


def test_phone_formats():
    assert extract_details(make(["Tel: 05 22 60 27 55"]))["phone"] == "05 22 60 27 55"
    assert extract_details(make(["GSM 06.61.21.18.64"]))["phone"] == "06.61.21.18.64"
    assert extract_details(make(["Tel +212 6 61 21 18 64"]))["phone"] is not None
    assert extract_details(make(["Fax: 0522624212"]))["phone"] is None
    assert extract_details(make(["RC 1234567890"]))["phone"] is None


def test_items_table():
    rows = ["Designation Qte P.U HT Montant",
            "Vis acier 10 5,00 50,00",
            "Planche bois 2 12,50 25,00",
            "Total HT 75,00",
            "TVA 20% 15,00",
            "Total TTC 90,00"]
    d = extract_details(make(rows))
    assert [i["amount"] for i in d["items"]] == ["50,00", "25,00"]
    assert d["items"][0] == {"description": "Vis acier", "qty": "10", "unit_price": "5,00", "amount": "50,00"}
    assert check_details(d) == []


def test_items_price_before_qty_in_header():
    rows = ["Designation P.U Qte Montant", "Vis acier 5,00 10 50,00", "Total HT 50,00"]
    d = extract_details(make(rows))
    assert d["items"][0]["qty"] == "10"
    assert d["items"][0]["unit_price"] == "5,00"


def test_unclear_row_keeps_only_amount():
    rows = ["Designation Qte Montant", "Vis acier 3,5 50,00", "Total HT 50,00"]
    d = extract_details(make(rows))
    assert d["items"][0]["amount"] == "50,00"
    assert d["items"][0]["qty"] is None


def test_no_table():
    d = extract_details(make(["Cafe 12,00", "Total 12,00"]))
    assert d["items"] == []


def test_empty_and_odd_input():
    empty = {"ht": None, "tva": None, "tva_rate": None, "ttc": None, "ice": None,
             "invoice_no": None, "phone": None, "items": []}
    assert extract_details([]) == empty
    assert extract_details(None) == empty
    assert extract_details([{"text": None}, {"box": 3}, 7, "x", {"text": "TVA", "box": []}]) == empty
    assert check_details(None) == []
    assert check_details({}) == []
    assert check_details(empty) == []


def test_check_warnings():
    d = {"ht": "100,00", "tva": "20,00", "tva_rate": "20", "ttc": "130,00", "ice": "123",
         "items": [{"description": "a", "qty": None, "unit_price": None, "amount": "50,00"}]}
    w = check_details(d)
    assert "HT + TVA differs from TTC" in w
    assert "ICE should have 15 digits" in w
    assert "Items add up to 50.00, not HT or TTC" in w


def test_check_total_types():
    d = {"ttc": "120,00"}
    assert check_details(d, 120.0) == []
    assert check_details(d, "120,00") == []
    assert check_details(d, None) == []
    assert check_details(d, float("nan")) == []
    assert check_details(d, 99.0) == ["TTC differs from the total"]


def test_tolerance():
    d = {"ht": "100,00", "tva": "20,00", "ttc": "120,04"}
    assert check_details(d) == []
