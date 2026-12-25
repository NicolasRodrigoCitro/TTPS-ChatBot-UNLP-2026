import { HttpErrorResponse } from '@angular/common/http';
import { TimeoutError } from 'rxjs';

import { ApiErrorBody } from './chat-api.types';

// Textos de la US #3 (D-004.7), iguales a los que guarda el backend.
export const TEXT_NOT_PROCESSED = 'No pudimos procesar tu consulta en este momento.';
export const TEXT_UNAVAILABLE =
  'Servicio de la Facultad fuera de servicio. No pudimos procesar tu consulta en este momento: ' +
  'haz otra consulta o inténtalo más tarde.';
export const TEXT_NO_CONNECTION =
  'No pudimos conectarnos con el asistente. Revisa tu conexión e inténtalo de nuevo.';

export type ChatFailure =
  /** La API confirmó que la consulta se canceló: no se muestra nada. */
  | { kind: 'cancelled'; conversationId?: string }
  /** El ID no existe (o se dio de baja): se olvida, sin mostrar error. */
  | { kind: 'not_found' }
  | {
      kind: 'error';
      text: string;
      retryable: boolean;
      /** Se agotaron los 6 minutos del frontend: hay que avisar al backend. */
      clientTimeout: boolean;
      conversationId?: string;
    };

function errorBody(error: HttpErrorResponse): ApiErrorBody | null {
  const body = error.error as Partial<ApiErrorBody> | null;
  return body && typeof body === 'object' && body.error && typeof body.error.code === 'string'
    ? (body as ApiErrorBody)
    : null;
}

/** Traduce un error de la API al caso que ve el usuario (tabla de `specs/frontend-chat.md`). */
export function describeFailure(error: unknown): ChatFailure {
  if (error instanceof TimeoutError) {
    return { kind: 'error', text: TEXT_NO_CONNECTION, retryable: true, clientTimeout: true };
  }
  if (!(error instanceof HttpErrorResponse) || error.status === 0) {
    return { kind: 'error', text: TEXT_NO_CONNECTION, retryable: true, clientTimeout: false };
  }

  const body = errorBody(error);
  const conversationId = body?.conversation_id;
  const fail = (text: string, retryable: boolean): ChatFailure => ({
    kind: 'error', text, retryable, clientTimeout: false, conversationId,
  });

  switch (body?.error.code) {
    case 'request_cancelled':
      return { kind: 'cancelled', conversationId };
    case 'conversation_not_found':
      return { kind: 'not_found' };
    case 'agent_timeout':
      return fail(TEXT_NOT_PROCESSED, true);
    case 'agent_unavailable':
    case 'internal_error':
      return fail(TEXT_UNAVAILABLE, true);
    default:
      return error.status >= 500 ? fail(TEXT_UNAVAILABLE, true) : fail(TEXT_NOT_PROCESSED, false);
  }
}
