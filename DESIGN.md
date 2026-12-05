# Thiết kế Database MongoDB Local & API Backend cho Chức năng Truy vấn Lịch sử Chat

Tài liệu này mô tả thiết kế cơ sở dữ liệu MongoDB local và các API FastAPI bổ sung cho hệ thống RAG Chatbot Luật Giao Thông (`backend/`), nhằm lưu trữ và truy vấn lịch sử hội thoại mỗi khi trả lời câu hỏi của người dùng.

---

## 1. Kiến trúc luồng xử lý RAG có lịch sử chat

Hiện tại `POST /ask` xử lý độc lập từng câu hỏi (`stateless`). Khi tích hợp lịch sử hội thoại, mỗi lượt hỏi đáp sẽ đi qua 5 bước:

```text
User Question + conversation_id
   │
   ▼
[1. Truy vấn MongoDB] Lấy N tin nhắn gần nhất (vd: 6–10 turns) + summary (nếu có)
   │
   ▼
[2. Query Rewriting] Nếu có history, dùng LLM viết lại câu hỏi hiện tại thành câu hỏi độc lập
   │                 (VD: "Mức phạt lỗi này?" -> "Mức phạt lỗi vượt đèn đỏ đối với xe máy?")
   ▼
[3. RAG Pipeline]    HyDE -> Retriever (Qdrant + BM25) -> Reranker (trên câu hỏi đã rewrite)
   │
   ▼
[4. Generate Answer] Truyền (history + context từ Qdrant/BM25 + câu hỏi gốc) vào GeminiClient
   │
   ▼
[5. Lưu MongoDB]     Lưu message user + message assistant (kèm sources, rewritten_query) & cập nhật conversation
```

---

## 2. Thiết kế Database MongoDB Local

Sử dụng driver bất đồng bộ **`motor`** (tương thích `async/await` của FastAPI).

### 2.1. Biến môi trường bổ sung (`.env`)

```env
MONGODB_URI=mongodb://localhost:27017
MONGODB_DB_NAME=rag_traffic_law
```

### 2.2. Cấu trúc Collections

Tách thành **2 collections** (`conversations` và `messages`) thay vì nhúng toàn bộ mảng tin nhắn vào một document để tránh giới hạn kích thước 16MB của MongoDB, dễ phân trang và tối ưu tốc độ đọc N tin nhắn gần nhất.

#### Collection `conversations`
Lưu thông tin phiên trò chuyện và ngữ cảnh tóm tắt dài hạn.

```json
{
  "_id": "ObjectId('...')",
  "conversation_id": "conv_9f8a7b6c5d4e",
  "user_id": "anon_or_user_123",
  "title": "Hỏi về mức phạt vượt đèn đỏ xe máy",
  "summary": "Người dùng đang hỏi về quy định xử phạt vi phạm tín hiệu đèn giao thông...",
  "message_count": 6,
  "is_archived": false,
  "last_message_at": "2026-12-05T09:35:00Z",
  "created_at": "2026-12-05T09:30:00Z",
  "updated_at": "2026-12-05T09:35:00Z"
}
```

#### Collection `messages`
Lưu từng lượt hỏi/đáp và trích dẫn (`sources`) tương thích với `backend/models/doc.py` và `parseResponse()` trong `frontend/script.js`.

```json
{
  "_id": "ObjectId('...')",
  "conversation_id": "conv_9f8a7b6c5d4e",
  "role": "assistant",
  "content": "Theo quy định tại Điều 7...",
  "rewritten_query": "Mức phạt đối với hành vi không chấp hành hiệu lệnh của đèn tín hiệu giao thông đối với xe mô tô, xe gắn máy là bao nhiêu?",
  "sources": [
    {
      "text": "Điều 7. Xử phạt người điều khiển xe mô tô, xe gắn máy...",
      "source": "Nghi_dinh_168_2024.pdf",
      "score": 0.92,
      "metadata": { "page": 12, "chunk_id": 45 }
    }
  ],
  "latency_ms": 1420,
  "created_at": "2026-12-05T09:35:00Z"
}
```

> **Ghi chú:**
> - `role` có giá trị `"user"` hoặc `"assistant"`.
> - Với `role: "user"`, trường `sources` để mảng rỗng `[]` (hoặc bỏ qua); `rewritten_query` lưu lại câu hỏi đã chuẩn hóa ngữ cảnh để phục vụ debug/đánh giá truy hồi.

### 2.3. Indexes cần tạo khi khởi động (`lifespan`)

| Collection | Index | Mục đích |
| :--- | :--- | :--- |
| `conversations` | `{ "conversation_id": 1 }` (`unique: true`) | Tra cứu nhanh phiên chat theo ID công khai |
| `conversations` | `{ "user_id": 1, "is_archived": 1, "last_message_at": -1 }` | Lấy danh sách đoạn chat của user, mới nhất lên đầu |
| `messages` | `{ "conversation_id": 1, "created_at": -1 }` | Truy vấn N tin nhắn gần nhất mỗi lần trả lời (`sort` + `limit`) |
| `messages` | `{ "content": "text" }` *(tùy chọn)* | Hỗ trợ tìm kiếm từ khóa trong lịch sử đoạn chat |

---

## 3. Thiết kế API Backend (FastAPI)

Các endpoint được thiết kế trong `backend/main.py` theo hướng **tương thích ngược** với frontend hiện tại (`POST /ask`).

### 3.1. Bảng tổng hợp Endpoints

| Method | Path | Mô tả |
| :--- | :--- | :--- |
| `POST` | `/conversations` | Tạo đoạn chat mới |
| `GET` | `/conversations` | Lấy danh sách các đoạn chat (có phân trang) |
| `GET` | `/conversations/{conversation_id}` | Lấy chi tiết đoạn chat + lịch sử tin nhắn |
| `PATCH` | `/conversations/{conversation_id}` | Đổi tiêu đề (`title`) hoặc lưu trữ (`is_archived`) |
| `DELETE` | `/conversations/{conversation_id}` | Xóa đoạn chat và toàn bộ `messages` thuộc về nó |
| `POST` | `/ask` | Gửi câu hỏi kèm `conversation_id` (nếu bỏ trống sẽ tự tạo conversation mới) |
| `GET` | `/conversations/{conversation_id}/search` | Tìm kiếm câu hỏi/câu trả lời cũ trong đoạn chat theo từ khóa `?q=...` |

---

### 3.2. Chi tiết Request / Response

#### A. `POST /ask` (Nâng cấp từ endpoint hiện có)
- **Request Body:**
  ```json
  {
    "text": "Nếu không có bằng lái thì phạt thêm bao nhiêu?",
    "conversation_id": "conv_9f8a7b6c5d4e",
    "history_limit": 6
  }
  ```
  - `text` (`str`, bắt buộc, 1–4000 ký tự): Câu hỏi hiện tại của người dùng.
  - `conversation_id` (`Optional[str]`): Nếu `null`, backend tự tạo một `conversation` mới (lấy ~50 ký tự đầu của `text` làm `title`).
  - `history_limit` (`int`, mặc định `6`, tối đa `20`): Số tin nhắn gần nhất lấy từ MongoDB để đưa vào ngữ cảnh.

- **Response Body (`200 OK`):**
  ```json
  {
    "conversation_id": "conv_9f8a7b6c5d4e",
    "message_id": "67517a2c...",
    "answer": "Theo quy định tại...",
    "rewritten_query": "Mức phạt bổ sung khi điều khiển xe máy vượt đèn đỏ mà không có giấy phép lái xe là bao nhiêu?",
    "context": [
      {
        "text": "...",
        "source": "Nghi_dinh_168_2024.pdf",
        "score": 0.89,
        "metadata": { "page": 15 }
      }
    ]
  }
  ```
  > Vẫn giữ nguyên 2 key `answer` và `context` ở root JSON nên `frontend/script.js` hiện tại vẫn hoạt động bình thường ngay cả khi chưa nâng cấp UI đa phiên.

#### B. `POST /conversations`
- **Request Body:**
  ```json
  {
    "title": "Tư vấn luật đường bộ",
    "user_id": "anon_123"
  }
  ```
  *(Cả hai trường đều tùy chọn).*
- **Response (`201 Created`):** Trả về object `conversation` vừa tạo với `conversation_id`.

#### C. `GET /conversations`
- **Query params:** `user_id` (tùy chọn), `include_archived=false`, `limit=20`, `skip=0`.
- **Response (`200 OK`):**
  ```json
  {
    "items": [
      {
        "conversation_id": "conv_9f8a7b6c5d4e",
        "title": "Hỏi về mức phạt vượt đèn đỏ xe máy",
        "message_count": 6,
        "last_message_at": "2026-12-05T09:35:00Z"
      }
    ],
    "total": 12
  }
  ```

#### D. `GET /conversations/{conversation_id}`
- **Query params:** `limit=50`, `skip=0` (hoặc cursor `before` theo `created_at`).
- **Response (`200 OK`):**
  ```json
  {
    "conversation_id": "conv_9f8a7b6c5d4e",
    "title": "Hỏi về mức phạt vượt đèn đỏ xe máy",
    "summary": "...",
    "messages": [
      {
        "id": "...",
        "role": "user",
        "content": "Vượt đèn đỏ xe máy phạt bao nhiêu?",
        "created_at": "2026-12-05T09:30:00Z"
      },
      {
        "id": "...",
        "role": "assistant",
        "content": "Mức phạt từ...",
        "sources": [],
        "created_at": "2026-12-05T09:30:03Z"
      }
    ]
  }
  ```

#### E. `PATCH /conversations/{conversation_id}`
- **Request Body:**
  ```json
  {
    "title": "Mức phạt vượt đèn đỏ 2026",
    "is_archived": false
  }
  ```
- **Response (`200 OK`):** Trả về object `conversation` sau khi cập nhật.

#### F. `DELETE /conversations/{conversation_id}`
- Xóa bản ghi trong `conversations` và `delete_many({"conversation_id": conversation_id})` trong `messages`.
- **Response (`200 OK`):** `{"deleted": true}`

#### G. `GET /conversations/{conversation_id}/search`
- **Query params:** `q` (từ khóa tìm kiếm), `limit=10`.
- Truy vấn trên MongoDB Text Index `{ "content": "text" }` kết hợp lọc `conversation_id`.

---

## 4. Điểm cần cập nhật trong mã nguồn hiện tại khi triển khai

1. **`backend/main.py`**:
   - Trong `lifespan`: khởi tạo `AsyncIOMotorClient`, gắn `app.state.mongo_db`, gọi hàm tạo index lúc startup và đóng client khi shutdown.
   - Trong `/ask`: truy vấn `history` bất đồng bộ từ MongoDB → gọi `run_in_threadpool(chatbot.generate_answer, text, history)` → lưu kết quả vào MongoDB.
2. **`backend/chatbot.py`**:
   - Mở rộng `generate_answer(self, query_text: str, history: list[dict] | None = None)`:
     - Nếu `history` có dữ liệu, thêm bước rewrite `query_text` trước khi đưa vào HyDE + `Retriever` + `Reranker`.
     - Chuẩn hóa `top_n` (`RetrieveResult`) thành dict serializable (`text`, `source`, `score`, `metadata`) để vừa trả JSON vừa lưu MongoDB.
3. **`backend/llm/promts.py` & `backend/llm/init_promt.py`**:
   - Thêm `REWRITE_QUERY_PROMPT` (viết lại câu hỏi kèm lịch sử, giữ nguyên thuật ngữ pháp luật tiếng Việt).
   - Thêm `PROMPT_TEMPLATE_WITH_HISTORY` chứa `{history}`, `{context}`, `{question}` để Gemini trả lời mạch lạc giữa các lượt chat nhưng vẫn bám sát context pháp luật.
4. **Cơ chế xử lý hội thoại dài (tùy chọn mở rộng)**:
   - Khi `message_count` vượt ngưỡng (vd: `> 12` tin nhắn), chạy `FastAPI BackgroundTasks` để tóm tắt các tin nhắn cũ vào trường `conversations.summary`, giúp prompt luôn gọn token mà không mất ngữ cảnh đầu cuộc trò chuyện.
