# RAG chatbot luật giao thông

Chatbot web chạy cục bộ, tìm các đoạn liên quan trong `Luật giao thông.pdf` trước khi trả lời. Có thể dùng bất kỳ API tương thích OpenAI để tổng hợp câu trả lời grounded.

## Chạy

```bash
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Mở http://127.0.0.1:8000. Nếu không cấu hình mô hình, ứng dụng vẫn chạy ở chế độ trích đoạn tìm được.

## Cấu hình LLM nhẹ với Ollama (khuyến nghị để test)

```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama pull qwen2.5:1.5b
cp .env.example .env
python app.py
```

`qwen2.5:1.5b` chỉ khoảng 1.5B tham số, phù hợp máy cá nhân và hỗ trợ tiếng Việt. Giữ Ollama đang chạy trong lúc dùng chatbot. Ứng dụng tự đọc `.env` và gọi API tương thích OpenAI của Ollama.

## Dùng API cloud (tuỳ chọn)

```bash
export OPENAI_API_KEY="your-key"
export OPENAI_MODEL="gpt-4o-mini"
unset OPENAI_BASE_URL
python app.py
```

Có thể đổi PDF bằng biến môi trường `RAG_PDF=/path/to/file.pdf`.
# RAG-chatbot
# RAG-chatbot
