"""
database.py
─────────────────────────────────────────────────────────────────────────────
Vector database ingestion pipeline for RFP reference documents.

UPGRADES vs original:
  - Chunk overlap raised to 250 tokens (~17%) — safe for legal clause boundaries
  - Source file tracking via metadata (source, page, doc_title, ingest_date)
  - Idempotent: tracks ingested files by (source + page) hash, not just filename
  - Metadata filtering support for LawyerAgent targeted retrieval
  - Proper logging via AuditLogger
─────────────────────────────────────────────────────────────────────────────
"""

import os
import hashlib
from datetime import datetime, timezone
from dotenv import load_dotenv

from langchain_community.document_loaders import PyPDFDirectoryLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_chroma import Chroma

from core.config import (
    DATA_PATH, CHROMA_PATH, COLLECTION_NAME,
    CHUNK_SIZE, CHUNK_OVERLAP, EMBEDDING_MODEL,
)
from core.audit_logger import AuditLogger, file_logger

load_dotenv()


def get_embeddings() -> HuggingFaceEmbeddings:
    return HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL)


def get_vector_store(embeddings: HuggingFaceEmbeddings) -> Chroma:
    return Chroma(
        persist_directory=CHROMA_PATH,
        embedding_function=embeddings,
        collection_name=COLLECTION_NAME,
    )


def _chunk_hash(source: str, page: int) -> str:
    return hashlib.md5(f"{source}:{page}".encode()).hexdigest()


def update_vector_db(session_id: str = "SYSTEM_INGEST") -> Chroma:
    """
    Idempotent ingestion: only adds pages not previously embedded.
    Enriches chunks with metadata for downstream filtered retrieval.
    """
    file_logger.info(f"[{session_id}] Vector DB update initiated.")

    embeddings    = get_embeddings()
    vector_db     = get_vector_store(embeddings)

    # ── Build set of already-processed (source, page) hashes ──────────────
    existing = vector_db.get(include=["metadatas"])
    processed_hashes: set = set()
    if existing and existing.get("metadatas"):
        for meta in existing["metadatas"]:
            src  = meta.get("source", "")
            page = meta.get("page", -1)
            if src:
                processed_hashes.add(_chunk_hash(src, page))

    file_logger.info(
        f"[{session_id}] {len(processed_hashes)} page-chunks already in DB."
    )

    # ── Load PDFs ──────────────────────────────────────────────────────────
    if not os.path.exists(DATA_PATH):
        file_logger.warning(f"[{session_id}] DATA_PATH '{DATA_PATH}' does not exist.")
        return vector_db

    loader   = PyPDFDirectoryLoader(DATA_PATH)
    all_docs = loader.load()

    # Filter to genuinely new pages
    new_docs = [
        doc for doc in all_docs
        if _chunk_hash(
            doc.metadata.get("source", ""),
            doc.metadata.get("page", -1)
        ) not in processed_hashes
    ]

    if not new_docs:
        file_logger.info(f"[{session_id}] No new documents found. DB is current.")
        return vector_db

    file_logger.info(
        f"[{session_id}] {len(new_docs)} new pages found across "
        f"{len(set(d.metadata.get('source','') for d in new_docs))} files."
    )

    # ── Chunk ──────────────────────────────────────────────────────────────
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    chunks = splitter.split_documents(new_docs)

    # ── Enrich metadata ────────────────────────────────────────────────────
    ingest_ts = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    for chunk in chunks:
        src = chunk.metadata.get("source", "unknown")
        # Extract a clean doc title from filename
        doc_title = os.path.splitext(os.path.basename(src))[0][:80]
        chunk.metadata["doc_title"]   = doc_title
        chunk.metadata["ingest_date"] = ingest_ts
        chunk.metadata["collection"]  = COLLECTION_NAME

    file_logger.info(
        f"[{session_id}] Embedding {len(chunks)} chunks "
        f"(chunk_size={CHUNK_SIZE}, overlap={CHUNK_OVERLAP})…"
    )

    # ── Embed & store ──────────────────────────────────────────────────────
    vector_db.add_documents(chunks)

    AuditLogger.log_action(
        session_id=session_id,
        agent_name="Database",
        action="VECTOR_DB_UPDATED",
        output_text=(
            f"Ingested {len(new_docs)} new pages → {len(chunks)} chunks. "
            f"Total processed hashes: {len(processed_hashes) + len(chunks)}"
        ),
    )

    file_logger.info(f"[{session_id}] Vector DB updated successfully.")
    return vector_db


if __name__ == "__main__":
    update_vector_db()
