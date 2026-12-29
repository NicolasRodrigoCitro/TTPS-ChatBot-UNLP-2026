import { Injectable, computed, inject, signal } from '@angular/core';
import { Subscription } from 'rxjs';

import { ChatApiService } from './chat-api.service';
import { ApiFaq, ApiMessage } from './chat-api.types';
import { describeFailure } from './chat-error';
import { ConversationStorageService } from './conversation-storage.service';
import { newRequestId } from './request-id';

export const MAX_MESSAGE_LENGTH = 1000;
export const CANCELLED_NOTICE = 'Cancelaste la consulta.';
export const TEXT_FAQ_UNAVAILABLE = 'Esa pregunta frecuente ya no está disponible. Elige otra o escribe tu consulta.';

/** Qué repite el botón Reintentar de un error; `null`: sin Reintentar. */
export type RetryAction =
  | { kind: 'send'; text: string; faqId?: number }
  | { kind: 'restore' }
  | { kind: 'faq'; faqId: number }
  | null;

/** `faqId`: el mensaje es parte del par de una pregunta frecuente elegida (D-016.3). */
export type ChatItem =
  | { kind: 'user'; id: number; text: string; at: Date; faqId?: number }
  | { kind: 'assistant'; id: number; text: string; at: Date; faqId?: number }
  | { kind: 'error'; id: number; text: string; at: Date; retry: RetryAction }
  | { kind: 'notice'; id: number; text: string };

/** `asking`: registrando una pregunta frecuente elegida (no pasa por el agente). */
export type ChatPhase = 'idle' | 'loading' | 'sending' | 'asking';

/** Pregunta frecuente sobre la que va la próxima consulta ("Preguntar sobre esto", D-026). */
export interface FaqTopic {
  faqId: number;
  question: string;
}

/**
 * Estado del chat (specs/frontend-chat.md). Es un servicio raíz para que el widget,
 * la vista expandida y la pestaña propia compartan la misma conversación.
 */
@Injectable({ providedIn: 'root' })
export class ChatStore {
  private readonly api = inject(ChatApiService);
  private readonly storage = inject(ConversationStorageService);

  private readonly itemsSignal = signal<ChatItem[]>([]);
  private readonly phaseSignal = signal<ChatPhase>('idle');
  private readonly conversationIdSignal = signal<string | null>(null);
  private readonly restoreFailedSignal = signal(false);
  private readonly faqsSignal = signal<ApiFaq[]>([]);
  private readonly faqTopicSignal = signal<FaqTopic | null>(null);

  readonly items = this.itemsSignal.asReadonly();
  readonly phase = this.phaseSignal.asReadonly();
  readonly conversationId = this.conversationIdSignal.asReadonly();
  /** Si la recuperación falló, no se envía hasta reintentarla. */
  readonly restoreFailed = this.restoreFailedSignal.asReadonly();
  /** Publicadas, por orden. Vacía si no hay o si falló la carga: el chat funciona igual. */
  readonly faqs = this.faqsSignal.asReadonly();
  readonly faqTopic = this.faqTopicSignal.asReadonly();
  /** Se puede elegir una pregunta frecuente: mismo bloqueo que el envío. */
  readonly canAskFaq = computed(() => this.phase() === 'idle' && !this.restoreFailed());

  readonly canStartNew = computed(
    () => this.phase() === 'idle' && (this.items().length > 0 || this.conversationId() !== null),
  );
  /** El único error con Reintentar: el último elemento, si nada lo siguió. */
  readonly retryableItem = computed(() => {
    const last = this.items().at(-1);
    return this.phase() === 'idle' && last?.kind === 'error' && last.retry ? last : null;
  });

  private nextItemId = 1;
  private restored = false;
  private faqsLoaded = false;
  /** Descarta listas viejas si se piden dos seguidas. */
  private faqsRequest = 0;
  /** Cambia con cada "Nueva conversación": descarta respuestas de la anterior. */
  private epoch = 0;
  private inFlight: { requestId: string; subscription: Subscription } | null = null;

  canSend(text: string): boolean {
    const length = text.trim().length;
    return this.phase() === 'idle' && !this.restoreFailed() && length > 0 && length <= MAX_MESSAGE_LENGTH;
  }

  /** Recupera la conversación guardada en el dispositivo (US #15). Solo la primera vez. */
  restore(): void {
    if (this.restored) {
      return;
    }
    this.restored = true;
    this.load();
  }

  /** Carga las preguntas frecuentes publicadas. Solo la primera vez, salvo que se fuerce. */
  loadFaqs(force = false): void {
    if (this.faqsLoaded && !force) {
      return;
    }
    this.faqsLoaded = true;
    const request = ++this.faqsRequest;
    this.api.getFaqs().subscribe({
      next: (response) => request === this.faqsRequest && this.faqsSignal.set(response.faqs),
      error: () => request === this.faqsRequest && this.faqsSignal.set([]),
    });
  }

  send(text: string): void {
    const message = text.trim();
    if (!this.canSend(message)) {
      return;
    }
    const faqId = this.faqTopic()?.faqId;
    this.faqTopicSignal.set(null);
    this.append({ kind: 'user', text: message, at: new Date() });
    this.dispatch(message, false, faqId);
  }

  /** Elegir una pregunta frecuente: el servidor guarda el par y lo devuelve, sin consultar al agente (D-016.3). */
  askFaq(faqId: number): void {
    if (!this.canAskFaq()) {
      return;
    }
    const epoch = this.epoch;
    const conversationId = this.conversationId();
    this.phaseSignal.set('asking');
    this.api.askFaq(faqId, conversationId).subscribe({
      next: (response) => {
        if (epoch !== this.epoch) return;
        this.keepConversation(response.conversation_id);
        // Elegir otra pregunta reemplaza la referencia de "Preguntar sobre esto".
        this.faqTopicSignal.set(null);
        this.append(this.fromApi(response.user_message));
        this.append(this.fromApi(response.reply));
        this.phaseSignal.set('idle');
      },
      error: (error: unknown) => {
        if (epoch !== this.epoch) return;
        this.phaseSignal.set('idle');
        const failure = describeFailure(error);
        if (failure.kind === 'not_found' && conversationId) {
          // Como al enviar (D-008.3): la conversación ya no existe y la pregunta abre una nueva.
          this.forgetConversation();
          this.askFaq(faqId);
          return;
        }
        const retryable = failure.kind === 'error' && failure.retryable;
        if (!retryable) {
          // La pregunta pudo dejar de estar publicada (faq_not_found): se actualiza la lista.
          this.loadFaqs(true);
        }
        const text = retryable && failure.kind === 'error' ? failure.text : TEXT_FAQ_UNAVAILABLE;
        this.append({ kind: 'error', text, at: new Date(), retry: retryable ? { kind: 'faq', faqId } : null });
      },
    });
  }

  /** "Preguntar sobre esto": la próxima consulta lleva el contexto de esa pregunta frecuente (D-026). */
  askAbout(faqId: number): void {
    const question = [...this.items()].reverse().find((i) => i.kind === 'user' && i.faqId === faqId)?.text;
    if (question === undefined || this.restoreFailed()) {
      return;
    }
    this.faqTopicSignal.set({ faqId, question });
  }

  clearFaqTopic(): void {
    this.faqTopicSignal.set(null);
  }

  /** Repite lo que falló, quitando su burbuja de error (US #3 esc. 6). */
  retry(): void {
    const item = this.retryableItem();
    if (!item || item.kind !== 'error' || !item.retry) {
      return;
    }
    const action = item.retry;
    this.itemsSignal.update((items) => items.filter((i) => i !== item));
    if (action.kind === 'send') {
      this.dispatch(action.text, true, action.faqId);
    } else if (action.kind === 'faq') {
      this.askFaq(action.faqId);
    } else {
      this.load();
    }
  }

  /** Quita una advertencia que ya no ofrece Reintentar (la conversación siguió). */
  dismiss(item: ChatItem): void {
    if (item.kind !== 'error' || item === this.retryableItem()) {
      return;
    }
    this.itemsSignal.update((items) => items.filter((i) => i !== item));
  }

  /** Aborta la consulta en curso y avisa al backend (US #14). */
  cancel(): void {
    const inFlight = this.inFlight;
    if (this.phase() !== 'sending' || !inFlight) {
      return;
    }
    inFlight.subscription.unsubscribe();
    this.inFlight = null;
    this.append({ kind: 'notice', text: CANCELLED_NOTICE });
    this.phaseSignal.set('idle');
    this.notifyCancel(inFlight.requestId);
  }

  /** "Nueva conversación" confirmada: olvida el ID y da de baja la conversación (D-009). */
  reset(): void {
    if (!this.canStartNew()) {
      return;
    }
    const id = this.conversationId();
    this.epoch++;
    this.storage.forget();
    this.conversationIdSignal.set(null);
    this.restoreFailedSignal.set(false);
    this.faqTopicSignal.set(null);
    this.itemsSignal.set([]);
    if (id) {
      this.api.closeConversation(id).subscribe({ error: () => undefined });
    }
  }

  private load(): void {
    const id = this.storage.read();
    if (!id) {
      // Vencido o borrado (p. ej. desde otra pestaña) entre dos intentos: queda vacía.
      this.conversationIdSignal.set(null);
      this.restoreFailedSignal.set(false);
      return;
    }
    const epoch = this.epoch;
    this.conversationIdSignal.set(id);
    this.restoreFailedSignal.set(false);
    this.phaseSignal.set('loading');
    this.api.getConversation(id).subscribe({
      next: (response) => {
        if (epoch !== this.epoch) return;
        const items = response.messages.map((m) => this.fromApi(m));
        // Una falla seguida de una respuesta es un Reintentar que funcionó: se oculta,
        // igual que en la sesión en vivo (US #3 esc. 6).
        this.itemsSignal.set(items.filter((item, i) => !(item.kind === 'error' && items[i + 1]?.kind === 'assistant')));
        this.phaseSignal.set('idle');
      },
      error: (error: unknown) => {
        if (epoch !== this.epoch) return;
        const failure = describeFailure(error);
        if (failure.kind === 'error' && failure.retryable) {
          // Se conserva el ID: puede ser un corte momentáneo (US #15 esc. 3).
          this.restoreFailedSignal.set(true);
          this.itemsSignal.set([]);
          this.append({ kind: 'error', text: failure.text, at: new Date(), retry: { kind: 'restore' } });
        } else {
          // 404 (no existe o se dio de baja) u otro error del cliente: se olvida el ID.
          this.storage.forget();
          this.conversationIdSignal.set(null);
          this.itemsSignal.set([]);
        }
        this.phaseSignal.set('idle');
      },
    });
  }

  private dispatch(message: string, retry: boolean, faqId?: number): void {
    const epoch = this.epoch;
    const conversationId = this.conversationId();
    const requestId = newRequestId();
    if (conversationId) {
      this.storage.save(conversationId); // renueva el vencimiento de 24 h
    }
    this.phaseSignal.set('sending');

    const subscription = this.api
      .sendMessage({
        message,
        conversation_id: conversationId,
        request_id: requestId,
        retry: retry && conversationId !== null,
        // Sin conversación no hay pregunta frecuente elegida en ella: el servidor lo rechazaría.
        ...(faqId !== undefined && conversationId ? { faq_id: faqId } : {}),
      })
      .subscribe({
        next: (response) => {
          this.inFlight = null;
          if (epoch !== this.epoch) return;
          this.keepConversation(response.conversation_id);
          this.append(this.fromApi(response.reply));
          this.phaseSignal.set('idle');
        },
        error: (error: unknown) => {
          this.inFlight = null;
          if (epoch !== this.epoch) return;
          const failure = describeFailure(error);
          if (failure.kind !== 'not_found' && failure.conversationId) {
            this.keepConversation(failure.conversationId);
          }
          if (failure.kind === 'not_found' && conversationId) {
            // D-008.3: se olvida el ID y la consulta abre una conversación nueva.
            this.forgetConversation();
            this.dispatch(message, false);
            return;
          }
          if (failure.kind === 'error') {
            if (failure.clientTimeout) {
              this.notifyCancel(requestId);
            }
            this.append({
              kind: 'error',
              text: failure.text,
              at: new Date(),
              retry: failure.retryable ? { kind: 'send', text: message, ...(faqId !== undefined ? { faqId } : {}) } : null,
            });
          }
          this.phaseSignal.set('idle');
        },
      });
    // Si la respuesta fue sincrónica (tests), ya terminó y no hay nada en curso.
    if (this.phase() === 'sending' && epoch === this.epoch && !subscription.closed) {
      this.inFlight = { requestId, subscription };
    }
  }

  private notifyCancel(requestId: string): void {
    const epoch = this.epoch;
    this.api.cancelRequest(requestId).subscribe({
      next: (response) => {
        // Si era la primera consulta, así se conserva la conversación que ya se creó.
        // Si ya salió otra consulta, se ignora: esa define la conversación.
        if (epoch === this.epoch && !this.inFlight && response.conversation_id && !this.conversationId()) {
          this.keepConversation(response.conversation_id);
        }
      },
      error: () => undefined,
    });
  }

  /**
   * La conversación ya no existe: se olvida el ID. Los mensajes siguen a la vista, pero sus
   * preguntas frecuentes ya no son de la conversación nueva: sin "Preguntar sobre esto" (D-026).
   */
  private forgetConversation(): void {
    this.storage.forget();
    this.conversationIdSignal.set(null);
    this.faqTopicSignal.set(null);
    this.itemsSignal.update((items) =>
      items.map((item) => ('faqId' in item && item.faqId !== undefined ? { ...item, faqId: undefined } : item)),
    );
  }

  private keepConversation(id: string): void {
    this.conversationIdSignal.set(id);
    this.storage.save(id);
  }

  private fromApi(message: ApiMessage): ChatItem {
    const at = new Date(message.created_at);
    const id = this.nextItemId++;
    const faq = message.faq_id != null ? { faqId: message.faq_id } : {};
    if (message.author === 'user') {
      return { kind: 'user', id, text: message.content, at, ...faq };
    }
    if (message.status === 'timeout' || message.status === 'agent_error') {
      // Fallas guardadas: se ven como error, sin Reintentar (D-008.1).
      return { kind: 'error', id, text: message.content, at, retry: null };
    }
    return { kind: 'assistant', id, text: message.content, at, ...faq };
  }

  private append(item: DistributiveOmit<ChatItem, 'id'>): void {
    const withId = { ...item, id: this.nextItemId++ } as ChatItem;
    this.itemsSignal.update((items) => [...items, withId]);
  }
}

type DistributiveOmit<T, K extends keyof T> = T extends unknown ? Omit<T, K> : never;
