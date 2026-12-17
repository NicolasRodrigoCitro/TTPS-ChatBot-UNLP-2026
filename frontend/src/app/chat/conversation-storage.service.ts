import { Injectable } from '@angular/core';

export const STORAGE_KEY = 'chat.conversation';
/** El ID vence a las 24 h sin actividad (D-005). */
export const CONVERSATION_TTL_MS = 24 * 60 * 60 * 1000;

const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

interface StoredConversation {
  id: string;
  /** Epoch en ms del último envío en esta conversación. */
  lastActivity: number;
}

/** ID de la conversación en curso en `localStorage` (US #8, D-005). */
@Injectable({ providedIn: 'root' })
export class ConversationStorageService {
  /** El ID vigente, o `null`. Si está vencido o corrupto, lo borra. */
  read(now = Date.now()): string | null {
    const stored = this.parse(this.storage()?.getItem(STORAGE_KEY) ?? null);
    if (stored && now - stored.lastActivity <= CONVERSATION_TTL_MS) {
      return stored.id;
    }
    this.forget();
    return null;
  }

  /** Guarda el ID y renueva el vencimiento. */
  save(id: string, now = Date.now()): void {
    const value: StoredConversation = { id, lastActivity: now };
    try {
      this.storage()?.setItem(STORAGE_KEY, JSON.stringify(value));
    } catch {
      // Sin espacio o almacenamiento bloqueado: la conversación sigue en memoria.
    }
  }

  forget(): void {
    try {
      this.storage()?.removeItem(STORAGE_KEY);
    } catch {
      // Almacenamiento bloqueado: no hay nada que borrar.
    }
  }

  private storage(): Storage | null {
    try {
      return globalThis.localStorage ?? null;
    } catch {
      return null;
    }
  }

  private parse(raw: string | null): StoredConversation | null {
    if (!raw) {
      return null;
    }
    try {
      const value = JSON.parse(raw) as Partial<StoredConversation> | null;
      return typeof value?.id === 'string' && UUID_PATTERN.test(value.id) &&
        typeof value.lastActivity === 'number' && Number.isFinite(value.lastActivity)
        ? { id: value.id, lastActivity: value.lastActivity }
        : null;
    } catch {
      return null;
    }
  }
}
