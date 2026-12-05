import json
import os
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import List, Optional
from ..models.doc import Doc, RetrieveResult
from sentence_transformers import SentenceTransformer
from qdrant_client import QdrantClient
from rank_bm25 import BM25Okapi
from dotenv import load_dotenv

load_dotenv()


# =====================================================================
# BaseSearcher — mọi phương pháp tìm kiếm đều implement class này.
# Thêm phương pháp mới sau này (model embedding khác, reranker,
# keyword search khác...) = viết thêm 1 class kế thừa BaseSearcher,
# implement search(), rồi thêm instance vào list truyền cho Retriever.
# Không cần sửa gì ở các class đã có.
# =====================================================================
class BaseSearcher(ABC):
    @abstractmethod
    def search(self, query_text: str) -> List[Doc]:
        raise NotImplementedError


@dataclass
class VectorSearchConfig:
    embedding_model_name: str = "AITeamVN/Vietnamese_Embedding"
    top_k: int = 5
    cache_folder: str = "./models"


class VectorSearcher(BaseSearcher):
    """Tìm kiếm bằng embedding + Qdrant. Model và client chỉ load MỘT LẦN ở __init__."""

    def __init__(self, config: VectorSearchConfig):
        self.config = config

        print(
            f"[VectorSearcher] Đang load embedding model '{config.embedding_model_name}'...")
        self.model = SentenceTransformer(
            config.embedding_model_name, cache_folder=config.cache_folder
        )
        self.model.max_seq_length = 2048

        self.client = QdrantClient(
            url=os.getenv("DB_URL"), api_key=os.getenv("DB_API_KEY"), timeout=60
        )
        self.collection_name = os.getenv("DB_COLLECTION_NAME")
        print("[VectorSearcher] Sẵn sàng.")

    def search(self, query_text: str) -> List[Doc]:
        query_vector = self.model.encode(
            query_text, convert_to_numpy=True).tolist()

        search_result = self.client.query_points(
            collection_name=self.collection_name,
            query=query_vector,
            limit=self.config.top_k,
        )

        return [
            Doc(
                text=(st.payload or {}).get("text", ""),
                source="vector",
                metadata={"score": float(st.score)},
            )
            for res in search_result
            for st in res[1]
        ]


@dataclass
class Bm25SearchConfig:
    top_k: int = 5
    chunks_path: str = "chunks.json"


class BM25Searcher(BaseSearcher):
    """Tìm kiếm bằng BM25. Chunks + index chỉ đọc/ build MỘT LẦN ở __init__."""

    def __init__(self, config: Bm25SearchConfig):
        self.config = config

        with open(config.chunks_path, "r", encoding="utf-8") as f:
            self.chunks = json.load(f)

        tokenized_docs = [doc.lower().split() for doc in self.chunks]
        self.bm25 = BM25Okapi(tokenized_docs)
        print(f"[BM25Searcher] Đã build index cho {len(self.chunks)} chunks.")

    def search(self, query_text: str) -> List[Doc]:
        query = query_text.lower().split()
        scores = self.bm25.get_scores(query)
        top_k_indices = scores.argsort()[-self.config.top_k:][::-1]

        return [
            Doc(
                text=self.chunks[idx],
                source="bm25",
                metadata={"score": float(scores[idx])},
            )
            for idx in top_k_indices
        ]


class Retriever:
    """Gộp kết quả từ danh sách searcher bất kỳ. Thêm searcher mới = thêm
    vào list khi khởi tạo, không cần sửa class này."""

    def __init__(self, searchers: List[BaseSearcher]):
        self.searchers = searchers

    def fusion(self, docs: List[Doc]):
        return docs

    def retrieve(self, query_text: str) -> List[Doc]:
        results: List[Doc] = []
        for searcher in self.searchers:
            try:
                results.extend(searcher.search(query_text))
            except Exception as e:
                print(
                    f"[Retriever] Searcher {searcher.__class__.__name__} lỗi: {e}")

        results = self.fusion(results)

        return results


# ---------------------------------------------------------------------
# Cách dùng trong ChatbotRAG.__init__ (chạy 1 lần lúc FastAPI khởi động):
#
# self.retriever = Retriever([
#     VectorSearcher(VectorSearchConfig()),
#     BM25Searcher(Bm25SearchConfig(chunks_path="chunks.json")),
#     # thêm searcher mới ở đây khi cần, vd: RerankSearcher(RerankConfig()),
# ])
#
# docs = self.retriever.retrieve(query_text)   # -> List[Doc]
# ---------------------------------------------------------------------
