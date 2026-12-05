import { useCallback, useEffect, useState } from 'react';
import { apiClient } from './api/client';
import { ChatHeader } from './components/ChatHeader';
import { Composer } from './components/Composer';
import { ConversationSidebar } from './components/ConversationSidebar';
import { MessageList } from './components/MessageList';
import { SearchDrawer } from './components/SearchDrawer';
import { SourcesPanel } from './components/SourcesPanel';
import type {
  ChatMessage,
  ConversationDetail,
  ConversationSummary,
  SourceChunk,
} from './types/api';

const PAGE_SIZE = 20;

export default function App() {
  // Connection & status
  const [connStatus, setConnStatus] = useState<'idle' | 'ok' | 'err' | 'pending'>('pending');
  const [connLabel, setConnLabel] = useState('đang kiểm tra /health...');
  const [statusText, setStatusText] = useState('sẵn sàng');
  const [statusTone, setStatusTone] = useState<'ok' | 'pending' | 'err'>('ok');

  // Conversations list
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [conversationsTotal, setConversationsTotal] = useState(0);
  const [includeArchived, setIncludeArchived] = useState(false);
  const [isLoadingList, setIsLoadingList] = useState(false);

  // Active conversation
  const [activeId, setActiveId] = useState<string | null>(null);
  const [activeDetail, setActiveDetail] = useState<ConversationDetail | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [isLoadingMessages, setIsLoadingMessages] = useState(false);

  // Chat input & asking
  const [inputValue, setInputValue] = useState('');
  const [historyLimit, setHistoryLimit] = useState(6);
  const [isAsking, setIsAsking] = useState(false);
  const [errorBanner, setErrorBanner] = useState<string | null>(null);

  // Sources panel
  const [activeSources, setActiveSources] = useState<SourceChunk[]>([]);
  const [activeSourcesMessageId, setActiveSourcesMessageId] = useState<string | null>(null);
  const [flashedSourceIndex, setFlashedSourceIndex] = useState<number | null>(null);

  // Search & mobile drawers
  const [isSearchOpen, setIsSearchOpen] = useState(false);
  const [highlightedMessageId, setHighlightedMessageId] = useState<string | null>(null);
  const [leftDrawerOpen, setLeftDrawerOpen] = useState(false);
  const [rightDrawerOpen, setRightDrawerOpen] = useState(false);

  const loadConversations = useCallback(
    async (opts?: { skip?: number; append?: boolean; archived?: boolean }) => {
      const archived = opts?.archived ?? includeArchived;
      const skip = opts?.skip ?? 0;
      setIsLoadingList(true);
      try {
        const res = await apiClient.listConversations({
          include_archived: archived,
          limit: PAGE_SIZE,
          skip,
        });
        setConversations((prev) =>
          opts?.append ? [...prev, ...res.items] : res.items
        );
        setConversationsTotal(res.total);
      } catch (err) {
        console.error('Lỗi tải danh sách hội thoại:', err);
      } finally {
        setIsLoadingList(false);
      }
    },
    [includeArchived]
  );

  // Initial health check + load conversations
  useEffect(() => {
    apiClient
      .checkHealth()
      .then(() => {
        setConnStatus('ok');
        setConnLabel('kết nối ổn định');
      })
      .catch(() => {
        setConnStatus('err');
        setConnLabel('không kết nối được backend');
      });

    loadConversations({ skip: 0, append: false });
  }, [loadConversations]);

  const selectLatestSources = useCallback((msgs: ChatMessage[]) => {
    for (let i = msgs.length - 1; i >= 0; i--) {
      const m = msgs[i];
      if (m.role === 'assistant' && m.sources && m.sources.length > 0) {
        setActiveSources(m.sources);
        setActiveSourcesMessageId(m.id);
        return;
      }
    }
    setActiveSources([]);
    setActiveSourcesMessageId(null);
  }, []);

  const handleSelectConversation = useCallback(
    async (conversationId: string) => {
      setLeftDrawerOpen(false);
      setIsSearchOpen(false);
      setHighlightedMessageId(null);
      setErrorBanner(null);
      setActiveId(conversationId);
      setIsLoadingMessages(true);
      try {
        const detail = await apiClient.getConversation(conversationId, { limit: 100 });
        setActiveDetail(detail);
        setMessages(detail.messages);
        selectLatestSources(detail.messages);
      } catch (err) {
        setErrorBanner(
          err instanceof Error ? err.message : 'Không thể tải cuộc trò chuyện'
        );
      } finally {
        setIsLoadingMessages(false);
      }
    },
    [selectLatestSources]
  );

  const handleNewChat = useCallback(() => {
    setLeftDrawerOpen(false);
    setIsSearchOpen(false);
    setHighlightedMessageId(null);
    setErrorBanner(null);
    setActiveId(null);
    setActiveDetail(null);
    setMessages([]);
    setActiveSources([]);
    setActiveSourcesMessageId(null);
  }, []);

  const handleToggleIncludeArchived = useCallback(() => {
    setIncludeArchived((prev) => {
      const next = !prev;
      loadConversations({ skip: 0, append: false, archived: next });
      return next;
    });
  }, [loadConversations]);

  const handleRenameConversation = useCallback(
    async (conversationId: string, title: string) => {
      const updated = await apiClient.updateConversation(conversationId, { title });
      setConversations((prev) =>
        prev.map((c) => (c.conversation_id === conversationId ? { ...c, ...updated } : c))
      );
      if (activeId === conversationId) {
        setActiveDetail((prev) => (prev ? { ...prev, title: updated.title } : prev));
      }
    },
    [activeId]
  );

  const handleToggleArchive = useCallback(
    async (conversationId: string, isArchived: boolean) => {
      await apiClient.updateConversation(conversationId, { is_archived: isArchived });
      await loadConversations({ skip: 0, append: false });
      if (activeId === conversationId && isArchived && !includeArchived) {
        handleNewChat();
      }
    },
    [activeId, includeArchived, loadConversations, handleNewChat]
  );

  const handleDeleteConversation = useCallback(
    async (conversationId: string) => {
      await apiClient.deleteConversation(conversationId);
      setConversations((prev) =>
        prev.filter((c) => c.conversation_id !== conversationId)
      );
      setConversationsTotal((t) => Math.max(0, t - 1));
      if (activeId === conversationId) {
        handleNewChat();
      }
    },
    [activeId, handleNewChat]
  );

  const handleSend = useCallback(
    async (overrideText?: string) => {
      const text = (overrideText ?? inputValue).trim();
      if (!text || isAsking) return;

      if (!overrideText) {
        setInputValue('');
      }
      setErrorBanner(null);
      setHighlightedMessageId(null);
      setIsAsking(true);
      setConnStatus('pending');
      setConnLabel('đang truy vấn RAG...');
      setStatusText('đang truy vấn...');
      setStatusTone('pending');

      const optimisticUserMsg: ChatMessage = {
        id: `temp-user-${Date.now()}`,
        role: 'user',
        content: text,
        created_at: new Date().toISOString(),
      };
      setMessages((prev) => [...prev, optimisticUserMsg]);

      try {
        const res = await apiClient.ask({
          text,
          conversation_id: activeId,
          history_limit: historyLimit,
        });

        const assistantMsg: ChatMessage = {
          id: res.message_id,
          role: 'assistant',
          content: res.answer,
          rewritten_query: res.rewritten_query,
          sources: res.context,
          created_at: new Date().toISOString(),
        };

        setMessages((prev) => [...prev, assistantMsg]);
        setActiveSources(res.context ?? []);
        setActiveSourcesMessageId(res.message_id);

        if (!activeId) {
          setActiveId(res.conversation_id);
          const detail = await apiClient.getConversation(res.conversation_id, {
            limit: 100,
          });
          setActiveDetail(detail);
        }

        await loadConversations({ skip: 0, append: false });
        setConnStatus('ok');
        setConnLabel('kết nối ổn định');
        setStatusText('sẵn sàng');
        setStatusTone('ok');
      } catch (err) {
        const msg = err instanceof Error ? err.message : 'Lỗi không xác định';
        setErrorBanner(msg);
        setConnStatus('err');
        setConnLabel('lỗi kết nối');
        setStatusText('lỗi backend');
        setStatusTone('err');
      } finally {
        setIsAsking(false);
      }
    },
    [inputValue, isAsking, activeId, historyLimit, loadConversations]
  );

  const handleCiteClick = useCallback((message: ChatMessage, index: number) => {
    setActiveSources(message.sources ?? []);
    setActiveSourcesMessageId(message.id);
    setFlashedSourceIndex(index);
    if (window.innerWidth <= 1080) {
      setRightDrawerOpen(true);
    }
    window.setTimeout(() => {
      setFlashedSourceIndex((curr) => (curr === index ? null : curr));
    }, 1500);
  }, []);

  const handleInspectSources = useCallback((message: ChatMessage) => {
    setActiveSources(message.sources ?? []);
    setActiveSourcesMessageId(message.id);
    setFlashedSourceIndex(null);
    if (window.innerWidth <= 1080) {
      setRightDrawerOpen(true);
    }
  }, []);

  const handleSearchMessages = useCallback(
    async (query: string) => {
      if (!activeId) return [];
      const res = await apiClient.searchMessages(activeId, query, 15);
      return res.items;
    },
    [activeId]
  );

  const handleSelectSearchResult = useCallback((messageId: string) => {
    setHighlightedMessageId(messageId);
    window.setTimeout(() => {
      setHighlightedMessageId((curr) => (curr === messageId ? null : curr));
    }, 2200);
  }, []);

  const anyDrawerOpen = leftDrawerOpen || rightDrawerOpen;

  return (
    <div className="app">
      <ConversationSidebar
        conversations={conversations}
        total={conversationsTotal}
        activeId={activeId}
        includeArchived={includeArchived}
        isLoading={isLoadingList}
        connStatus={connStatus}
        connLabel={connLabel}
        isOpenMobile={leftDrawerOpen}
        onCloseMobile={() => setLeftDrawerOpen(false)}
        onSelect={handleSelectConversation}
        onNewChat={handleNewChat}
        onToggleIncludeArchived={handleToggleIncludeArchived}
        onRename={handleRenameConversation}
        onToggleArchive={handleToggleArchive}
        onDelete={handleDeleteConversation}
        onLoadMore={() =>
          loadConversations({ skip: conversations.length, append: true })
        }
      />

      <main className="chat">
        <ChatHeader
          conversation={activeDetail}
          statusText={statusText}
          statusTone={statusTone}
          sourcesCount={activeSources.length}
          isSearchOpen={isSearchOpen}
          onToggleSearch={() => setIsSearchOpen((v) => !v)}
          onOpenLeftDrawer={() => setLeftDrawerOpen(true)}
          onOpenRightDrawer={() => setRightDrawerOpen(true)}
        />

        {isSearchOpen && activeId && (
          <SearchDrawer
            onSearch={handleSearchMessages}
            onSelectMessage={handleSelectSearchResult}
            onClose={() => setIsSearchOpen(false)}
          />
        )}

        <MessageList
          messages={messages}
          isLoadingMessages={isLoadingMessages}
          isAsking={isAsking}
          errorBanner={errorBanner}
          activeSourcesMessageId={activeSourcesMessageId}
          highlightedMessageId={highlightedMessageId}
          onCiteClick={handleCiteClick}
          onInspectSources={handleInspectSources}
          onPickSuggestion={(q) => handleSend(q)}
        />

        <Composer
          value={inputValue}
          historyLimit={historyLimit}
          disabled={isAsking}
          onChange={setInputValue}
          onHistoryLimitChange={setHistoryLimit}
          onSend={() => handleSend()}
        />
      </main>

      <SourcesPanel
        sources={activeSources}
        flashedIndex={flashedSourceIndex}
        isOpenMobile={rightDrawerOpen}
        onCloseMobile={() => setRightDrawerOpen(false)}
      />

      {anyDrawerOpen && (
        <div
          className="overlay show"
          onClick={() => {
            setLeftDrawerOpen(false);
            setRightDrawerOpen(false);
          }}
        />
      )}
    </div>
  );
}
