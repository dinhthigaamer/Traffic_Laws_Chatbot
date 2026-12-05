from ..models.doc import Doc, RetrieveResult
from sentence_transformers import CrossEncoder
from typing import List


class Reranker:
    def __init__(
        self,
        model_name: str = "Qwen/Qwen3-Reranker-0.6B",
        top_n: int = 5
    ):
        try:
            self.model = CrossEncoder(model_name)
        except:
            print("Reranker model not found")
        self.top_n = top_n

    def rerank(self, query: str, docs: List[Doc | RetrieveResult]) -> List[RetrieveResult]:
        if not docs:
            return []

        pairs = [(query, doc.text) for doc in docs]
        scores = self.model.predict(pairs)

        ranked = sorted(
            ((float(scores[i]), i) for i in range(len(docs))),
            key=lambda x: x[0],
            reverse=True,
        )[:self.top_n]

        return [RetrieveResult(doc=docs[idx], score=score) for score, idx in ranked]
