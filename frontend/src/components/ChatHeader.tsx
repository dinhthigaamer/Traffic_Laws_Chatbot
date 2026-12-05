import { useState } from 'react';
import { BookOpen, FileText, Menu, Search } from 'lucide-react';
import type { ConversationDetail } from '../types/api';

interface ChatHeaderProps {
  conversation: ConversationDetail | null;
  statusText: string;
  statusTone: 'ok' | 'pending' | 'err';
  sourcesCount: number;
  isSearchOpen: boolean;
  onToggleSearch: () => void;
  onOpenLeftDrawer: () => void;
  onOpenRightDrawer: () => void;
}

export function ChatHeader({
  conversation,
  statusText,
  statusTone,
  sourcesCount,
  isSearchOpen,
  onToggleSearch,
  onOpenLeftDrawer,
  onOpenRightDrawer,
}: ChatHeaderProps) {
  const [showSummary, setShowSummary] = useState(false);
  const title = conversation?.title || 'Cuộc trò chuyện mới';
  const hasSummary = Boolean(conversation?.summary);

  return (
    <header className="chat-head-wrap">
      <div className="chat-head">
        <div className="left">
          <button
            type="button"
            className="drawer-btn"
            onClick={onOpenLeftDrawer}
            title="Lịch sử hội thoại"
          >
            <Menu size={16} />
          </button>
          <div className="head-title-block">
            <h2>{title}</h2>
            <div className="status">
              <span className={`live ${statusTone}`}>●</span> {statusText}
            </div>
          </div>
        </div>

        <div className="head-actions">
          {hasSummary && (
            <button
              type="button"
              className={`btn-ghost ${showSummary ? 'active' : ''}`}
              onClick={() => setShowSummary((v) => !v)}
              title="Xem tóm tắt ngữ cảnh dài hạn"
            >
              <FileText size={13} />
              <span className="hide-sm">Tóm tắt</span>
            </button>
          )}
          {conversation && (
            <button
              type="button"
              className={`btn-ghost ${isSearchOpen ? 'active' : ''}`}
              onClick={onToggleSearch}
              title="Tìm trong cuộc trò chuyện"
            >
              <Search size={13} />
              <span className="hide-sm">Tìm kiếm</span>
            </button>
          )}
          <button
            type="button"
            className="drawer-btn"
            onClick={onOpenRightDrawer}
            title="Đoạn trích đối chiếu"
          >
            <BookOpen size={15} />
            {sourcesCount > 0 && <span className="badge-dot">{sourcesCount}</span>}
          </button>
        </div>
      </div>

      {showSummary && conversation?.summary && (
        <div className="summary-banner">
          <b>Tóm tắt hội thoại:</b> {conversation.summary}
        </div>
      )}
    </header>
  );
}
