
from pathlib import Path
import uuid

from pypdf import PdfReader
import chromadb
from chromadb.utils import embedding_functions


# Project paths
PROJECT_ROOT = Path(__file__).resolve().parents[1]

DOCUMENTS_DIR = PROJECT_ROOT / "rag" / "documents"
CHROMA_DIR = PROJECT_ROOT / "artifacts" / "chroma_db"

# Chunk settings
CHUNK_SIZE = 800
CHUNK_OVERLAP = 120

# Embedding model
EMBEDDING_MODEL = "all-MiniLM-L6-v2"

COLLECTION_NAME = "sales_documents"


def extract_pdf(file_path):
    """Extract text from a PDF, keeping page numbers."""
    reader = PdfReader(str(file_path))
    pages = []

    for page_number, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""

        if text.strip():
            pages.append({
                "text": text,
                "page": page_number
            })

    return pages


def extract_txt(file_path):
    """Extract text from a TXT document."""
    text = file_path.read_text(encoding="utf-8")

    if not text.strip():
        return []

    return [{
        "text": text,
        "page": 1
    }]


def split_into_chunks(text):
    """Split text into overlapping chunks."""
    text = " ".join(text.split())
    chunks = []

    start = 0

    while start < len(text):
        end = start + CHUNK_SIZE
        chunk = text[start:end].strip()

        if chunk:
            chunks.append(chunk)

        if end >= len(text):
            break

        start = end - CHUNK_OVERLAP

    return chunks


def get_embedding_function():
    """Create a consistent embedding function."""
    return embedding_functions.SentenceTransformerEmbeddingFunction(
        model_name=EMBEDDING_MODEL
    )


def ingest_documents():
    """Extract, chunk, embed and store sales documents."""

    DOCUMENTS_DIR.mkdir(parents=True, exist_ok=True)
    CHROMA_DIR.mkdir(parents=True, exist_ok=True)

    client = chromadb.PersistentClient(
        path=str(CHROMA_DIR)
    )

    embedding_function = get_embedding_function()

    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        embedding_function=embedding_function,
        metadata={"description": "Sales guidelines and policies"}
    )

    all_ids = []
    all_documents = []
    all_metadata = []

    files = [
        file for file in DOCUMENTS_DIR.iterdir()
        if file.suffix.lower() in [".pdf", ".txt"]
    ]

    if not files:
        print("No PDF or TXT documents found.")
        return

    for file_path in files:
        print(f"Processing: {file_path.name}")

        if file_path.suffix.lower() == ".pdf":
            pages = extract_pdf(file_path)
        else:
            pages = extract_txt(file_path)

        for page_data in pages:
            chunks = split_into_chunks(page_data["text"])

            for chunk_index, chunk in enumerate(chunks):
                document_id = str(uuid.uuid5(
                    uuid.NAMESPACE_URL,
                    f"{file_path.name}-{page_data['page']}-{chunk_index}"
                ))

                all_ids.append(document_id)
                all_documents.append(chunk)

                all_metadata.append({
                    "source": file_path.name,
                    "page": page_data["page"],
                    "chunk_index": chunk_index,
                    "document_type": "sales_reference"
                })

    if not all_documents:
        print("No readable text found in the documents.")
        return

    collection.upsert(
        ids=all_ids,
        documents=all_documents,
        metadatas=all_metadata
    )

    print("\nIngestion completed successfully!")
    print(f"Documents processed: {len(files)}")
    print(f"Chunks stored: {len(all_documents)}")
    print(f"Collection: {COLLECTION_NAME}")
    print(f"Database: {CHROMA_DIR}")


if __name__ == "__main__":
    ingest_documents()
