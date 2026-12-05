import type {
  AskRequest,
  AskResponse,
  ConversationDetail,
  ConversationListResponse,
  ConversationSummary,
  HealthResponse,
  SearchMessagesResponse,
} from '../types/api';

class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    ...init,
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers ?? {}),
    },
  });

  if (!res.ok) {
    let detail = `${res.status} ${res.statusText}`;
    try {
      const data = await res.json();
      if (data?.detail) {
        detail = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail);
      }
    } catch {
      const text = await res.text().catch(() => '');
      if (text) detail = text.slice(0, 200);
    }
    throw new ApiError(res.status, detail);
  }

  return (await res.json()) as T;
}

export const apiClient = {
  checkHealth(): Promise<HealthResponse> {
    return request<HealthResponse>('/health');
  },

  listConversations(params?: {
    user_id?: string;
    include_archived?: boolean;
    limit?: number;
    skip?: number;
  }): Promise<ConversationListResponse> {
    const sp = new URLSearchParams();
    if (params?.user_id) sp.set('user_id', params.user_id);
    if (params?.include_archived !== undefined) {
      sp.set('include_archived', String(params.include_archived));
    }
    if (params?.limit !== undefined) sp.set('limit', String(params.limit));
    if (params?.skip !== undefined) sp.set('skip', String(params.skip));
    const qs = sp.toString();
    return request<ConversationListResponse>(`/conversations${qs ? `?${qs}` : ''}`);
  },

  createConversation(body?: {
    title?: string;
    user_id?: string;
  }): Promise<ConversationSummary> {
    return request<ConversationSummary>('/conversations', {
      method: 'POST',
      body: JSON.stringify(body ?? {}),
    });
  },

  getConversation(
    conversationId: string,
    params?: { limit?: number; skip?: number }
  ): Promise<ConversationDetail> {
    const sp = new URLSearchParams();
    if (params?.limit !== undefined) sp.set('limit', String(params.limit));
    if (params?.skip !== undefined) sp.set('skip', String(params.skip));
    const qs = sp.toString();
    return request<ConversationDetail>(
      `/conversations/${encodeURIComponent(conversationId)}${qs ? `?${qs}` : ''}`
    );
  },

  updateConversation(
    conversationId: string,
    body: { title?: string; is_archived?: boolean }
  ): Promise<ConversationSummary> {
    return request<ConversationSummary>(
      `/conversations/${encodeURIComponent(conversationId)}`,
      {
        method: 'PATCH',
        body: JSON.stringify(body),
      }
    );
  },

  deleteConversation(conversationId: string): Promise<{ deleted: boolean }> {
    return request<{ deleted: boolean }>(
      `/conversations/${encodeURIComponent(conversationId)}`,
      {
        method: 'DELETE',
      }
    );
  },

  searchMessages(
    conversationId: string,
    query: string,
    limit = 10
  ): Promise<SearchMessagesResponse> {
    const sp = new URLSearchParams({ q: query, limit: String(limit) });
    return request<SearchMessagesResponse>(
      `/conversations/${encodeURIComponent(conversationId)}/search?${sp.toString()}`
    );
  },

  ask(payload: AskRequest): Promise<AskResponse> {
    return request<AskResponse>('/ask', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },
};

export { ApiError };
