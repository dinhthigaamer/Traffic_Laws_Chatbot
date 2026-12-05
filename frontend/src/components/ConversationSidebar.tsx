import { useState } from 'react';
import {
  Archive,
  ArchiveRestore,
  Check,
  MessageSquarePlus,
  Pencil,
  Trash2,
  X,
} from 'lucide-react';
import type { ConversationSummary } from '../types/api';

interface ConversationSidebarProps {
  conversations: ConversationSummary[];
  total: number;
  activeId: string | null;
  includeArchived: boolean;
  isLoading: boolean;
  connStatus: 'idle' | 'ok' | 'err' | 'pending';
  connLabel: string;
  isOpenMobile: boolean;
  onCloseMobile: () => void;
  onSelect: (conversationId: string) => void;
  onNewChat: () => void;
  onToggleIncludeArchived: () => void;
  onRename: (conversationId: string, title: string) => Promise<void>;
  onToggleArchive: (conversationId: string, isArchived: boolean) => Promise<void>;
  onDelete: (conversationId: string) => Promise<void>;
  onLoadMore: () => void;
}

function formatRelativeTime(isoString?: string): string {
  if (!isoString) return '';
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return '';
  const diffMs = Date.now() - date.getTime();
  const mins = Math.floor(diffMs / 60000);
  if (mins < 1) return 'vừa xong';
  if (mins < 60) return `${mins} phút`;
  const hours = Math.floor(mins / 60);
  if (hours < 24) return `${hours} giờ`;
  const days = Math.floor(hours / 24);
  if (days < 7) return `${days} ngày`;
  return date.toLocaleDateString('vi-VN', { day: '2-digit', month: '2-digit' });
}

export function ConversationSidebar({
  conversations,
  total,
  activeId,
  includeArchived,
  isLoading,
  connStatus,
  connLabel,
  isOpenMobile,
  onCloseMobile,
  onSelect,
  onNewChat,
  onToggleIncludeArchived,
  onRename,
  onToggleArchive,
  onDelete,
  onLoadMore,
}: ConversationSidebarProps) {
  const [editingId, setEditingId] = useState<string | null>(null);
  const [draftTitle, setDraftTitle] = useState('');
  const [busyId, setBusyId] = useState<string | null>(null);

  const startEdit = (conv: ConversationSummary, e: React.MouseEvent) => {
    e.stopPropagation();
    setEditingId(conv.conversation_id);
    setDraftTitle(conv.title);
  };

  const cancelEdit = (e?: React.MouseEvent) => {
    e?.stopPropagation();
    setEditingId(null);
    setDraftTitle('');
  };

  const commitEdit = async (conversationId: string, e?: React.FormEvent | React.MouseEvent) => {
    e?.preventDefault();
    e?.stopPropagation();
    const trimmed = draftTitle.trim();
    if (!trimmed) {
      cancelEdit();
      return;
    }
    setBusyId(conversationId);
    try {
      await onRename(conversationId, trimmed);
      setEditingId(null);
    } finally {
      setBusyId(null);
    }
  };

  const handleArchive = async (conv: ConversationSummary, e: React.MouseEvent) => {
    e.stopPropagation();
    setBusyId(conv.conversation_id);
    try {
      await onToggleArchive(conv.conversation_id, !conv.is_archived);
    } finally {
      setBusyId(null);
    }
  };

  const handleDelete = async (conv: ConversationSummary, e: React.MouseEvent) => {
    e.stopPropagation();
    if (!window.confirm(`Xóa cuộc trò chuyện "${conv.title}"?`)) return;
    setBusyId(conv.conversation_id);
    try {
      await onDelete(conv.conversation_id);
    } finally {
      setBusyId(null);
    }
  };

  return (
    <aside className={`sidebar sidebar-left ${isOpenMobile ? 'open' : ''}`}>
      <div className="brand">
        <div className="brand-top">
          <div className="brand-mark">
            <span className="glyph">Đ</span>
            <h1>Đối Chiếu</h1>
          </div>
          <button
            type="button"
            className="icon-btn mobile-only"
            onClick={onCloseMobile}
            aria-label="Đóng danh sách"
          >
            <X size={14} />
          </button>
        </div>
        <p>Trợ lý tra cứu Luật Giao thông Việt Nam — truy hồi hybrid và trích dẫn điều khoản.</p>
        <div className="conn-line">
          <span className={`conn-dot ${connStatus}`} />
          <span>{connLabel}</span>
        </div>
      </div>

      <div className="sidebar-actions">
        <button type="button" className="new-chat-btn" onClick={onNewChat}>
          <MessageSquarePlus size={15} />
          <span>Cuộc trò chuyện mới</span>
        </button>
        <label className="archive-filter">
          <input
            type="checkbox"
            checked={includeArchived}
            onChange={onToggleIncludeArchived}
          />
          <span>Hiện đã lưu trữ</span>
        </label>
      </div>

      <div className="side-section grow">
        <div className="side-head">
          <h2>Lịch sử hội thoại</h2>
          <span className="count-tag">{total}</span>
        </div>

        <div className="conv-list">
          {isLoading && conversations.length === 0 ? (
            <div className="empty-note">Đang tải lịch sử...</div>
          ) : conversations.length === 0 ? (
            <div className="empty-note">
              Chưa có cuộc trò chuyện nào. Hãy đặt câu hỏi để bắt đầu phiên mới.
            </div>
          ) : (
            conversations.map((conv) => {
              const isActive = conv.conversation_id === activeId;
              const isEditing = editingId === conv.conversation_id;
              const isBusy = busyId === conv.conversation_id;

              return (
                <div
                  key={conv.conversation_id}
                  className={`conv-item ${isActive ? 'active' : ''} ${
                    conv.is_archived ? 'archived' : ''
                  }`}
                  onClick={() => {
                    if (!isEditing) onSelect(conv.conversation_id);
                  }}
                  role="button"
                  tabIndex={0}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' && !isEditing) {
                      onSelect(conv.conversation_id);
                    }
                  }}
                >
                  {isEditing ? (
                    <form
                      className="conv-edit-form"
                      onSubmit={(e) => commitEdit(conv.conversation_id, e)}
                      onClick={(e) => e.stopPropagation()}
                    >
                      <input
                        type="text"
                        value={draftTitle}
                        onChange={(e) => setDraftTitle(e.target.value)}
                        onKeyDown={(e) => {
                          if (e.key === 'Escape') cancelEdit();
                        }}
                        maxLength={200}
                        autoFocus
                      />
                      <button
                        type="submit"
                        className="mini-btn ok"
                        disabled={isBusy}
                        title="Lưu tiêu đề"
                      >
                        <Check size={13} />
                      </button>
                      <button
                        type="button"
                        className="mini-btn"
                        onClick={cancelEdit}
                        title="Hủy"
                      >
                        <X size={13} />
                      </button>
                    </form>
                  ) : (
                    <>
                      <div className="conv-title-row">
                        <span className="conv-title" title={conv.title}>
                          {conv.title || 'Cuộc trò chuyện mới'}
                        </span>
                        {conv.is_archived && <span className="badge-archived">Lưu trữ</span>}
                      </div>
                      <div className="conv-meta-row">
                        <span className="conv-meta">
                          {conv.message_count} tin · {formatRelativeTime(conv.last_message_at)}
                        </span>
                        <div className="conv-actions">
                          <button
                            type="button"
                            className="mini-btn"
                            onClick={(e) => startEdit(conv, e)}
                            disabled={isBusy}
                            title="Đổi tên"
                          >
                            <Pencil size={12} />
                          </button>
                          <button
                            type="button"
                            className="mini-btn"
                            onClick={(e) => handleArchive(conv, e)}
                            disabled={isBusy}
                            title={conv.is_archived ? 'Bỏ lưu trữ' : 'Lưu trữ'}
                          >
                            {conv.is_archived ? (
                              <ArchiveRestore size={12} />
                            ) : (
                              <Archive size={12} />
                            )}
                          </button>
                          <button
                            type="button"
                            className="mini-btn danger"
                            onClick={(e) => handleDelete(conv, e)}
                            disabled={isBusy}
                            title="Xóa cuộc trò chuyện"
                          >
                            <Trash2 size={12} />
                          </button>
                        </div>
                      </div>
                    </>
                  )}
                </div>
              );
            })
          )}

          {conversations.length < total && (
            <button
              type="button"
              className="load-more-btn"
              onClick={onLoadMore}
              disabled={isLoading}
            >
              {isLoading ? 'Đang tải...' : `Tải thêm (${conversations.length}/${total})`}
            </button>
          )}
        </div>
      </div>
    </aside>
  );
}
