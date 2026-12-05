import { useEffect, useRef } from 'react';
import { Scale } from 'lucide-react';
import type { ChatMessage } from '../types/api';
import { MessageBubble } from './MessageBubble';

interface MessageListProps {
  messages: ChatMessage[];
  isLoadingMessages: boolean;
  isAsking: boolean;
  errorBanner: string | null;
  activeSourcesMessageId: string | null;
  highlightedMessageId: string | null;
  onCiteClick: (message: ChatMessage, index: number) => void;
  onInspectSources: (message: ChatMessage) => void;
  onPickSuggestion: (prompt: string) => void;
}

const SAMPLE_QUESTIONS = [
  'Vượt đèn đỏ đối với xe máy bị phạt bao nhiêu tiền?',
  'Nồng độ cồn ở mức nào thì bị tước giấy phép lái xe ô tô?',
  'Người ngồi sau xe mô tô không đội mũ bảo hiểm bị xử phạt thế nào?',
];

export function MessageList({
  messages,
  isLoadingMessages,
  isAsking,
  errorBanner,
  activeSourcesMessageId,
  highlightedMessageId,
  onCiteClick,
  onInspectSources,
  onPickSuggestion,
}: MessageListProps) {
  const bottomRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (highlightedMessageId) {
      const target = document.getElementById(`msg-${highlightedMessageId}`);
      if (target) {
        target.scrollIntoView({ behavior: 'smooth', block: 'center' });
        return;
      }
    }
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages.length, isAsking, highlightedMessageId]);

  if (isLoadingMessages) {
    return (
      <div className="messages">
        <div className="empty-state">
          <div className="typing">
            <span />
            <span />
            <span />
          </div>
          <p>Đang tải lịch sử hội thoại...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="messages">
      {messages.length === 0 && !isAsking ? (
        <div className="empty-state">
          <div className="empty-icon">
            <Scale size={28} />
          </div>
          <h3>Tra cứu Luật Giao thông Đường bộ</h3>
          <p>
            Đặt câu hỏi bằng tiếng Việt tự nhiên. Hệ thống tự động lưu lịch sử, chuẩn hóa
            câu hỏi nối tiếp và trích dẫn điều khoản từ kho văn bản pháp luật.
          </p>
          <div className="suggestions">
            {SAMPLE_QUESTIONS.map((q) => (
              <button
                key={q}
                type="button"
                className="suggestion-chip"
                onClick={() => onPickSuggestion(q)}
              >
                {q}
              </button>
            ))}
          </div>
        </div>
      ) : (
        messages.map((msg) => (
          <MessageBubble
            key={msg.id}
            message={msg}
            isHighlighted={highlightedMessageId === msg.id}
            isSourcesActive={activeSourcesMessageId === msg.id}
            onCiteClick={onCiteClick}
            onInspectSources={onInspectSources}
          />
        ))
      )}

      {isAsking && (
        <div className="msg assistant">
          <div className="msg-header">
            <span className="role">trợ lý</span>
          </div>
          <div className="bubble">
            <div className="typing">
              <span />
              <span />
              <span />
            </div>
          </div>
        </div>
      )}

      {errorBanner && (
        <div className="msg assistant">
          <div className="msg-header">
            <span className="role">hệ thống</span>
          </div>
          <div className="bubble error">
            <b>Không thể xử lý yêu cầu.</b>
            <br />
            {errorBanner}
          </div>
        </div>
      )}

      <div ref={bottomRef} />
    </div>
  );
}
