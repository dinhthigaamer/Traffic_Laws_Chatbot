export interface SourceMetadata {
  page?: number;
  chunk_id?: number;
  title?: string;
  [key: string]: unknown;
}

export interface SourceChunk {
  text: string;
  source: string;
  score?: number | null;
  metadata?: SourceMetadata;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  rewritten_query?: string | null;
  sources?: SourceChunk[];
  latency_ms?: number | null;
  created_at: string;
}

export interface ConversationSummary {
  conversation_id: string;
  user_id?: string | null;
  title: string;
  summary?: string | null;
  message_count: number;
  is_archived: boolean;
  last_message_at: string;
  created_at: string;
  updated_at: string;
}

export interface ConversationDetail extends ConversationSummary {
  messages: ChatMessage[];
}

export interface ConversationListResponse {
  items: ConversationSummary[];
  total: number;
}

export interface SearchMessagesResponse {
  conversation_id: string;
  query: string;
  items: ChatMessage[];
  total: number;
}

export interface AskRequest {
  text: string;
  conversation_id?: string | null;
  history_limit?: number;
  user_id?: string | null;
}

export interface AskResponse {
  conversation_id: string;
  message_id: string;
  answer: string;
  rewritten_query?: string | null;
  context: SourceChunk[];
}

export interface HealthResponse {
  status: string;
}
