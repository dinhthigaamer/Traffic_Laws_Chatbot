import { useEffect, useRef } from 'react';
import { SendHorizontal } from 'lucide-react';

interface ComposerProps {
  value: string;
  historyLimit: number;
  disabled: boolean;
  onChange: (value: string) => void;
  onHistoryLimitChange: (limit: number) => void;
  onSend: () => void;
}

export function Composer({
  value,
  historyLimit,
  disabled,
  onChange,
  onHistoryLimitChange,
  onSend,
}: ComposerProps) {
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);

  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = `${Math.min(el.scrollHeight, 140)}px`;
  }, [value]);

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      if (!disabled && value.trim()) {
        onSend();
      }
    }
  };

  return (
    <div className="composer">
      <div className="composer-inner">
        <textarea
          ref={textareaRef}
          rows={1}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="Đặt câu hỏi về luật giao thông (Enter để gửi, Shift+Enter xuống dòng)..."
          maxLength={4000}
          disabled={disabled}
        />
        <button
          type="button"
          className="send-btn"
          onClick={onSend}
          disabled={disabled || !value.trim()}
          title="Gửi câu hỏi"
        >
          <SendHorizontal size={16} />
        </button>
      </div>

      <div className="composer-footer">
        <div className="hint">
          API: <code>POST /ask</code> · HyDE + Hybrid Search (Qdrant &amp; BM25)
        </div>
        <label className="history-select">
          <span>Ngữ cảnh:</span>
          <select
            value={historyLimit}
            onChange={(e) => onHistoryLimitChange(Number(e.target.value))}
            disabled={disabled}
          >
            <option value={0}>0 tin (độc lập)</option>
            <option value={4}>4 tin gần nhất</option>
            <option value={6}>6 tin gần nhất</option>
            <option value={10}>10 tin gần nhất</option>
            <option value={20}>20 tin gần nhất</option>
          </select>
        </label>
      </div>
    </div>
  );
}
