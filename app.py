import json
import math
import os
import re
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.request import Request, urlopen

from pypdf import PdfReader


ROOT = Path(__file__).parent


def load_dotenv():
    env_file = ROOT / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


load_dotenv()
PDF_PATH = Path(os.getenv("RAG_PDF", ROOT / "Luật giao thông.pdf"))
HOST = os.getenv("HOST", "127.0.0.1")
PORT = int(os.getenv("PORT", "8000"))
CHUNK_SIZE = 900
CHUNK_OVERLAP = 150
TOKEN_RE = re.compile(r"\w+", re.UNICODE)


def tokenize(text):
    return TOKEN_RE.findall(text.lower())


def load_chunks(pdf_path):
    reader = PdfReader(str(pdf_path))
    chunks = []
    for page_number, page in enumerate(reader.pages, start=1):
        text = re.sub(r"\s+", " ", page.extract_text() or "").strip()
        if not text:
            continue
        start = 0
        while start < len(text):
            end = min(len(text), start + CHUNK_SIZE)
            chunk = text[start:end].strip()
            if len(chunk) >= 80:
                chunks.append({"page": page_number, "text": chunk})
            if end == len(text):
                break
            start = end - CHUNK_OVERLAP
    if not chunks:
        raise ValueError(f"No text could be extracted from {pdf_path}")
    return chunks


class Retriever:
    def __init__(self, chunks):
        self.chunks = chunks
        self.documents = [Counter(tokenize(item["text"])) for item in chunks]
        self.document_frequency = Counter()
        for document in self.documents:
            self.document_frequency.update(document.keys())
        self.total_documents = len(chunks)

    def search(self, query, limit=4):
        query_terms = tokenize(query)
        if not query_terms:
            return []
        query_frequency = Counter(query_terms)
        results = []
        for index, document in enumerate(self.documents):
            score = 0.0
            for term, query_count in query_frequency.items():
                if term not in document:
                    continue
                idf = math.log((self.total_documents + 1) / (self.document_frequency[term] + 1)) + 1
                score += idf * (1 + math.log(document[term])) * (1 + math.log(query_count))
            if score:
                results.append((score, index))
        results.sort(reverse=True)
        return [self.chunks[index] | {"score": round(score, 3)} for score, index in results[:limit]]


def model_answer(question, sources):
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return None
    endpoint = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/") + "/chat/completions"
    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    context = "\n\n".join(
        f"[Trang {source['page']}]\n{source['text']}" for source in sources
    )
    payload = {
        "model": model,
        "temperature": 0.1,
        "messages": [
            {
                "role": "system",
                "content": (
                    "Bạn là trợ lý hỏi đáp luật giao thông. Chỉ trả lời dựa trên nguồn được cung cấp. "
                    "Nếu nguồn không đủ thông tin, hãy nói rõ là không tìm thấy trong tài liệu. "
                    "Trả lời bằng tiếng Việt và luôn nêu trang nguồn khi phù hợp.\n\n"
                    f"NGUỒN:\n{context}"
                ),
            },
            {"role": "user", "content": question},
        ],
    }
    request = Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(request, timeout=45) as response:
        body = json.loads(response.read().decode("utf-8"))
    return body["choices"][0]["message"]["content"].strip()


def answer_question(question, retriever):
    sources = retriever.search(question)
    if not sources:
        return {
            "answer": "Tôi không tìm thấy nội dung liên quan trong tài liệu.",
            "sources": [],
        }
    answer = model_answer(question, sources)
    if not answer:
        excerpts = "\n\n".join(
            f"(Trang {source['page']}) {source['text']}" for source in sources[:2]
        )
        answer = (
            "Tôi chưa được cấu hình mô hình ngôn ngữ, nên đây là các đoạn liên quan "
            "nhất trong tài liệu:\n\n" + excerpts
        )
    return {
        "answer": answer,
        "sources": [{"page": source["page"], "score": source["score"]} for source in sources],
    }


HTML = """<!doctype html>
<html lang="vi">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Luật giao thông - RAG Chatbot</title>
<style>
body{font-family:system-ui,sans-serif;background:#f4f7fb;margin:0;color:#172033}
main{max-width:850px;margin:0 auto;padding:32px 16px}h1{margin-bottom:4px}
.sub{color:#627089}.chat{background:white;border-radius:14px;padding:20px;min-height:360px;box-shadow:0 4px 20px #17203312}
.msg{white-space:pre-wrap;line-height:1.55;margin:14px 0;padding:12px 16px;border-radius:12px;max-width:90%}
.user{background:#e4efff;margin-left:auto}.bot{background:#f1f3f6}
form{display:flex;gap:8px;margin-top:14px}input{flex:1;padding:13px;border:1px solid #ccd5e2;border-radius:9px;font-size:16px}
button{padding:0 20px;border:0;border-radius:9px;background:#1769e0;color:#fff;font-size:16px;cursor:pointer}
.sources{font-size:13px;color:#627089;margin-top:8px}
</style></head>
<body><main><h1>Luật giao thông</h1><div class="sub">RAG chatbot hỏi đáp dựa trên tài liệu PDF</div>
<section class="chat" id="chat"><div class="msg bot">Xin chào! Bạn muốn hỏi điều gì về luật giao thông?</div></section>
<form id="form"><input id="question" placeholder="Ví dụ: Mức phạt khi vượt đèn đỏ là gì?" autocomplete="off"><button>Gửi</button></form>
<p class="sub">Nguồn: Luật giao thông.pdf</p></main>
<script>
const form=document.querySelector('#form'), input=document.querySelector('#question'), chat=document.querySelector('#chat');
form.onsubmit=async(e)=>{e.preventDefault();const q=input.value.trim();if(!q)return;
chat.insertAdjacentHTML('beforeend',`<div class="msg user">${escapeHtml(q)}</div>`);input.value='';
const pending=document.createElement('div');pending.className='msg bot';pending.textContent='Đang tìm kiếm...';chat.append(pending);
try{const r=await fetch('/api/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({question:q})});
const data=await r.json();if(!r.ok)throw Error(data.error||'Lỗi máy chủ');pending.textContent=data.answer;
if(data.sources.length){const s=document.createElement('div');s.className='sources';s.textContent='Tham khảo trang: '+data.sources.map(x=>x.page).join(', ');pending.append(s);}
}catch(err){pending.textContent='Không thể xử lý câu hỏi: '+err.message;}chat.scrollTop=chat.scrollHeight;};
function escapeHtml(s){return s.replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#039;'}[c]));}
</script></body></html>"""


class Handler(BaseHTTPRequestHandler):
    retriever = None

    def do_GET(self):
        if self.path == "/":
            body = HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self.send_error(404)

    def do_POST(self):
        if self.path != "/api/chat":
            self.send_error(404)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            question = json.loads(self.rfile.read(length)).get("question", "").strip()
            if not question or len(question) > 2000:
                raise ValueError("Câu hỏi phải có từ 1 đến 2000 ký tự.")
            result = answer_question(question, self.retriever)
            body = json.dumps(result, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
        except Exception as error:
            body = json.dumps({"error": str(error)}, ensure_ascii=False).encode("utf-8")
            self.send_response(400)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):
        return


def main():
    chunks = load_chunks(PDF_PATH)
    Handler.retriever = Retriever(chunks)
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"Indexed {len(chunks)} chunks from {PDF_PATH.name}")
    print(f"Open http://{HOST}:{PORT}")
    server.serve_forever()


if __name__ == "__main__":
    main()
