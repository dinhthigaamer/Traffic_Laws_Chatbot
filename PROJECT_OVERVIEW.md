# Mô tả dự án RAG Chatbot Luật Giao Thông

Dự án xây dựng hệ thống **Retrieval-Augmented Generation (RAG)** hỗ trợ hỏi đáp văn bản pháp luật giao thông tiếng Việt dựa trên kho tài liệu PDF.

Hiện tại, mã nguồn trong repository gồm **2 nhánh triển khai song song**:
1. **Hệ thống Backend FastAPI + Frontend Web (`backend/` & `frontend/`)**: Kiến trúc RAG nâng cao sử dụng Hybrid Search (Vector Search với Qdrant + BM25), Reranker, kỹ thuật HyDE và Google Gemini.
2. **Phiên bản tối giản độc lập (`app.py`)**: Server HTTP thuần Python dùng TF-IDF và API tương thích OpenAI (hoặc trả về trích đoạn trực tiếp khi chưa cấu hình LLM).

---

## 1. Cấu trúc thư mục

```text
rag/
├── app.py                     # Server RAG tối giản (HTTP server thuần + TF-IDF + OpenAI-compatible API)
├── README.md                  # Hướng dẫn chạy nhanh cho app.py
├── requirements.txt           # Thư viện tối thiểu (pypdf>=5.0.0)
├── test.py                    # Script thử nghiệm luồng StateGraph với LangGraph
├── chunks.json                # Dữ liệu các đoạn văn bản đã được chunk
├── documents/                 # Thư mục chứa các file PDF luật giao thông nguồn
├── models/                    # Cache cục bộ của mô hình embedding (AITeamVN/Vietnamese_Embedding)
├── backend/
│   ├── main.py                # FastAPI app chính, cấu hình env, lifespan và các API endpoints
│   ├── run.py                 # Script khởi chạy uvicorn
│   ├── chatbot.py             # Lớp ChatbotRAG điều phối toàn bộ pipeline RAG
│   ├── models/
│   │   └── doc.py             # Dataclass Doc và RetrieveResult
│   ├── chunker/
│   │   └── chunking.py        # Cắt văn bản PDF (RecursiveCharacterTextSplitter) và đẩy vector lên Qdrant
│   ├── retriver/
│   │   ├── retriver.py        # BaseSearcher, VectorSearcher (Qdrant), BM25Searcher, Retriever
│   │   └── reranker.py        # Reranker sử dụng CrossEncoder (Qwen/Qwen3-Reranker-0.6B)
│   └── llm/
│       ├── llm.py             # GeminiClient giao tiếp với Google GenAI SDK
│       ├── init_promt.py      # Lớp InitPrompt định dạng prompt kèm context
│       └── promts.py          # Các template prompt tiếng Việt
└── frontend/
    ├── index.html             # Giao diện web "Đối Chiếu"
    ├── style.css              # CSS giao diện dark theme, responsive
    └── script.js              # Logic gọi POST /ask, hiển thị câu trả lời và trích dẫn tương tác
```

---

## 2. Kiến trúc & Luồng xử lý chính (`backend/` + `frontend/`)

### 2.1. Khởi tạo hệ thống (`backend/main.py` & `backend/chatbot.py`)
Khi FastAPI khởi động (`lifespan`), hệ thống đọc biến môi trường từ `.env` (`GEMINI_API_KEY`, `DB_URL`, `DB_COLLECTION_NAME`, `DB_API_KEY`, `DOCUMENT_PATH`) và khởi tạo một instance `ChatbotRAG` duy nhất:
1. **Chunking & Indexing (`backend/chunker/chunking.py`)**:
   - Đọc nội dung file PDF bằng `pypdf.PdfReader`.
   - Chia nhỏ văn bản theo thuật toán đệ quy `RecursiveCharacterTextSplitter` (`chunk_size=1024`, `overlap=100`).
   - Lưu danh sách chunk ra `chunks.json`.
   - Sinh vector embedding (1024 chiều) bằng `SentenceTransformer("AITeamVN/Vietnamese_Embedding", cache_folder="./models")` và `upsert` vào Qdrant (`Distance.COSINE`).
2. **Khởi tạo bộ truy hồi (`backend/retriver/retriver.py`)**:
   - `VectorSearcher`: Truy vấn top 5 đoạn tương đồng ngữ nghĩa từ Qdrant.
   - `BM25Searcher`: Xây dựng chỉ mục `BM25Okapi` (thư viện `rank_bm25`) từ `chunks.json` để tìm kiếm theo từ khóa (top 5).
   - `Retriever`: Gộp kết quả từ danh sách các `BaseSearcher`.
3. **Khởi tạo bộ xếp hạng lại (`backend/retriver/reranker.py`)**:
   - `Reranker`: Dùng `CrossEncoder("Qwen/Qwen3-Reranker-0.6B")` để chấm điểm lại và chọn ra `top_n=5` đoạn phù hợp nhất.
4. **Khởi tạo LLM (`backend/llm/llm.py`)**:
   - `GeminiClient`: Sử dụng `google.genai.Client` với model `gemini-3.8-flash` và prompt tiếng Việt yêu cầu trả lời bám sát context (`backend/llm/promts.py`).

### 2.2. Luồng hỏi đáp (`ChatbotRAG.generate_answer`)
Hệ thống áp dụng kỹ thuật **HyDE (Hypothetical Document Embeddings)**:
1. Nhận câu hỏi `query_text` từ endpoint `POST /ask`.
2. Gọi LLM sinh một câu trả lời giả định (`hypothetical_answer`) với `context=[]`.
3. Dùng `hypothetical_answer` để truy hồi (`Retriever.retrieve`) và xếp hạng lại (`Reranker.rerank`) các đoạn văn bản liên quan.
4. Truyền `query_text` ban đầu cùng `top_n` đoạn context đã lọc vào `GeminiClient.generate_response` để sinh câu trả lời cuối cùng.
5. Trả về JSON gồm `answer` và `context`.

### 2.3. Giao diện người dùng (`frontend/`)
- Giao diện web **"Đối Chiếu"** phục vụ trực tiếp từ FastAPI tại `GET /` (tài nguyên tĩnh tại `/static`).
- Gửi câu hỏi qua `POST /ask` với payload `{"text": "..."}`.
- Hiển thị câu trả lời bên khung chat chính và danh sách các đoạn trích được truy hồi ở sidebar bên trái; hỗ trợ click vào ký hiệu trích dẫn `[n]` trong câu trả lời để cuộn và làm nổi bật đoạn trích tương ứng.

---

## 3. Phiên bản tối giản (`app.py`)

`app.py` là một script độc lập sử dụng `http.server.ThreadingHTTPServer`:
- **Đọc & Chunk PDF**: Dùng `pypdf` đọc file theo biến `RAG_PDF` (mặc định `Luật giao thông.pdf`), cắt đoạn `CHUNK_SIZE=900`, `CHUNK_OVERLAP=150`.
- **Truy hồi**: Tự cài đặt chấm điểm TF-IDF (`Retriever.search`) theo từng từ khóa.
- **Sinh câu trả lời**:
  - Nếu có `OPENAI_API_KEY`: gọi endpoint `/chat/completions` (hỗ trợ Ollama hoặc OpenAI qua `OPENAI_BASE_URL`, `OPENAI_MODEL`).
  - Nếu không cấu hình API key: trả về trực tiếp tối đa 2 đoạn trích liên quan nhất kèm số trang.
- **Giao diện**: Nhúng sẵn HTML/CSS/JS tối giản tại `/`, gọi API `POST /api/chat`.

---

## 4. API Endpoints (`backend/main.py`)

| Method | Path | Mô tả |
| :--- | :--- | :--- |
| `GET` | `/` | Trả về trang giao diện `frontend/index.html` |
| `GET` | `/health` | Kiểm tra trạng thái server (`{"status": "ok"}`) |
| `POST` | `/ask` | Nhận `{"text": "<câu hỏi>"}` (1–4000 ký tự) và trả về kết quả từ `ChatbotRAG.generate_answer` |
| `GET` | `/static/*` | Phục vụ file tĩnh (`style.css`, `script.js`) |

---

## 5. Biến môi trường cần thiết

### Cho `backend/` (`.env`)
- `GEMINI_API_KEY`: API key của Google Gemini (bắt buộc)
- `DB_URL`: URL kết nối Qdrant (bắt buộc)
- `DB_COLLECTION_NAME`: Tên collection trong Qdrant (bắt buộc)
- `DB_API_KEY`: API key của Qdrant (tùy chọn)
- `DOCUMENT_PATH`: Đường dẫn thư mục chứa tài liệu PDF (mặc định `documents`)

### Cho `app.py`
- `RAG_PDF`: Đường dẫn file PDF nguồn
- `HOST`, `PORT`: Địa chỉ và cổng server (mặc định `127.0.0.1:8000`)
- `OPENAI_API_KEY`, `OPENAI_BASE_URL`, `OPENAI_MODEL`: Cấu hình LLM tương thích OpenAI (tùy chọn)

---

## 6. Ghi chú kỹ thuật trong mã nguồn hiện tại

Qua kiểm tra mã nguồn, có một số điểm đang hoàn thiện hoặc cần lưu ý khi chạy `backend/`:
- `requirements.txt` hiện mới liệt kê `pypdf>=5.0.0` (cho `app.py`), chưa bao gồm các gói của `backend/` (`fastapi`, `uvicorn`, `python-dotenv`, `google-genai`, `sentence-transformers`, `qdrant-client`, `rank-bm25`, `langchain-text-splitters`, `transformers`, `pydantic`).
- `backend/run.py` đang trỏ tới `"backend.app:app"` trong khi file FastAPI chính là `backend/main.py` (`backend.main:app`).
- `backend/llm/init_promt.py` đang import `from promts import ...` thay vì relative import `from .promts import ...`.
- `backend/retriver/retriver.py` truyền tham số `score=...` khi khởi tạo `Doc(...)`, trong khi `Doc` ở `backend/models/doc.py` định nghĩa các trường `(text, source, metadata)`.
- `backend/retriver/reranker.py` khởi tạo `RetrieveResult(scores[i], docs[i])` ngược thứ tự với định nghĩa `RetrieveResult(doc, score)` và tham số hàm `rerank(..., docs=...)` khác tên `candidates=...` lúc gọi ở `backend/chatbot.py`.
- `backend/chunker/chunking.py` đang duyệt `os.listdir(".")` thay vì `self.document_path`.
