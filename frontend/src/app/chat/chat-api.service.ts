import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable, timeout } from 'rxjs';

import { environment } from '../../environments/environment';
import {
  AskFaqResponse,
  ConversationIdResponse,
  ConversationResponse,
  SendMessageRequest,
  SendMessageResponse,
  FaqsResponse,
} from './chat-api.types';

/** Llamadas a la API de chat. No guarda estado: eso lo hace `ChatStore`. */
@Injectable({ providedIn: 'root' })
export class ChatApiService {
  private readonly http = inject(HttpClient);
  private readonly baseUrl = environment.chatApiUrl;
  private readonly timeoutMs = environment.chatRequestTimeoutMs;

  /** Al vencer el tiempo emite `TimeoutError` (rxjs) y aborta la petición. */
  sendMessage(body: SendMessageRequest): Observable<SendMessageResponse> {
    return this.http
      .post<SendMessageResponse>(`${this.baseUrl}/messages`, body)
      .pipe(timeout(this.timeoutMs));
  }

  getConversation(conversationId: string): Observable<ConversationResponse> {
    return this.http
      .get<ConversationResponse>(`${this.baseUrl}/conversations/${encodeURIComponent(conversationId)}`)
      .pipe(timeout(this.timeoutMs));
  }

  cancelRequest(requestId: string): Observable<ConversationIdResponse> {
    return this.http
      .post<ConversationIdResponse>(`${this.baseUrl}/requests/${encodeURIComponent(requestId)}/cancel`, null)
      .pipe(timeout(this.timeoutMs));
  }

  /** Preguntas frecuentes publicadas, por orden (como mucho 6). */
  getFaqs(): Observable<FaqsResponse> {
    return this.http.get<FaqsResponse>(`${this.baseUrl}/faqs`).pipe(timeout(this.timeoutMs));
  }

  /** Registra en la conversación la pregunta frecuente elegida y su respuesta, sin pasar por el agente. */
  askFaq(faqId: number, conversationId: string | null): Observable<AskFaqResponse> {
    return this.http
      .post<AskFaqResponse>(`${this.baseUrl}/faqs/${faqId}/ask`, { conversation_id: conversationId })
      .pipe(timeout(this.timeoutMs));
  }

  /** Baja lógica al iniciar una nueva conversación (D-009). */
  closeConversation(conversationId: string): Observable<ConversationIdResponse> {
    return this.http
      .post<ConversationIdResponse>(`${this.baseUrl}/conversations/${encodeURIComponent(conversationId)}/close`, null)
      .pipe(timeout(this.timeoutMs));
  }
}
