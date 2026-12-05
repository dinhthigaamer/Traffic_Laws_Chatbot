import logging
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

import dotenv
import uvicorn
from fastapi import BackgroundTasks, FastAPI, HTTPException, Query, Request, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from motor.motor_asyncio import AsyncIOMotorDatabase
from pydantic import BaseModel, Field

from . import db as mongo_db
from .chatbot import ChatbotRAG

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Cấu hình
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"
FRONTEND_DIST_DIR = FRONTEND_DIR / "dist"
SUMMARIZE_THRESHOLD = 12
RECENT_KEEP_COUNT = 6

# Load .env theo đường dẫn tuyệt đối, không phụ thuộc thư mục đang chạy lệnh
dotenv.load_dotenv(BASE_DIR / ".env")


def load_config() -> dict:
    config = {
        "gemini_api_key": os.getenv("GEMINI_API_KEY"),
        "db_url": os.getenv("DB_URL"),
        "db_collection_name": os.getenv("DB_COLLECTION_NAME"),
        "db_api_key": os.getenv("DB_API_KEY"),
        "document_path": BASE_DIR / os.getenv("DOCUMENT_PATH", str(BASE_DIR / "documents")),
        "mongodb_uri": os.getenv("MONGODB_URI", "mongodb://localhost:27017"),
        "mongodb_db_name": os.getenv("MONGODB_DB_NAME", "rag_traffic_law"),
    }

    required = ["gemini_api_key", "db_url", "db_collection_name"]
    missing = [key for key in required if not config[key]]
    if missing:
        raise RuntimeError(f"Thiếu biến môi trường bắt buộc: {', '.join(missing)}")

    return config


# ---------------------------------------------------------------------------
# Vòng đời ứng dụng: khởi tạo ChatbotRAG & MongoDB một lần khi server khởi động
# ---------------------------------------------------------------------------
@asynccontextmanager
async def lifespan(app: FastAPI):
    config = load_config()
    logger.info("Đang khởi tạo ChatbotRAG...")
    app.state.chatbot = ChatbotRAG(args=config)
    logger.info("ChatbotRAG đã sẵn sàng")

    logger.info("Đang kết nối MongoDB...")
    app.state.mongo_client = mongo_db.create_mongo_client(config["mongodb_uri"])
    app.state.mongo_db = app.state.mongo_client[config["mongodb_db_name"]]
    await mongo_db.ensure_indexes(app.state.mongo_db)
    logger.info("MongoDB đã sẵn sàng (%s)", config["mongodb_db_name"])

    yield

    logger.info("Đang đóng kết nối MongoDB...")
    app.state.mongo_client.close()
    logger.info("Server đang tắt")


app = FastAPI(title="RAG Chatbot API", lifespan=lifespan)


def get_db(request: Request) -> AsyncIOMotorDatabase:
    db = getattr(request.app.state, "mongo_db", None)
    if db is None:
        raise HTTPException(status_code=503, detail="Cơ sở dữ liệu chưa sẵn sàng")
    return db


async def summarize_conversation_task(
    db: AsyncIOMotorDatabase,
    chatbot: ChatbotRAG,
    conversation_id: str,
) -> None:
    """Summarize older messages into conversations.summary when history grows long."""
    try:
        conv = await mongo_db.get_conversation(db, conversation_id)
        if not conv:
            return
        all_messages = await mongo_db.list_messages(db, conversation_id, limit=200, skip=0)
        if len(all_messages) <= RECENT_KEEP_COUNT:
            return
        older_messages = all_messages[:-RECENT_KEEP_COUNT]
        new_summary = await run_in_threadpool(
            chatbot.llm_client.summarize_history,
            conv.get("summary"),
            older_messages,
        )
        if new_summary:
            await db["conversations"].update_one(
                {"conversation_id": conversation_id},
                {"$set": {"summary": new_summary, "updated_at": mongo_db.utc_now()}},
            )
    except Exception:
        logger.exception("Lỗi khi tóm tắt hội thoại %s", conversation_id)


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------
class Question(BaseModel):
    text: str = Field(..., min_length=1, max_length=4000)
    conversation_id: Optional[str] = None
    history_limit: int = Field(6, ge=0, le=20)
    user_id: Optional[str] = None


class CreateConversationRequest(BaseModel):
    title: Optional[str] = Field(None, max_length=200)
    user_id: Optional[str] = Field(None, max_length=128)


class UpdateConversationRequest(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    is_archived: Optional[bool] = None


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
@app.get("/", include_in_schema=False)
async def home():
    dist_index = FRONTEND_DIST_DIR / "index.html"
    index_file = dist_index if dist_index.exists() else FRONTEND_DIR / "index.html"
    if not index_file.exists():
        raise HTTPException(status_code=404, detail="Không tìm thấy giao diện frontend")
    return FileResponse(index_file)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/conversations", status_code=status.HTTP_201_CREATED)
async def create_conversation(body: CreateConversationRequest, request: Request):
    db = get_db(request)
    return await mongo_db.create_conversation(db, title=body.title, user_id=body.user_id)


@app.get("/conversations")
async def list_conversations(
    request: Request,
    user_id: Optional[str] = None,
    include_archived: bool = False,
    limit: int = Query(20, ge=1, le=100),
    skip: int = Query(0, ge=0),
):
    db = get_db(request)
    items, total = await mongo_db.list_conversations(
        db,
        user_id=user_id,
        include_archived=include_archived,
        limit=limit,
        skip=skip,
    )
    return {"items": items, "total": total}


@app.get("/conversations/{conversation_id}")
async def get_conversation_detail(
    conversation_id: str,
    request: Request,
    limit: int = Query(50, ge=1, le=200),
    skip: int = Query(0, ge=0),
):
    db = get_db(request)
    conv = await mongo_db.get_conversation(db, conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Không tìm thấy cuộc trò chuyện")
    messages = await mongo_db.list_messages(db, conversation_id, limit=limit, skip=skip)
    return {**conv, "messages": messages}


@app.patch("/conversations/{conversation_id}")
async def patch_conversation(
    conversation_id: str,
    body: UpdateConversationRequest,
    request: Request,
):
    if body.title is None and body.is_archived is None:
        raise HTTPException(status_code=400, detail="Cần cung cấp ít nhất một trường để cập nhật")
    db = get_db(request)
    updated = await mongo_db.update_conversation(
        db,
        conversation_id,
        title=body.title,
        is_archived=body.is_archived,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Không tìm thấy cuộc trò chuyện")
    return updated


@app.delete("/conversations/{conversation_id}")
async def remove_conversation(conversation_id: str, request: Request):
    db = get_db(request)
    deleted = await mongo_db.delete_conversation(db, conversation_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Không tìm thấy cuộc trò chuyện")
    return {"deleted": True}


@app.get("/conversations/{conversation_id}/search")
async def search_conversation_messages(
    conversation_id: str,
    request: Request,
    q: str = Query(..., min_length=1),
    limit: int = Query(10, ge=1, le=50),
):
    db = get_db(request)
    conv = await mongo_db.get_conversation(db, conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Không tìm thấy cuộc trò chuyện")
    items = await mongo_db.search_messages(db, conversation_id, query_text=q.strip(), limit=limit)
    return {
        "conversation_id": conversation_id,
        "query": q,
        "items": items,
        "total": len(items),
    }


@app.post("/ask")
async def get_answer(
    quest: Question,
    request: Request,
    background_tasks: BackgroundTasks,
):
    text = quest.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Câu hỏi không được để trống")

    db = get_db(request)
    chatbot: ChatbotRAG = request.app.state.chatbot

    # 1. Lấy hoặc tạo conversation và truy vấn N tin nhắn gần nhất từ MongoDB
    if quest.conversation_id:
        conv = await mongo_db.get_conversation(db, quest.conversation_id)
        if not conv:
            raise HTTPException(status_code=404, detail="Không tìm thấy cuộc trò chuyện")
        history = await mongo_db.get_recent_messages(
            db, quest.conversation_id, limit=quest.history_limit
        )
        summary = conv.get("summary")
        conversation_id = quest.conversation_id
    else:
        auto_title = text[:50] if len(text) <= 50 else f"{text[:47]}..."
        conv = await mongo_db.create_conversation(
            db, title=auto_title, user_id=quest.user_id
        )
        conversation_id = conv["conversation_id"]
        history = []
        summary = None

    # 2-4. Chạy pipeline RAG (query rewrite -> HyDE/retrieve/rerank -> generate answer)
    start_time = time.perf_counter()
    try:
        result = await run_in_threadpool(
            chatbot.generate_answer, text, history, summary
        )
    except Exception:
        logger.exception("Lỗi khi tạo câu trả lời")
        raise HTTPException(status_code=500, detail="Không thể xử lý câu hỏi lúc này")

    latency_ms = int((time.perf_counter() - start_time) * 1000)

    if isinstance(result, dict):
        answer = result.get("answer") or ""
        rewritten_query = result.get("rewritten_query") or text
        sources = result.get("context") or []
    else:
        answer = str(result or "")
        rewritten_query = text
        sources = []

    # 5. Lưu user message & assistant message vào MongoDB, cập nhật conversation
    message_id, new_count = await mongo_db.save_exchange(
        db=db,
        conversation_id=conversation_id,
        user_content=text,
        assistant_content=answer,
        rewritten_query=rewritten_query,
        sources=sources,
        latency_ms=latency_ms,
    )

    if new_count > SUMMARIZE_THRESHOLD:
        background_tasks.add_task(
            summarize_conversation_task, db, chatbot, conversation_id
        )

    return {
        "conversation_id": conversation_id,
        "message_id": message_id,
        "answer": answer,
        "rewritten_query": rewritten_query,
        "context": sources,
    }


# Serve toàn bộ frontend (đặt cuối cùng để không đè lên các route phía trên)
static_dir = FRONTEND_DIST_DIR if FRONTEND_DIST_DIR.exists() else FRONTEND_DIR
if static_dir.exists():
    app.mount("/static", StaticFiles(directory=static_dir), name="static")


if __name__ == "__main__":
    uvicorn.run("backend.main:app", host="0.0.0.0", port=8000, reload=True)
