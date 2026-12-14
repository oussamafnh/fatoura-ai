import math

import pandas as pd

from src.evaluate import (errors, field_correct, normalize_date,
                          normalize_total, normalize_vendor, score)


def df(rows):
    return pd.DataFrame(rows, columns=["image_id", "vendor", "date", "total"])


GOLD = df([
    ["a", "SHOP ONE", "05/02/2018", "10.00"],
    ["b", "SHOP TWO", "06/02/2018", "20.00"],
    ["c", "SHOP THREE", "07/02/2018", "30.00"],
    ["d", "SHOP FOUR", "08/02/2018", "40.00"],
])


# ---- normalize_total
def test_total_dot_decimal_with_thousands_comma():
    assert normalize_total("1,234.50") == 1234.5


def test_total_comma_decimal_with_thousands_dot():
    assert normalize_total("1.234,50") == 1234.5


def test_total_comma_decimal_only():
    assert normalize_total("123,50") == 123.5


def test_total_rm_prefix_and_dh_suffix():
    assert normalize_total("RM 12.00") == 12.0
    assert normalize_total("45,00 DH") == 45.0
    assert normalize_total("$ 7.5") == 7.5


def test_total_none_and_float_input():
    assert normalize_total("no number") is None
    assert normalize_total(None) is None
    assert normalize_total(float("nan")) is None
    assert normalize_total(193.0) == 193.0


# ---- normalize_date
def test_date_slash_dash_dot_iso():
    for raw in ["05/02/2018", "05-02-18", "05.02.2018", "2018-02-05"]:
        assert normalize_date(raw) == "2018-02-05", raw


def test_date_stray_colon():
    assert normalize_date(":05/02/2018") == "2018-02-05"


def test_date_month_names():
    assert normalize_date("5 FEB 2018") == "2018-02-05"
    assert normalize_date("05-Feb-18") == "2018-02-05"
    assert normalize_date("5 February 2018") == "2018-02-05"


def test_date_two_digit_year_rule():
    assert normalize_date("01/01/69") == "2069-01-01"
    assert normalize_date("01/01/70") == "1970-01-01"


def test_date_month_first_when_second_number_above_12():
    assert normalize_date("12/28/2017") == "2017-12-28"
    assert normalize_date("12-28-17") == "2017-12-28"
    assert normalize_date("05/02/2018") == "2018-02-05"  # day-first stays the default
    assert normalize_date("12/11/2017") == "2017-11-12"  # ambiguous -> day-first


def test_date_month_name_day_year():
    assert normalize_date("OCT 3, 2016") == "2016-10-03"
    assert normalize_date("Oct. 03, 2016") == "2016-10-03"


def test_date_french_month_names():
    assert normalize_date("5 JANV 2022") == "2022-01-05"
    assert normalize_date("12 FEVR 2022") == "2022-02-12"
    assert normalize_date("3 AOUT 2021") == "2021-08-03"


def test_date_unparseable_is_none():
    assert normalize_date("hello") is None
    assert normalize_date("31/02/2018") is None  # not a real day
    assert normalize_date("") is None


# ---- vendor + field_correct
def test_vendor_normalization():
    assert normalize_vendor("  Cross Channel  Network Sdn. Bhd. ") == "CROSS CHANNEL NETWORK SDN BHD"
    assert normalize_vendor("...") is None


def test_field_correct_each_field():
    assert field_correct("total", "RM10.00", "10")
    assert not field_correct("total", "11", "10")
    assert field_correct("date", "5 feb 2018", ":05/02/2018")
    assert field_correct("vendor", "shop, one", "SHOP ONE")
    assert not field_correct("vendor", None, "SHOP ONE")


def test_field_correct_unparseable_gold_date_uses_alnum():
    assert field_correct("date", "xx-12 yy", "XX12YY")


# ---- score
def test_perfect_is_one():
    r = score(GOLD.copy(), GOLD)
    for f in ("vendor", "date", "total"):
        assert r[f]["f1"] == 1.0
    assert r["macro_f1"] == 1.0 and r["vendor_fuzzy"] == 1.0


def test_all_wrong_is_zero():
    pred = df([[i, "ZZZ", "01/01/2000", "1.00"] for i in "abcd"])
    r = score(pred, GOLD)
    assert r["total"]["f1"] == 0.0 and r["macro_f1"] == 0.0
    assert r["total"]["n_pred"] == 4 and r["total"]["n_correct"] == 0


def test_missing_gold_is_skipped():
    gold = GOLD.copy()
    gold.loc[0, "date"] = None
    gold.loc[1, "date"] = ""
    r = score(GOLD.copy(), gold)
    assert r["date"]["n_gold"] == 2


def test_missing_pred_hurts_recall_only():
    pred = GOLD.copy()
    pred.loc[0, "total"] = None
    r = score(pred, GOLD)["total"]
    assert (r["n_gold"], r["n_pred"], r["n_correct"]) == (4, 3, 3)
    assert r["precision"] == 1.0 and r["recall"] == 0.75


def test_wrong_pred_hurts_both():
    pred = GOLD.copy()
    pred.loc[0, "total"] = "99.00"
    r = score(pred, GOLD)["total"]
    assert r["precision"] == 0.75 and r["recall"] == 0.75
    assert math.isclose(r["f1"], 0.75)


def test_receipt_absent_from_pred_counts_as_missing():
    r = score(GOLD.iloc[:2].copy(), GOLD)["vendor"]
    assert (r["n_gold"], r["n_pred"], r["recall"]) == (4, 2, 0.5)


def test_works_with_image_id_as_index():
    r = score(GOLD.set_index("image_id"), GOLD.set_index("image_id"))
    assert r["macro_f1"] == 1.0


def test_vendor_fuzzy_forgives_one_letter():
    pred = GOLD.copy()
    pred.loc[2, "vendor"] = "SHOP THREF"
    r = score(pred, GOLD)
    assert r["vendor"]["n_correct"] == 3
    assert r["vendor_fuzzy"] == 1.0


# ---- errors
def test_errors_lists_wrong_and_missing_only():
    pred = GOLD.copy()
    pred.loc[0, "total"] = "99.00"
    pred.loc[1, "total"] = None
    e = errors(pred, GOLD, "total")
    assert list(e.columns) == ["image_id", "gold", "pred"]
    assert sorted(e["image_id"]) == ["a", "b"]
    assert e[e.image_id == "a"].iloc[0]["pred"] == "99.00"


# ---- dotted abbreviations
def test_vendor_dotted_abbreviations_are_one_word():
    assert normalize_vendor("Zed s.a.r.l") == "ZED SARL"
    assert normalize_vendor("ZED S.A .R.L") == "ZED SARL"   # stray space
    assert normalize_vendor("Zed S.A.") == "ZED SA"
    assert field_correct("vendor", "ZED S.A.R.L.", "Zed sarl")
    assert field_correct("vendor", "ZED S.A", "ZED SA")


def test_vendor_dots_in_normal_words_unchanged():
    assert normalize_vendor("Zed Sdn. Bhd.") == "ZED SDN BHD"
    assert normalize_vendor("www.zed.ma") == "WWW ZED MA"
