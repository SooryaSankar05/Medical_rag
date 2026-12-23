from pathlib import Path

import pymupdf


def extract_text_from_pdf(pdf_path):
    # Read first: a corrupt file would otherwise stay locked on Windows
    doc = pymupdf.open(stream=Path(pdf_path).read_bytes(), filetype="pdf")

    pages_text = []

    for page_num, page in enumerate(doc):
        pages_text.append({
            "page_number": page_num + 1,
            "text": page.get_text()
        })

    doc.close()

    return pages_text