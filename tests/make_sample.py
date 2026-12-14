"""Draw a fake receipt (made-up shop, date, total) so OCR can be tested without real data."""
import sys
import cv2
import numpy as np

LINES = ["SUPERMARCHE ATLAS", "12 Rue Fictive, Casablanca", "Date: 15/03/2024",
         "Pain          5.00", "Lait          8.50", "Fromage      110.00",
         "TOTAL 123.50 MAD", "Merci de votre visite"]

def make_sample(path):
    img = np.full((520, 640, 3), 255, np.uint8)
    for i, text in enumerate(LINES):
        cv2.putText(img, text, (30, 60 + i * 55), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 0, 0), 2, cv2.LINE_AA)
    cv2.imwrite(path, img)

if __name__ == "__main__":
    make_sample(sys.argv[1] if len(sys.argv) > 1 else "data/raw/sample_receipt.png")
