
from pathlib import Path
import json
import chromadb
from chromadb.utils import embedding_functions


# Project paths
PROJECT_ROOT = Path(__file__).resolve().parents[1]
CHROMA_DIR = PROJECT_ROOT / "artifacts" / "chroma_db"

# Settings (must match ingestion settings)
EMBEDDING_MODEL = "all-MiniLM-L6-v2"
COLLECTION_NAME = "sales_documents"


def get_embedding_function():
    return embedding_functions.SentenceTransformerEmbeddingFunction(
        model_name=EMBEDDING_MODEL
    )


def search_sales_documents(query, top_k=5):
    """
    Search for relevant sales document chunks.

    Returns a JSON-serializable dictionary containing:
    status, result, and error.
    """

    # 1. Validate query
    if not isinstance(query, str) or not query.strip():
        return {
            "status": "error",
            "result": [],
            "error": "Query must be a non-empty string."
        }

    # 2. Validate top_k
    if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k <= 0:
        return {
            "status": "error",
            "result": [],
            "error": "top_k must be a positive integer."
        }

    try:
        # 3. Connect to ChromaDB
        client = chromadb.PersistentClient(
            path=str(CHROMA_DIR)
        )

        collection = client.get_collection(
            name=COLLECTION_NAME,
            embedding_function=get_embedding_function()
        )

        # 4. Check collection
        collection_count = collection.count()

        if collection_count == 0:
            return {
                "status": "no_results",
                "result": [],
                "error": None
            }

        # Avoid requesting more results than available
        top_k = min(top_k, collection_count)

        # 5. Search documents
        results = collection.query(
            query_texts=[query.strip()],
            n_results=top_k
        )

        documents = results.get("documents", [[]])[0]
        metadatas = results.get("metadatas", [[]])[0]
        distances = results.get("distances", [[]])[0]

        # 6. Handle empty results
        if not documents:
            return {
                "status": "no_results",
                "result": [],
                "error": None
            }

        # 7. Structure results
        retrieved_results = []

        for document, metadata, distance in zip(
            documents, metadatas, distances
        ):
            metadata = metadata or {}

            retrieved_results.append({
                "content": document,
                "source": metadata.get("source", "Unknown"),
                "page": metadata.get("page", "Unknown"),
                "distance": float(distance)
            })

        return {
            "status": "success",
            "result": retrieved_results,
            "error": None
        }

    except Exception as e:
        return {
            "status": "error",
            "result": [],
            "error": str(e)
        }


# Run independently for testing
if __name__ == "__main__":

    question = input("Ask a question about sales: ")

    response = search_sales_documents(question)

    print("\nSearch Response:\n")
    print(json.dumps(response, indent=4, ensure_ascii=False))
