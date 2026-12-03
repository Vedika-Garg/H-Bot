
"""MongoDB Atlas Vector Search for HBot."""

import os
import certifi
from pathlib import Path
from functools import lru_cache

from dotenv import load_dotenv
from pymongo import MongoClient
from sentence_transformers import SentenceTransformer


# Load environment variables.
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


# Load the embedding model once.
@lru_cache(maxsize=1)
def model():
    return SentenceTransformer(
        os.getenv(
            "EMBED_MODEL",
            "sentence-transformers/all-MiniLM-L6-v2"
        )
    )


def similarity_search(query: str, top_k: int = 5):

    # Convert the user's question into an embedding.
    vector = model().encode(
        query,
        normalize_embeddings=True
    ).tolist()

    # Connect securely to MongoDB Atlas.
    client = MongoClient(
        os.environ["MONGODB_URI"],
        tls=True,
        tlsCAFile=certifi.where(),
        serverSelectionTimeoutMS=15000
    )

    try:
        db = client[os.getenv("MONGODB_DB", "hbot")]
        col = db[
            os.getenv("MONGODB_COLLECTION", "faq_chunks")
        ]

        # Find the most relevant PDF chunks.
        results = col.aggregate([
            {
                "$vectorSearch": {
                    "index": os.getenv(
                        "MONGODB_INDEX",
                        "faq_vector_index"
                    ),
                    "path": "embedding",
                    "queryVector": vector,
                    "numCandidates": max(50, top_k * 10),
                    "limit": top_k
                }
            },
            {
                "$project": {
                    "_id": 0,
                    "text": 1,
                    "page": 1,
                    "source_file": 1,
                    "score": {
                        "$meta": "vectorSearchScore"
                    }
                }
            }
        ])

        return list(results)

    finally:
        client.close()
