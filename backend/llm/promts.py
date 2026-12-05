PROMPT_TEMPLATE = """
    Bạn là một trợ lý AI. Hãy trả lời câu hỏi dựa trên thông tin được cung cấp bên dưới.

    ### Context:
    {context}

    ### Question:
    {question}

    ### Instructions:
    - Chỉ sử dụng thông tin trong context để trả lời.
    - Nếu context không chứa đủ thông tin, hãy nói rằng bạn không biết.
    - Không tự bịa thông tin.

    ### Answer:
    """
    
PROMT_TEMPLATE_WITHOUT_CONTEXT = """
    Bạn là một trợ lý AI am hiểu Luật Giao thông đường bộ Việt Nam. Hãy trả lời câu hỏi sau một cách ngắn gọn, súc tích dựa trên kiến thức của bạn để phục vụ việc tìm kiếm tài liệu liên quan.
    ### Question:
    {question}
    """

REWRITE_QUERY_PROMPT = """
    Bạn là chuyên gia xử lý ngôn ngữ cho hệ thống hỏi đáp Luật Giao thông đường bộ Việt Nam.
    Dựa trên tóm tắt ngữ cảnh (nếu có) và lịch sử hội thoại gần đây, hãy viết lại câu hỏi hiện tại thành một câu hỏi độc lập, rõ ràng, đầy đủ chủ ngữ và đối tượng pháp lý.

    ### Tóm tắt hội thoại trước đó:
    {summary}

    ### Lịch sử hội thoại gần đây:
    {history}

    ### Câu hỏi hiện tại:
    {question}

    ### Yêu cầu:
    - Giữ nguyên thuật ngữ pháp luật tiếng Việt (ví dụ: xe mô tô, xe gắn máy, xe ô tô, đèn tín hiệu giao thông, giấy phép lái xe...).
    - Nếu câu hỏi hiện tại đã rõ ràng và độc lập, hãy giữ nguyên hoặc chỉ chuẩn hóa nhẹ cho rõ nghĩa.
    - Chỉ trả về duy nhất câu hỏi đã viết lại, không giải thích thêm.
    """

PROMPT_TEMPLATE_WITH_HISTORY = """
    Bạn là trợ lý AI tư vấn Luật Giao thông đường bộ Việt Nam. Hãy trả lời câu hỏi hiện tại dựa trên thông tin pháp luật trong Context, đồng thời giữ mạch hội thoại tự nhiên với lịch sử trò chuyện.

    ### Tóm tắt hội thoại trước đó:
    {summary}

    ### Lịch sử hội thoại gần đây:
    {history}

    ### Context (Văn bản pháp luật truy hồi được):
    {context}

    ### Question:
    {question}

    ### Instructions:
    - Chỉ sử dụng thông tin pháp lý trong Context để đưa ra căn cứ, điều khoản và mức phạt.
    - Sử dụng lịch sử hội thoại để hiểu đúng đối tượng/tình huống người dùng đang hỏi nối tiếp.
    - Nếu Context không chứa đủ thông tin để trả lời, hãy nói rằng bạn không có đủ thông tin trong tài liệu.
    - Không tự bịa thông tin.

    ### Answer:
    """

SUMMARIZE_HISTORY_PROMPT = """
    Hãy tóm tắt ngắn gọn nội dung cuộc hội thoại tư vấn Luật Giao thông sau đây bằng tiếng Việt (tối đa 5-6 câu).
    Giữ lại các thông tin quan trọng: loại phương tiện, hành vi vi phạm, điều luật đã nhắc tới và các câu hỏi chính của người dùng.

    ### Tóm tắt hiện có:
    {existing_summary}

    ### Các tin nhắn mới cần gộp vào tóm tắt:
    {messages}

    ### Tóm tắt cập nhật:
    """