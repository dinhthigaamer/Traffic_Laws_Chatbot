from datetime import datetime, timedelta, timezone
from typing import Any, Optional
from uuid import uuid4

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pymongo import ASCENDING, DESCENDING, TEXT


def utc_now() -> datetime:
    """Return the current UTC timezone-aware datetime."""
    return datetime.now(timezone.utc)


def generate_conversation_id() -> str:
    """Generate a public conversation identifier."""
    return f"conv_{uuid4().hex[:12]}"


def create_mongo_client(mongodb_uri: str) -> AsyncIOMotorClient:
    """Create an AsyncIOMotorClient configured with UTC-aware datetimes."""
    return AsyncIOMotorClient(mongodb_uri, tz_aware=True)


async def ensure_indexes(db: AsyncIOMotorDatabase) -> None:
    """Create required MongoDB indexes for conversations and messages collections."""
    conversations = db["conversations"]
    messages = db["messages"]

    await conversations.create_index(
        [("conversation_id", ASCENDING)],
        unique=True,
        name="idx_conversations_conversation_id",
    )
    await conversations.create_index(
        [("user_id", ASCENDING), ("is_archived", ASCENDING), ("last_message_at", DESCENDING)],
        name="idx_conversations_user_archived_last",
    )

    await messages.create_index(
        [("conversation_id", ASCENDING), ("created_at", DESCENDING)],
        name="idx_messages_conv_created_desc",
    )
    await messages.create_index(
        [("content", TEXT)],
        default_language="none",
        name="idx_messages_content_text",
    )


def serialize_conversation(doc: dict[str, Any]) -> dict[str, Any]:
    """Serialize a MongoDB conversation document into a JSON-safe dict."""
    return {
        "conversation_id": doc["conversation_id"],
        "user_id": doc.get("user_id"),
        "title": doc.get("title", ""),
        "summary": doc.get("summary"),
        "message_count": doc.get("message_count", 0),
        "is_archived": doc.get("is_archived", False),
        "last_message_at": doc.get("last_message_at"),
        "created_at": doc.get("created_at"),
        "updated_at": doc.get("updated_at"),
    }


def serialize_message(doc: dict[str, Any]) -> dict[str, Any]:
    """Serialize a MongoDB message document into a JSON-safe dict."""
    result: dict[str, Any] = {
        "id": str(doc["_id"]),
        "conversation_id": doc["conversation_id"],
        "role": doc["role"],
        "content": doc["content"],
        "created_at": doc.get("created_at"),
    }
    if doc.get("rewritten_query") is not None:
        result["rewritten_query"] = doc["rewritten_query"]
    if doc["role"] == "assistant" or "sources" in doc:
        result["sources"] = doc.get("sources", [])
    if doc.get("latency_ms") is not None:
        result["latency_ms"] = doc["latency_ms"]
    return result


async def create_conversation(
    db: AsyncIOMotorDatabase,
    title: Optional[str] = None,
    user_id: Optional[str] = None,
) -> dict[str, Any]:
    """Insert a new conversation document and return its serialized form."""
    now = utc_now()
    doc = {
        "conversation_id": generate_conversation_id(),
        "user_id": user_id,
        "title": (title or "Cuộc trò chuyện mới").strip() or "Cuộc trò chuyện mới",
        "summary": None,
        "message_count": 0,
        "is_archived": False,
        "last_message_at": now,
        "created_at": now,
        "updated_at": now,
    }
    await db["conversations"].insert_one(doc)
    return serialize_conversation(doc)


async def get_conversation(
    db: AsyncIOMotorDatabase, conversation_id: str
) -> Optional[dict[str, Any]]:
    """Fetch a single conversation by its public conversation_id."""
    doc = await db["conversations"].find_one({"conversation_id": conversation_id})
    return serialize_conversation(doc) if doc else None


async def list_conversations(
    db: AsyncIOMotorDatabase,
    user_id: Optional[str] = None,
    include_archived: bool = False,
    limit: int = 20,
    skip: int = 0,
) -> tuple[list[dict[str, Any]], int]:
    """List conversations with optional user filter, archive filter, and pagination."""
    query: dict[str, Any] = {}
    if user_id is not None:
        query["user_id"] = user_id
    if not include_archived:
        query["is_archived"] = False

    total = await db["conversations"].count_documents(query)
    cursor = (
        db["conversations"]
        .find(query)
        .sort("last_message_at", DESCENDING)
        .skip(skip)
        .limit(limit)
    )
    items = [serialize_conversation(doc) async for doc in cursor]
    return items, total


async def update_conversation(
    db: AsyncIOMotorDatabase,
    conversation_id: str,
    title: Optional[str] = None,
    is_archived: Optional[bool] = None,
) -> Optional[dict[str, Any]]:
    """Update title and/or is_archived for a conversation."""
    updates: dict[str, Any] = {"updated_at": utc_now()}
    if title is not None:
        updates["title"] = title.strip()
    if is_archived is not None:
        updates["is_archived"] = is_archived

    doc = await db["conversations"].find_one_and_update(
        {"conversation_id": conversation_id},
        {"$set": updates},
        return_document=True,
    )
    return serialize_conversation(doc) if doc else None


async def delete_conversation(db: AsyncIOMotorDatabase, conversation_id: str) -> bool:
    """Delete a conversation and all its messages. Returns True if conversation existed."""
    res = await db["conversations"].delete_one({"conversation_id": conversation_id})
    if res.deleted_count == 0:
        return False
    await db["messages"].delete_many({"conversation_id": conversation_id})
    return True


async def get_recent_messages(
    db: AsyncIOMotorDatabase, conversation_id: str, limit: int = 6
) -> list[dict[str, Any]]:
    """Fetch up to `limit` most recent messages in chronological order."""
    if limit <= 0:
        return []
    cursor = (
        db["messages"]
        .find({"conversation_id": conversation_id})
        .sort([("created_at", DESCENDING), ("_id", DESCENDING)])
        .limit(limit)
    )
    docs = [serialize_message(doc) async for doc in cursor]
    docs.reverse()
    return docs


async def list_messages(
    db: AsyncIOMotorDatabase,
    conversation_id: str,
    limit: int = 50,
    skip: int = 0,
) -> list[dict[str, Any]]:
    """Fetch messages for a conversation in chronological order with pagination."""
    cursor = (
        db["messages"]
        .find({"conversation_id": conversation_id})
        .sort([("created_at", ASCENDING), ("_id", ASCENDING)])
        .skip(skip)
        .limit(limit)
    )
    return [serialize_message(doc) async for doc in cursor]


async def save_exchange(
    db: AsyncIOMotorDatabase,
    conversation_id: str,
    user_content: str,
    assistant_content: str,
    rewritten_query: Optional[str] = None,
    sources: Optional[list[dict[str, Any]]] = None,
    latency_ms: Optional[int] = None,
) -> tuple[str, int]:
    """Persist user and assistant messages and update conversation counters.

    Returns (assistant_message_id, new_message_count).
    """
    user_time = utc_now()
    assistant_time = user_time + timedelta(milliseconds=1)

    user_doc = {
        "conversation_id": conversation_id,
        "role": "user",
        "content": user_content,
        "rewritten_query": rewritten_query,
        "sources": [],
        "created_at": user_time,
    }
    assistant_doc = {
        "conversation_id": conversation_id,
        "role": "assistant",
        "content": assistant_content,
        "rewritten_query": rewritten_query,
        "sources": sources or [],
        "latency_ms": latency_ms,
        "created_at": assistant_time,
    }

    insert_res = await db["messages"].insert_many([user_doc, assistant_doc])
    assistant_id = str(insert_res.inserted_ids[1])

    updated_conv = await db["conversations"].find_one_and_update(
        {"conversation_id": conversation_id},
        {
            "$inc": {"message_count": 2},
            "$set": {
                "last_message_at": assistant_time,
                "updated_at": assistant_time,
            },
        },
        return_document=True,
    )
    new_count = updated_conv.get("message_count", 2) if updated_conv else 2
    return assistant_id, new_count


async def search_messages(
    db: AsyncIOMotorDatabase,
    conversation_id: str,
    query_text: str,
    limit: int = 10,
) -> list[dict[str, Any]]:
    """Search messages within a conversation using MongoDB text index."""
    cursor = (
        db["messages"]
        .find(
            {"conversation_id": conversation_id, "$text": {"$search": query_text}},
            {"score": {"$meta": "textScore"}},
        )
        .sort([("score", {"$meta": "textScore"}), ("created_at", DESCENDING)])
        .limit(limit)
    )
    return [serialize_message(doc) async for doc in cursor]
