import { HttpErrorResponse } from '@angular/common/http';
import { TimeoutError } from 'rxjs';

import {
  TEXT_NO_CONNECTION,
  TEXT_NOT_PROCESSED,
  TEXT_UNAVAILABLE,
  describeFailure,
} from './chat-error';

const CONVERSATION = '3f1c2b9e-0000-4000-8000-000000000001';

function apiError(status: number, code?: string, conversationId?: string): HttpErrorResponse {
  const error = code
    ? { error: { code, message: 'detalle técnico' }, ...(conversationId ? { conversation_id: conversationId } : {}) }
    : '<html>error</html>';
  return new HttpErrorResponse({ status, error });
}

describe('describeFailure (tabla de errores de la US #3)', () => {
  it.each([
    [504, 'agent_timeout', TEXT_NOT_PROCESSED, true],
    [502, 'agent_unavailable', TEXT_UNAVAILABLE, true],
    [500, 'internal_error', TEXT_UNAVAILABLE, true],
    [503, undefined, TEXT_UNAVAILABLE, true],
    [400, 'invalid_request', TEXT_NOT_PROCESSED, false],
    [400, 'invalid_message', TEXT_NOT_PROCESSED, false],
    [413, 'invalid_request', TEXT_NOT_PROCESSED, false],
  ])('%s %s → texto y Reintentar', (status, code, text, retryable) => {
    expect(describeFailure(apiError(status, code))).toEqual({
      kind: 'error', text, retryable, clientTimeout: false, conversationId: undefined,
    });
  });

  it('sin respuesta del servidor (status 0) → error de conexión con Reintentar', () => {
    const failure = describeFailure(new HttpErrorResponse({ status: 0, error: new ProgressEvent('error') }));
    expect(failure).toEqual({ kind: 'error', text: TEXT_NO_CONNECTION, retryable: true, clientTimeout: false });
  });

  it('los 6 minutos del frontend agotados → error de conexión y aviso al backend', () => {
    expect(describeFailure(new TimeoutError())).toEqual({
      kind: 'error', text: TEXT_NO_CONNECTION, retryable: true, clientTimeout: true,
    });
  });

  it('conserva el conversation_id que devuelve el error', () => {
    expect(describeFailure(apiError(502, 'agent_unavailable', CONVERSATION))).toMatchObject({
      conversationId: CONVERSATION,
    });
  });

  it('409 request_cancelled y 404 conversation_not_found no muestran error', () => {
    expect(describeFailure(apiError(409, 'request_cancelled', CONVERSATION))).toEqual({
      kind: 'cancelled', conversationId: CONVERSATION,
    });
    expect(describeFailure(apiError(404, 'conversation_not_found'))).toEqual({ kind: 'not_found' });
  });
});
