import { useEffect, useRef } from 'react';
import { BookOpen, X } from 'lucide-react';
import type { SourceChunk } from '../types/api';

interface SourcesPanelProps {
  sources: SourceChunk[];
  flashedIndex: number | null;
  isOpenMobile: boolean;
  onCloseMobile: () => void;
}

export function SourcesPanel({
  sources,
  flashedIndex,
  isOpenMobile,
  onCloseMobile,
}: SourcesPanelProps) {
  const cardRefs = useRef<Record<number, HTMLDivElement | null>>({});

  useEffect(() => {
    if (flashedIndex == null) return;
    const el = cardRefs.current[flashedIndex];
    if (el) {
      el.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
  }, [flashedIndex, sources]);

  return (
    <aside className={`sidebar sidebar-right ${isOpenMobile ? 'open' : ''}`}>
      <div className="side-head sources-head">
        <div className="sources-title">
          <BookOpen size={14} className="accent-icon" />
          <h2>Đoạn trích đối chiếu</h2>
        </div>
        <div className="sources-head-right">
          <span className="count-tag">{sources.length} nguồn</span>
          <button
            type="button"
            className="icon-btn mobile-only"
            onClick={onCloseMobile}
            aria-label="Đóng nguồn trích dẫn"
          >
            <X size={14} />
          </button>
        </div>
      </div>

      <div className="retrieved-list">
        {sources.length === 0 ? (
          <div className="retrieved-empty">
            Khi bạn đặt câu hỏi hoặc chọn một câu trả lời, các đoạn văn bản pháp luật liên quan nhất
            từ Qdrant &amp; BM25 sẽ hiển thị tại đây.
          </div>
        ) : (
          sources.map((chunk, idx) => {
            const num = idx + 1;
            const isFlashed = flashedIndex === num;
            const page = chunk.metadata?.page;
            const scoreStr =
              typeof chunk.score === 'number' ? chunk.score.toFixed(2) : null;

            return (
              <div
                key={`${chunk.source}-${num}`}
                ref={(el) => {
                  cardRefs.current[num] = el;
                }}
                className={`chunk-card ${isFlashed ? 'flash' : ''}`}
              >
                <div className="src">
                  <span className="chunk-num">[{num}]</span>
                  <span className="chunk-source" title={chunk.source}>
                    {chunk.source || 'Không rõ nguồn'}
                  </span>
                </div>
                <div className="chunk-meta">
                  {page !== undefined && <span>Trang {page}</span>}
                  {scoreStr !== null && <span>Điểm: {scoreStr}</span>}
                </div>
                <div className="snippet">{chunk.text}</div>
              </div>
            );
          })
        )}
      </div>
    </aside>
  );
}
