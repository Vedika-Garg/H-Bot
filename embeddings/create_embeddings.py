
"""
HBot - PDF Embedding Ingestion
Reads hospital FAQ PDF, generates embeddings,
and stores them in MongoDB Atlas.
"""

import argparse
import os
import certifi
from pathlib import Path

from dotenv import load_dotenv
from pypdf import PdfReader
from sentence_transformers import SentenceTransformer
from pymongo import MongoClient


# Load environment variables from project root.
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def ingest(pdf):
    pdf_path = Path(pdf)

    if not pdf_path.is_absolute():
        pdf_path = BASE_DIR / pdf_path

    if not pdf_path.is_file():
        raise FileNotFoundError(
            f"PDF file not found: {pdf_path}"
        )

    print(f"Reading PDF: {pdf_path.name}")

    reader = PdfReader(str(pdf_path))
    chunks = []

    # Step 1: Extract and split PDF text.
    for page_number, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()

        if not text:
            continue

        pos = 0

        while pos < len(text):
            end = min(pos + 1100, len(text))

            chunks.append({
                "source_file": pdf_path.name,
                "page": page_number,
                "text": text[pos:end]
            })

            if end == len(text):
                break

            pos = end - 180

    if not chunks:
        raise ValueError(
            "No selectable text found in the PDF."
        )

    print(f"Total chunks created: {len(chunks)}")

    # Step 2: Generate embeddings.
    model_name = os.getenv(
        "EMBED_MODEL",
        "sentence-transformers/all-MiniLM-L6-v2"
    )

    print(f"Loading embedding model: {model_name}")

    model = SentenceTransformer(model_name)

    vectors = model.encode(
        [chunk["text"] for chunk in chunks],
        normalize_embeddings=True,
        show_progress_bar=True
    )

    for chunk, vector in zip(chunks, vectors):
        chunk["embedding"] = vector.tolist()

    print(f"Embedding dimensions: {len(vectors[0])}")

    # Step 3: Connect securely to MongoDB Atlas.
    mongodb_uri = os.environ["MONGODB_URI"]

    client = MongoClient(
        mongodb_uri,
        tls=True,
        tlsCAFile=certifi.where(),
        serverSelectionTimeoutMS=15000
    )

    try:
        # Confirm MongoDB connection.
        client.admin.command("ping")
        print("MongoDB Atlas connected successfully!")

        db_name = os.getenv("MONGODB_DB", "hbot")
        collection_name = os.getenv(
            "MONGODB_COLLECTION",
            "faq_chunks"
        )

        collection = client[db_name][collection_name]

        # Step 4: Replace existing chunks for this PDF.
        collection.delete_many({
            "source_file": pdf_path.name
        })

        # Step 5: Insert new embeddings.
        collection.insert_many(chunks)

        print(
            f"Indexed {len(chunks)} chunks "
            f"from {pdf_path.name}"
        )

        print(f"Database: {db_name}")
        print(f"Collection: {collection_name}")
        print("Embeddings stored successfully!")

    finally:
        client.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--pdf",
        default="data/hospital_faq.pdf",
        help="Path to the hospital PDF"
    )

    args = parser.parse_args()
    ingest(args.pdf)
