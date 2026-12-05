import { useState } from 'react';
import { Search, X } from 'lucide-react';
import type { ChatMessage } from '../types/api';

interface SearchDrawerProps {
  onSearch: (query: string) => Promise<ChatMessage[]>;
  onSelectMessage: (messageId: string) => void;
  onClose: () => void;
}

export function SearchDrawer({
  onSearch,
  onSelectMessage,
  onClose,
}: SearchDrawerProps) {
  const [query, setQuery] = useState('');
  const [results, setResults] = useState<ChatMessage[] | null>(null);
  const [isSearching, setIsSearching] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = query.trim();
    if (!trimmed) return;
    setIsSearching(true);
    setError(null);
    try {
      const items = await onSearch(trimmed);
      setResults(items);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Lỗi tìm kiếm');
    } finally {
      setIsSearching(false);
    }
  };

  return (
    <div className="search-drawer">
      <form className="search-form" onSubmit={handleSubmit}>
        <Search size={14} className="search-icon" />
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Tìm từ khóa trong đoạn chat này..."
          autoFocus
        />
        <button type="submit" className="btn-ghost" disabled={isSearching || !query.trim()}>
          {isSearching ? 'Đang tìm...' : 'Tìm'}
        </button>
        <button type="button" className="icon-btn" onClick={onClose} title="Đóng">
          <X size={14} />
        </button>
      </form>

      {error && <div className="search-status err">{error}</div>}

      {results !== null && !error && (
        <div className="search-results">
          {results.length === 0 ? (
            <div className="search-status">Không tìm thấy tin nhắn phù hợp.</div>
          ) : (
            results.map((item) => (
              <button
                key={item.id}
                type="button"
                className="search-result-item"
                onClick={() => onSelectMessage(item.id)}
              >
                <span className="sr-role">
                  {item.role === 'user' ? 'Bạn' : 'Trợ lý'}
                </span>
                <span className="sr-text">{item.content}</span>
              </button>
            ))
          )}
        </div>
      )}
    </div>
  );
}
