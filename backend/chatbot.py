import os
from pathlib import Path
from typing import Any, Optional

from dotenv import load_dotenv

from .chunker.chunking import Chunker, Chunker_config
from .llm.llm import GeminiClient
from .models.doc import Doc, RetrieveResult
from .retriver.reranker import Reranker
from .retriver.retriver import (
    BM25Searcher,
    Bm25SearchConfig,
    Retriever,
    VectorSearchConfig,
    VectorSearcher,
)

load_dotenv(".env")

BACKEND_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BACKEND_DIR.parent          # rag/


def normalize_sources(candidates: Optional[list[Any]]) -> list[dict[str, Any]]:
    """Normalize retrieved/reranked items into JSON-serializable source dicts."""
    normalized: list[dict[str, Any]] = []
    for item in candidates or []:
        if isinstance(item, dict):
            normalized.append({
                "text": str(item.get("text", "")),
                "source": str(item.get("source", "")),
                "score": float(item["score"]) if item.get("score") is not None else None,
                "metadata": dict(item.get("metadata") or {}),
            })
        elif isinstance(item, RetrieveResult):
            doc = item.doc
            score = item.score
            # Handle legacy Reranker(score, doc) argument order gracefully
            if not isinstance(doc, Doc) and isinstance(score, Doc):
                doc, score = score, doc
            if isinstance(score, tuple):
                score = score[0] if score else 0.0
            if isinstance(doc, Doc):
                normalized.append({
                    "text": str(doc.text),
                    "source": str(doc.source),
                    "score": float(score) if score is not None else None,
                    "metadata": dict(doc.metadata or {}),
                })
            else:
                normalized.append({
                    "text": str(getattr(doc, "text", doc)),
                    "source": str(getattr(doc, "source", "")),
                    "score": float(score) if score is not None else None,
                    "metadata": dict(getattr(doc, "metadata", {}) or {}),
                })
        elif isinstance(item, Doc):
            normalized.append({
                "text": str(item.text),
                "source": str(item.source),
                "score": None,
                "metadata": dict(item.metadata or {}),
            })
        else:
            normalized.append({
                "text": str(getattr(item, "text", item)),
                "source": str(getattr(item, "source", "")),
                "score": getattr(item, "score", None),
                "metadata": dict(getattr(item, "metadata", {}) or {}),
            })
    return normalized


class ChatbotRAG:
    def __init__(self, args: dict = None):
        args = args or {}
        self.llm_client = GeminiClient(api_key=args.get("gemini_api_key", os.getenv("GEMINI_API_KEY")))

        vector_search_config = VectorSearchConfig(
            embedding_model_name="AITeamVN/Vietnamese_Embedding",
            top_k=5,
            cache_folder="./models"
        )

        Chunker_config_instance = Chunker_config(
            chunk_size=1024,
            overlap=100,
            algorithm="recursive",
            db_url=args.get("db_url", os.getenv("DB_URL")),
            db_collection_name=args.get("db_collection_name", os.getenv("DB_COLLECTION_NAME")),
            db_api_key=args.get("db_api_key", os.getenv("DB_API_KEY"))
        )
        Chunker(
            config=Chunker_config_instance,
            document_path=args.get("document_path", "./documents"),
        ).create_and_save_embeddings()

        vector_searcher = VectorSearcher(vector_search_config)

        bm25_search_config = Bm25SearchConfig(
            top_k=5
        )
        bm25_searcher = BM25Searcher(bm25_search_config)

        self.retriver = Retriever([vector_searcher, bm25_searcher])
        self.reranker = Reranker()

    def generate_answer(
        self,
        query_text: str,
        history: Optional[list[dict[str, Any]]] = None,
        summary: Optional[str] = None,
    ) -> dict[str, Any]:
        # Step 2: Query rewriting when conversation history or summary exists
        if history or summary:
            rewritten_query = self.llm_client.rewrite_query(
                query_text, history=history, summary=summary
            )
        else:
            rewritten_query = query_text

        # Step 3: HyDE + Retriever (Qdrant + BM25) + Reranker on rewritten query
        hypothetical_answer = self.llm_client.generate_response(rewritten_query, context=None)
        retrieval_query = (hypothetical_answer or "").strip() or rewritten_query

        top_k = self.retriver.retrieve(query_text=retrieval_query)
        top_n = self.reranker.rerank(rewritten_query, top_k)

        # Step 4: Generate final answer with history, summary, and retrieved context
        answer = self.llm_client.generate_response(
            query_text, top_n, history=history, summary=summary
        )

        return {
            "answer": answer,
            "rewritten_query": rewritten_query,
            "context": normalize_sources(top_n),
        }
