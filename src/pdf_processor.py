
import fitz


def extract_text_from_pdf(pdf_file):

    # Read PDF document
    document = fitz.open(
        stream=pdf_file,
        filetype="pdf"
    )

    extracted_pages = []

    # Extract text from every page
    for page_number, page in enumerate(document):

        text = page.get_text()

        if text.strip():
            extracted_pages.append({
                "page": page_number + 1,
                "text": text
            })

    document.close()

    return extracted_pages
