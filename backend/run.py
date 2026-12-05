import uvicorn

if __name__ == '__main__':
    # "backend.app:app" luôn được import từ đây, KHÔNG BAO GIỜ từ app.py
    # trực tiếp -> app.py chỉ có đúng 1 danh tính module (backend.app),
    # nên chatbot = ChatbotRAG() chỉ chạy 1 lần, model chỉ load 1 lần.
    uvicorn.run("backend.app:app", host="127.0.0.1", port=8000, reload=True)
