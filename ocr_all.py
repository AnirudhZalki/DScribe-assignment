import fitz, pytesseract
from PIL import Image
import io

pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

doc = fitz.open('patient 2 (1).pdf')
print(f'Total pages: {len(doc)}')

all_text = []
for i, page in enumerate(doc):
    mat = fitz.Matrix(2, 2)
    pix = page.get_pixmap(matrix=mat)
    img = Image.open(io.BytesIO(pix.tobytes('png')))
    text = pytesseract.image_to_string(img)
    all_text.append(f'=== Page {i+1} ===\n{text}\n')
    print(f'Done page {i+1}/{len(doc)}')

with open('patient2_full.txt', 'w', encoding='utf-8') as f:
    f.write('\n'.join(all_text))

print('Saved to patient2_full.txt')
