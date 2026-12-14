"""Turn an uploaded file into image files that OCR can read. No Streamlit code here.

For now this only converts PDFs to images. Image cleaning (grayscale, denoise,
deskew) is not done.
"""
from pathlib import Path

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png"}
PDF_DPI = 200            # resolution used to draw a PDF page
MAX_SIDE_PIXELS = 3000   # very large pages are drawn smaller (speed and memory)


def load_image_pages(path):
    """Return the list of image paths (str) for a JPG, PNG or PDF file.

    - JPG/PNG: the file itself, unchanged.
    - PDF: each page is saved as <name>_page<N>.png next to the PDF.
    Raises ValueError for another type, or if the PDF cannot be read.
    """
    path = Path(path)
    extension = path.suffix.lower()
    if extension in IMAGE_EXTENSIONS:
        return [str(path)]
    if extension != ".pdf":
        raise ValueError(f"Unsupported file type: '{extension}'. Use JPG, PNG or PDF.")

    import pypdfium2 as pdfium  # imported here: only needed for PDFs

    try:
        pdf = pdfium.PdfDocument(str(path))
    except pdfium.PdfiumError as error:
        raise ValueError(f"Cannot read this PDF: {error}") from error
    pages = []
    try:
        for number in range(len(pdf)):
            out = path.with_name(f"{path.stem}_page{number + 1}.png")
            if not out.exists():
                page = pdf[number]
                # PDF sizes are in points (1 point = 1/72 inch).
                scale = min(PDF_DPI / 72, MAX_SIDE_PIXELS / max(page.get_size()))
                page.render(scale=scale).to_pil().save(out)
            pages.append(str(out))
    finally:
        pdf.close()
    if not pages:
        raise ValueError("This PDF has no pages.")
    return pages
