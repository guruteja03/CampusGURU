
from langchain_text_splitters import RecursiveCharacterTextSplitter


def create_chunks(pages):

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=500,
        chunk_overlap=100,
        separators=["\n\n", "\n", " ", ""]
    )

    all_chunks = []

    for page in pages:

        text_chunks = splitter.split_text(page["text"])

        for chunk in text_chunks:

            all_chunks.append({
                "text": chunk,
                "page": page["page"]
            })

    return all_chunks
