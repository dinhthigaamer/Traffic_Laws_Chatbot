import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.chatbot import ChatbotRAG
from backend.llm.llm import GeminiClient
from backend.models.doc import Doc, RetrieveResult
from backend.retriver.reranker import Reranker


def test_gemini_client_hyde_without_context(monkeypatch):
    captured_inputs = []

    class FakeInteractions:
        def create(self, model, input):
            captured_inputs.append(input)
            return SimpleNamespace(output_text="Câu trả lời giả thuyết")

    class FakeGenAIClient:
        def __init__(self, api_key):
            self.interactions = FakeInteractions()

    monkeypatch.setattr("backend.llm.llm.genai.Client", FakeGenAIClient)

    client = GeminiClient(api_key="test-key")
    res = client.generate_response("Vượt đèn đỏ phạt bao nhiêu?", context=None)
    assert res == "Câu trả lời giả thuyết"
    assert "dựa trên kiến thức của bạn" in captured_inputs[0]
    assert "Nếu context không chứa đủ thông tin" not in captured_inputs[0]


def test_chatbot_hyde_uses_context_none_and_reranks_with_rewritten_query():
    bot = ChatbotRAG.__new__(ChatbotRAG)
    bot.llm_client = MagicMock()
    bot.llm_client.generate_response.side_effect = [
        "Văn bản giả thuyết về mức phạt vượt đèn đỏ",
        "Phạt tiền từ 4.000.000 đồng đến 6.000.000 đồng.",
    ]

    doc = Doc(text="Điều 7. Xử phạt vượt đèn đỏ", source="vector", metadata={"score": 0.9})
    bot.retriver = MagicMock()
    bot.retriver.retrieve.return_value = [doc]
    bot.reranker = MagicMock()
    bot.reranker.rerank.return_value = [RetrieveResult(doc=doc, score=0.95)]

    result = bot.generate_answer("Vượt đèn đỏ xe máy phạt bao nhiêu?")

    first_call = bot.llm_client.generate_response.call_args_list[0]
    assert first_call.args == ("Vượt đèn đỏ xe máy phạt bao nhiêu?",)
    assert first_call.kwargs == {"context": None}

    bot.retriver.retrieve.assert_called_once_with(
        query_text="Văn bản giả thuyết về mức phạt vượt đèn đỏ"
    )
    bot.reranker.rerank.assert_called_once_with(
        "Vượt đèn đỏ xe máy phạt bao nhiêu?", [doc]
    )
    assert result["answer"] == "Phạt tiền từ 4.000.000 đồng đến 6.000.000 đồng."


def test_reranker_sorts_docs_by_score_descending():
    reranker = Reranker.__new__(Reranker)
    reranker.top_n = 2
    reranker.model = MagicMock()
    reranker.model.predict.return_value = [0.1, 0.9, 0.5]

    docs = [
        Doc(text="low", source="vector"),
        Doc(text="high", source="bm25"),
        Doc(text="mid", source="vector"),
    ]

    results = reranker.rerank("query", docs)
    assert len(results) == 2
    assert results[0].doc.text == "high"
    assert results[0].score == 0.9
    assert results[1].doc.text == "mid"
    assert results[1].score == 0.5
    assert reranker.rerank("query", []) == []
