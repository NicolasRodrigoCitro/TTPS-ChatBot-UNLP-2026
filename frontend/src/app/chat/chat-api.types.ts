// Contrato de la API de chat (context/specs/backend-api-chat.md), verificado en
// backend-flask/src/web/controllers/chat_api_controller.py y chat_service.py.

export type ApiAuthor = 'user' | 'assistant';

/** `null` en los mensajes del usuario. */
export type ApiMessageStatus = 'ok' | 'timeout' | 'agent_error' | 'no_info' | null;

export interface ApiMessage {
  id: number;
  author: ApiAuthor;
  content: string;
  /** ISO 8601 en UTC (`+00:00`). */
  created_at: string;
  status: ApiMessageStatus;
}

export interface SendMessageRequest {
  message: string;
  conversation_id: string | null;
  request_id: string;
  retry: boolean;
}

export interface SendMessageResponse {
  conversation_id: string;
  user_message: ApiMessage;
  reply: ApiMessage;
}

export interface ConversationResponse {
  conversation_id: string;
  messages: ApiMessage[];
}

export interface ConversationIdResponse {
  conversation_id: string | null;
}

export interface ApiErrorBody {
  error: { code: string; message: string };
  /** Presente si el mensaje del usuario ya se había guardado. */
  conversation_id?: string;
}
