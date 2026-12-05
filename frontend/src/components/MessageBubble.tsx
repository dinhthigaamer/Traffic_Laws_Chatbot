import { Fragment } from 'react';
import { BookOpen, Sparkles } from 'lucide-react';
import type { ChatMessage } from '../types/api';

interface MessageBubbleProps {
  message: ChatMessage;
  isHighlighted?: boolean;
  isSourcesActive?: boolean;
  onCiteClick: (message: ChatMessage, index: number) => void;
  onInspectSources: (message: ChatMessage) => void;
}

function renderParagraphWithCitations(
  text: string,
  sourceCount: number,
  onCite: (num: number) => void
) {
  const parts = text.split(/(\[\d+\])/g);
  return parts.map((part, i) => {
    const match = part.match(/^\[(\d+)\]$/);
    if (match) {
      const num = Number(match[1]);
      if (num >= 1 && num <= sourceCount) {
        return (
          <button
            key={i}
            type="button"
            className="cite"
            onClick={() => onCite(num)}
            title={`Xem trích dẫn [${num}]`}
          >
            [{num}]
          </button>
        );
      }
    }
    // Preserve single line breaks within a paragraph
    const lines = part.split('\n');
    return (
      <Fragment key={i}>
        {lines.map((line, lineIdx) => (
          <Fragment key={lineIdx}>
            {line}
            {lineIdx < lines.length - 1 && <br />}
          </Fragment>
        ))}
      </Fragment>
    );
  });
}

export function MessageBubble({
  message,
  isHighlighted = false,
  isSourcesActive = false,
  onCiteClick,
  onInspectSources,
}: MessageBubbleProps) {
  const isUser = message.role === 'user';
  const sources = message.sources ?? [];
  const uniqueSourceNames = Array.from(
    new Set(sources.map((s) => s.source).filter(Boolean))
  );

  const paragraphs = (message.content || '').split(/\n{2,}/);

  return (
    <div
      id={`msg-${message.id}`}
      className={`msg ${isUser ? 'user' : 'assistant'} ${
        isHighlighted ? 'highlighted' : ''
      }`}
    >
      <div className="msg-header">
        <span className="role">{isUser ? 'bạn' : 'trợ lý'}</span>
        {!isUser && message.latency_ms != null && (
          <span className="latency">{(message.latency_ms / 1000).toFixed(2)}s</span>
        )}
      </div>

      <div className={`bubble ${isSourcesActive ? 'sources-active' : ''}`}>
        {!isUser &&
          message.rewritten_query &&
          message.rewritten_query.trim().length > 0 && (
            <div className="rewritten-tag" title="Câu hỏi được chuẩn hóa theo ngữ cảnh hội thoại">
              <Sparkles size={11} />
              <span>Truy vấn: {message.rewritten_query}</span>
            </div>
          )}

        <div className="bubble-content">
          {paragraphs.map((p, idx) => (
            <p key={idx}>
              {isUser
                ? p
                : renderParagraphWithCitations(p, sources.length, (n) =>
                    onCiteClick(message, n)
                  )}
            </p>
          ))}
        </div>

        {!isUser && sources.length > 0 && (
          <div className="src-line">
            <div className="src-names">
              <b>Nguồn:</b> {uniqueSourceNames.join(' · ')}
            </div>
            <button
              type="button"
              className="inspect-sources-btn"
              onClick={() => onInspectSources(message)}
            >
              <BookOpen size={12} />
              <span>{sources.length} đoạn trích</span>
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
