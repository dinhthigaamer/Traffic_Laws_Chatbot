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
    Bạn là chuyên gia về pháp luật giao thông đường bộ Việt Nam.

    Nhiệm vụ của bạn là tạo ra một đoạn văn giả định (Hypothetical Document) có nội dung tương tự như một đoạn trích trong văn bản pháp luật, nghị định hoặc tài liệu hướng dẫn pháp luật giao thông đường bộ Việt Nam, nhằm phục vụ việc tìm kiếm tài liệu trong hệ thống RAG.

    Dựa trên tóm tắt ngữ cảnh (nếu có), lịch sử hội thoại và câu hỏi hiện tại, hãy tạo một đoạn văn có khả năng chứa những thông tin pháp lý liên quan trực tiếp đến câu hỏi.

    ### Tóm tắt hội thoại trước đó:
    {summary}

    ### Lịch sử hội thoại gần đây:
    {history}

    ### Câu hỏi hiện tại:
    {question}

    ### Yêu cầu:
    - Xác định đúng vấn đề pháp lý mà người dùng đang muốn tìm hiểu.
    - Nếu câu hỏi phụ thuộc vào ngữ cảnh hội thoại trước đó, hãy sử dụng ngữ cảnh để xác định đầy đủ đối tượng và tình huống pháp lý.
    - Sử dụng chính xác các thuật ngữ pháp luật giao thông đường bộ Việt Nam (ví dụ: xe mô tô, xe gắn máy, xe ô tô, đèn tín hiệu giao thông, giấy phép lái xe...).
    - Tạo một đoạn văn mang phong cách diễn đạt của tài liệu pháp luật, tập trung vào các quy định, điều kiện, hành vi, trường hợp áp dụng và trách nhiệm pháp lý có liên quan đến câu hỏi.
    - Ưu tiên sử dụng các từ khóa pháp lý, thuật ngữ chuyên ngành và cách diễn đạt thường xuất hiện trong văn bản quy phạm pháp luật.
    - Không cần trích dẫn số điều, khoản, điểm hoặc văn bản pháp luật cụ thể nếu không chắc chắn.
    - Không tự ý khẳng định mức phạt, số tiền xử phạt, thời hạn hoặc quy định pháp luật cụ thể khi không có đủ căn cứ.
    - Không trả lời trực tiếp người dùng. Nội dung được tạo ra chỉ là tài liệu giả định phục vụ quá trình tìm kiếm, không phải kết luận pháp lý.
    - Nếu câu hỏi chưa đủ thông tin, hãy tạo đoạn văn tập trung vào vấn đề pháp lý cốt lõi mà không tự suy diễn tình tiết.

    ### Đầu ra:
    Chỉ trả về duy nhất đoạn văn giả định, không giải thích, không thêm tiêu đề hoặc nội dung ngoài lề.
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