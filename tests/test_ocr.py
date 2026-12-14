from tests.make_sample import make_sample
from src.ocr import run_ocr


def test_ocr_finds_total_and_date(tmp_path):
    img = tmp_path / "sample.png"
    make_sample(str(img))
    texts = " ".join(line["text"] for line in run_ocr(img))
    assert "123.50" in texts
    assert "15/03/2024" in texts
