"""
pdf_extractor.py
Extracts text from PDFs.
- Text-based PDFs : direct extraction via PyMuPDF (fast, no OCR needed)
- Scanned/image PDFs: page rendered to pixmap → Tesseract OCR
"""
import io
import fitz                          # PyMuPDF
import pytesseract
from PIL import Image
from config import TESSERACT_CMD, OCR_DPI_SCALE

pytesseract.pytesseract.tesseract_cmd = TESSERACT_CMD

# Minimum characters on a page to consider it "text-based"
_TEXT_THRESHOLD = 30


def _ocr_page(page: fitz.Page) -> str:
    mat = fitz.Matrix(OCR_DPI_SCALE, OCR_DPI_SCALE)
    pix = page.get_pixmap(matrix=mat)
    img = Image.open(io.BytesIO(pix.tobytes("png")))
    return pytesseract.image_to_string(img)


def extract_pdf(pdf_path: str) -> dict:
    """
    Returns:
        {
          "path"  : str,
          "pages" : [{"page": int, "text": str}, ...],
          "full_text": str,
          "method": "text" | "ocr" | "mixed",
          "error" : None | str
        }
    """
    result = {"path": pdf_path, "pages": [], "full_text": "", "method": "text", "error": None}
    try:
        doc = fitz.open(pdf_path)
    except Exception as exc:
        result["error"] = f"Cannot open PDF: {exc}"
        return result

    ocr_used = False
    text_used = False
    pages = []

    for i, page in enumerate(doc):
        raw = page.get_text().strip()
        if len(raw) >= _TEXT_THRESHOLD:
            text_used = True
            pages.append({"page": i + 1, "text": raw})
        else:
            # Image-based page → OCR
            try:
                ocr_text = _ocr_page(page).strip()
                ocr_used = True
                pages.append({"page": i + 1, "text": ocr_text})
            except Exception as exc:
                pages.append({"page": i + 1, "text": f"[OCR_ERROR page {i+1}: {exc}]"})

    result["pages"] = pages
    result["full_text"] = "\n\n".join(
        f"--- Page {p['page']} ---\n{p['text']}" for p in pages if p["text"]
    )
    if ocr_used and text_used:
        result["method"] = "mixed"
    elif ocr_used:
        result["method"] = "ocr"

    doc.close()
    return result
