import os
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import httpx
import pytest
import pytest_asyncio

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend import db as mongo_db
from backend.chatbot import ChatbotRAG, normalize_sources
from backend.llm.init_promt import InitPrompt
from backend.llm.llm import GeminiClient
from backend.main import SUMMARIZE_THRESHOLD, app
from backend.models.doc import Doc, RetrieveResult

TEST_MONGO_URI = os.getenv("TEST_MONGODB_URI", "mongodb://127.0.0.1:27018")
TEST_DB_NAME = "rag_traffic_law_test"


# ---------------------------------------------------------------------------
# Unit tests: normalize_sources, InitPrompt, GeminiClient, ChatbotRAG
# ---------------------------------------------------------------------------
def test_normalize_sources_handles_all_types():
    doc = Doc(text="Điều 7...", source="Nghi_dinh_168_2024.pdf", metadata={"page": 12})
    rr_normal = RetrieveResult(doc=doc, score=0.92)
    rr_swapped = RetrieveResult(doc=0.85, score=doc)  # type: ignore[arg-type]
    raw_dict = {"text": "Điều 8...", "source": "Luat.pdf", "score": 0.77, "metadata": {"page": 3}}

    result = normalize_sources([rr_normal, rr_swapped, doc, raw_dict, "raw string"])
    assert len(result) == 5

    assert result[0] == {
        "text": "Điều 7...",
        "source": "Nghi_dinh_168_2024.pdf",
        "score": 0.92,
        "metadata": {"page": 12},
    }
    assert result[1]["text"] == "Điều 7..."
    assert result[1]["score"] == 0.85
    assert result[2]["score"] is None
    assert result[3]["source"] == "Luat.pdf"
    assert result[4]["text"] == "raw string"


def test_init_prompt_formats_history_and_rewrite():
    init_p = InitPrompt()
    history = [
        {"role": "user", "content": "Vượt đèn đỏ xe máy phạt bao nhiêu?"},
        {"role": "assistant", "content": "Phạt từ 4 đến 6 triệu đồng."},
    ]
    rewrite = init_p.create_rewrite_prompt(
        question="Nếu không có bằng lái thì sao?",
        history=history,
        summary="Người dùng hỏi về xử phạt xe máy.",
    )
    assert "Vượt đèn đỏ xe máy phạt bao nhiêu?" in rewrite
    assert "Nếu không có bằng lái thì sao?" in rewrite
    assert "Người dùng hỏi về xử phạt xe máy." in rewrite

    with_hist = init_p.create_prompts_with_history(
        question="Nếu không có bằng lái thì sao?",
        context=[{"text": "Điều 18 quy định về GPLX."}],
        history=history,
        summary=None,
    )
    assert "Điều 18 quy định về GPLX." in with_hist
    assert "Người dùng: Vượt đèn đỏ xe máy phạt bao nhiêu?" in with_hist


def test_gemini_client_rewrite_and_generate(monkeypatch):
    captured_inputs = []

    class FakeInteractions:
        def create(self, model, input):
            captured_inputs.append(input)
            return SimpleNamespace(output_text="Câu hỏi đã viết lại về xe máy")

    class FakeGenAIClient:
        def __init__(self, api_key):
            self.interactions = FakeInteractions()

    monkeypatch.setattr("backend.llm.llm.genai.Client", FakeGenAIClient)

    client = GeminiClient(api_key="test-key")
    # Without history, rewrite_query returns original query directly
    assert client.rewrite_query("Câu hỏi gốc", history=[]) == "Câu hỏi gốc"
    assert len(captured_inputs) == 0

    # With history, rewrite_query calls Gemini
    rewritten = client.rewrite_query(
        "Mức phạt lỗi này?",
        history=[{"role": "user", "content": "Vượt đèn đỏ xe máy"}],
    )
    assert rewritten == "Câu hỏi đã viết lại về xe máy"
    assert len(captured_inputs) == 1

    # generate_response with history uses PROMPT_TEMPLATE_WITH_HISTORY
    ans = client.generate_response(
        "Mức phạt lỗi này?",
        context=[Doc(text="Điều 7", source="ND168.pdf", metadata={"page": 1})],
        history=[{"role": "user", "content": "Vượt đèn đỏ xe máy"}],
    )
    assert ans == "Câu hỏi đã viết lại về xe máy"
    assert "Điều 7" in captured_inputs[1]
    assert "Vượt đèn đỏ xe máy" in captured_inputs[1]


def test_chatbot_generate_answer_with_and_without_history():
    bot = ChatbotRAG.__new__(ChatbotRAG)
    bot.llm_client = MagicMock()
    bot.llm_client.rewrite_query.return_value = "Mức phạt vượt đèn đỏ đối với xe máy?"
    bot.llm_client.generate_response.side_effect = [
        "Giả thuyết HyDE",
        "Theo Điều 7, phạt từ 4-6 triệu đồng.",
    ]

    doc = Doc(text="Điều 7 Nghị định 168", source="ND168.pdf", metadata={"page": 12})
    bot.retriver = MagicMock()
    bot.retriver.retrieve.return_value = [doc]
    bot.reranker = MagicMock()
    bot.reranker.rerank.return_value = [RetrieveResult(doc=doc, score=0.95)]

    # Case 1: Without history -> no rewrite_query call
    res_no_hist = bot.generate_answer("Vượt đèn đỏ xe máy phạt bao nhiêu?")
    bot.llm_client.rewrite_query.assert_not_called()
    assert res_no_hist["rewritten_query"] == "Vượt đèn đỏ xe máy phạt bao nhiêu?"
    assert res_no_hist["answer"] == "Theo Điều 7, phạt từ 4-6 triệu đồng."
    assert res_no_hist["context"][0]["source"] == "ND168.pdf"
    assert res_no_hist["context"][0]["score"] == 0.95

    # Case 2: With history -> rewrite_query IS called
    bot.llm_client.generate_response.side_effect = [
        "Giả thuyết HyDE 2",
        "Nếu không có GPLX, phạt thêm theo Điều 18.",
    ]
    history = [{"role": "user", "content": "Vượt đèn đỏ xe máy phạt bao nhiêu?"}]
    res_hist = bot.generate_answer("Nếu không có bằng lái thì sao?", history=history)
    bot.llm_client.rewrite_query.assert_called_once()
    assert res_hist["rewritten_query"] == "Mức phạt vượt đèn đỏ đối với xe máy?"
    assert res_hist["answer"] == "Nếu không có GPLX, phạt thêm theo Điều 18."


# ---------------------------------------------------------------------------
# Integration tests: Real MongoDB + FastAPI Endpoints
# ---------------------------------------------------------------------------
class FakeChatbot:
    def __init__(self):
        self.calls = []
        self.llm_client = MagicMock()
        self.llm_client.summarize_history.return_value = "Tóm tắt: người dùng hỏi nhiều lượt về luật giao thông."

    def generate_answer(self, query_text: str, history=None, summary=None):
        self.calls.append({"query_text": query_text, "history": history, "summary": summary})
        rewritten = (
            f"[Rewritten with {len(history)} turns] {query_text}"
            if history
            else query_text
        )
        return {
            "answer": f"Trả lời cho: {rewritten}",
            "rewritten_query": rewritten,
            "context": [
                {
                    "text": "Điều 7. Xử phạt người điều khiển xe mô tô, xe gắn máy...",
                    "source": "Nghi_dinh_168_2024.pdf",
                    "score": 0.92,
                    "metadata": {"page": 12},
                }
            ],
        }


@pytest_asyncio.fixture
async def api_client():
    client = mongo_db.create_mongo_client(TEST_MONGO_URI)
    await client.drop_database(TEST_DB_NAME)
    db = client[TEST_DB_NAME]
    await mongo_db.ensure_indexes(db)

    fake_bot = FakeChatbot()
    app.state.mongo_client = client
    app.state.mongo_db = db
    app.state.chatbot = fake_bot

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac, db, fake_bot

    await client.drop_database(TEST_DB_NAME)
    client.close()


@pytest.mark.asyncio
async def test_indexes_created(api_client):
    _, db, _ = api_client
    conv_indexes = await db["conversations"].index_information()
    msg_indexes = await db["messages"].index_information()

    assert "idx_conversations_conversation_id" in conv_indexes
    assert conv_indexes["idx_conversations_conversation_id"].get("unique") is True
    assert "idx_conversations_user_archived_last" in conv_indexes
    assert "idx_messages_conv_created_desc" in msg_indexes
    assert "idx_messages_content_text" in msg_indexes


@pytest.mark.asyncio
async def test_full_conversation_lifecycle_and_ask_flow(api_client):
    ac, db, fake_bot = api_client

    # 1. POST /ask without conversation_id -> auto-creates conversation
    res1 = await ac.post(
        "/ask",
        json={"text": "Vượt đèn đỏ xe máy phạt bao nhiêu?", "user_id": "user_1"},
    )
    assert res1.status_code == 200
    data1 = res1.json()
    conv_id = data1["conversation_id"]
    assert conv_id.startswith("conv_")
    assert data1["message_id"]
    assert data1["answer"] == "Trả lời cho: Vượt đèn đỏ xe máy phạt bao nhiêu?"
    assert data1["rewritten_query"] == "Vượt đèn đỏ xe máy phạt bao nhiêu?"
    assert len(data1["context"]) == 1
    assert fake_bot.calls[0]["history"] == []

    # 2. POST /ask with existing conversation_id -> loads history from MongoDB
    res2 = await ac.post(
        "/ask",
        json={
            "text": "Nếu không có bằng lái thì phạt thêm bao nhiêu?",
            "conversation_id": conv_id,
            "history_limit": 6,
        },
    )
    assert res2.status_code == 200
    data2 = res2.json()
    assert data2["conversation_id"] == conv_id
    assert len(fake_bot.calls[1]["history"]) == 2
    assert fake_bot.calls[1]["history"][0]["role"] == "user"
    assert fake_bot.calls[1]["history"][1]["role"] == "assistant"
    assert "[Rewritten with 2 turns]" in data2["rewritten_query"]

    # 3. GET /conversations/{conversation_id} -> returns conversation + 4 messages
    detail_res = await ac.get(f"/conversations/{conv_id}")
    assert detail_res.status_code == 200
    detail = detail_res.json()
    assert detail["message_count"] == 4
    assert len(detail["messages"]) == 4
    assert [m["role"] for m in detail["messages"]] == ["user", "assistant", "user", "assistant"]
    assert detail["messages"][1]["sources"][0]["source"] == "Nghi_dinh_168_2024.pdf"

    # 4. GET /conversations/{conversation_id}/search?q=...
    search_res = await ac.get(f"/conversations/{conv_id}/search", params={"q": "đèn đỏ"})
    assert search_res.status_code == 200
    search_data = search_res.json()
    assert search_data["total"] >= 1
    assert any("đèn đỏ" in m["content"] for m in search_data["items"])

    # 5. PATCH /conversations/{conversation_id}
    patch_res = await ac.patch(
        f"/conversations/{conv_id}",
        json={"title": "Mức phạt vượt đèn đỏ 2026", "is_archived": True},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["title"] == "Mức phạt vượt đèn đỏ 2026"
    assert patch_res.json()["is_archived"] is True

    # 6. GET /conversations (archived excluded by default, included when flag set)
    list_default = await ac.get("/conversations", params={"user_id": "user_1"})
    assert list_default.status_code == 200
    assert list_default.json()["total"] == 0

    list_all = await ac.get(
        "/conversations", params={"user_id": "user_1", "include_archived": True}
    )
    assert list_all.status_code == 200
    assert list_all.json()["total"] == 1

    # 7. DELETE /conversations/{conversation_id} -> removes conversation and messages
    del_res = await ac.delete(f"/conversations/{conv_id}")
    assert del_res.status_code == 200
    assert del_res.json() == {"deleted": True}
    assert await db["messages"].count_documents({"conversation_id": conv_id}) == 0
    assert (await ac.get(f"/conversations/{conv_id}")).status_code == 404


@pytest.mark.asyncio
async def test_create_list_pagination_and_error_cases(api_client):
    ac, _, _ = api_client

    # Create 3 conversations explicitly
    ids = []
    for i in range(3):
        res = await ac.post(
            "/conversations",
            json={"title": f"Phiên {i}", "user_id": "u_page"},
        )
        assert res.status_code == 201
        ids.append(res.json()["conversation_id"])

    page1 = await ac.get("/conversations", params={"user_id": "u_page", "limit": 2, "skip": 0})
    assert page1.status_code == 200
    assert page1.json()["total"] == 3
    assert len(page1.json()["items"]) == 2

    page2 = await ac.get("/conversations", params={"user_id": "u_page", "limit": 2, "skip": 2})
    assert page2.status_code == 200
    assert len(page2.json()["items"]) == 1

    # Error cases
    assert (await ac.post("/ask", json={"text": "test", "conversation_id": "conv_missing"})).status_code == 404
    assert (await ac.patch(f"/conversations/{ids[0]}", json={})).status_code == 400
    assert (await ac.delete("/conversations/conv_missing")).status_code == 404


@pytest.mark.asyncio
async def test_long_conversation_triggers_summary(api_client):
    ac, db, fake_bot = api_client

    create_res = await ac.post("/conversations", json={"title": "Hội thoại dài"})
    conv_id = create_res.json()["conversation_id"]

    # Send enough turns to exceed SUMMARIZE_THRESHOLD (12 messages = 7 turns -> 14 messages)
    turns = (SUMMARIZE_THRESHOLD // 2) + 1
    for i in range(turns):
        res = await ac.post("/ask", json={"text": f"Câu hỏi số {i}", "conversation_id": conv_id})
        assert res.status_code == 200

    # BackgroundTasks in ASGITransport executes before response/after request; verify summary saved
    conv_doc = await mongo_db.get_conversation(db, conv_id)
    assert conv_doc is not None
    assert conv_doc["message_count"] == turns * 2
    assert conv_doc["summary"] == "Tóm tắt: người dùng hỏi nhiều lượt về luật giao thông."
    fake_bot.llm_client.summarize_history.assert_called()
