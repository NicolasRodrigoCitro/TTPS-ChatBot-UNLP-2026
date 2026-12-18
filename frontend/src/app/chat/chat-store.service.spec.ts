import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, TestRequest, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { environment } from '../../environments/environment';
import { ApiMessage, SendMessageRequest } from './chat-api.types';
import { TEXT_NO_CONNECTION, TEXT_NOT_PROCESSED, TEXT_UNAVAILABLE } from './chat-error';
import { CANCELLED_NOTICE, ChatStore } from './chat-store.service';
import { CONVERSATION_TTL_MS, STORAGE_KEY } from './conversation-storage.service';

const API = environment.chatApiUrl;
const CONV = '3f1c2b9e-0000-4000-8000-000000000001';
const OTHER = '3f1c2b9e-0000-4000-8000-000000000002';
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;

function apiMessage(author: 'user' | 'assistant', content: string, status: ApiMessage['status'] = null): ApiMessage {
  return { id: 1, author, content, created_at: '2026-12-17T20:00:00+00:00', status };
}

function okReply(conversationId = CONV, content = 'Respuesta **útil**') {
  return {
    conversation_id: conversationId,
    user_message: apiMessage('user', 'x'),
    reply: apiMessage('assistant', content, 'ok'),
  };
}

function apiError(code: string, status: number, conversationId?: string) {
  return {
    body: { error: { code, message: 'detalle' }, ...(conversationId ? { conversation_id: conversationId } : {}) },
    opts: { status, statusText: 'Error' },
  };
}

function storedId(): string | null {
  const raw = localStorage.getItem(STORAGE_KEY);
  return raw ? (JSON.parse(raw) as { id: string }).id : null;
}

function storeId(id: string, lastActivity = Date.now()): void {
  localStorage.setItem(STORAGE_KEY, JSON.stringify({ id, lastActivity }));
}

describe('ChatStore', () => {
  let store: ChatStore;
  let http: HttpTestingController;

  const kinds = () => store.items().map((i) => i.kind);
  const texts = () => store.items().map((i) => i.text);
  const expectSend = (): TestRequest => http.expectOne({ method: 'POST', url: `${API}/messages` });
  const body = (req: TestRequest) => req.request.body as SendMessageRequest;

  beforeEach(() => {
    localStorage.clear();
    TestBed.configureTestingModule({ providers: [provideHttpClient(), provideHttpClientTesting()] });
    store = TestBed.inject(ChatStore);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    vi.useRealTimers();
    http.verify();
  });

  describe('enviar (US #2, #3)', () => {
    it('la primera consulta crea la conversación y guarda su ID', () => {
      store.send('  ¿Cuándo abre la inscripción?  ');

      const req = expectSend();
      expect(body(req)).toEqual({
        message: '¿Cuándo abre la inscripción?',
        conversation_id: null,
        request_id: expect.stringMatching(UUID),
        retry: false,
      });
      expect(store.phase()).toBe('sending');
      expect(store.canSend('otra')).toBe(false);

      req.flush(okReply());

      expect(kinds()).toEqual(['user', 'assistant']);
      expect(texts()).toEqual(['¿Cuándo abre la inscripción?', 'Respuesta **útil**']);
      expect(store.phase()).toBe('idle');
      expect(store.conversationId()).toBe(CONV);
      expect(storedId()).toBe(CONV);
    });

    it('la segunda consulta lleva el ID y renueva el vencimiento', () => {
      storeId(CONV, Date.now() - 1000 * 60 * 60);
      store.restore();
      http.expectOne(`${API}/conversations/${CONV}`).flush({ conversation_id: CONV, messages: [] });
      const before = (JSON.parse(localStorage.getItem(STORAGE_KEY)!) as { lastActivity: number }).lastActivity;

      store.send('Otra');
      const req = expectSend();

      expect(body(req).conversation_id).toBe(CONV);
      const after = (JSON.parse(localStorage.getItem(STORAGE_KEY)!) as { lastActivity: number }).lastActivity;
      expect(after).toBeGreaterThan(before);
      req.flush(okReply());
    });

    it.each(['', '   ', 'x'.repeat(1001)])('no envía un texto inválido (%#)', (text) => {
      store.send(text);
      http.expectNone(`${API}/messages`);
      expect(store.items()).toEqual([]);
    });

    it('acepta 1000 caracteres', () => {
      store.send('x'.repeat(1000));
      expectSend().flush(okReply());
      expect(kinds()).toEqual(['user', 'assistant']);
    });
  });

  describe('errores y Reintentar (US #3, D-008)', () => {
    it.each([
      ['agent_timeout', 504, TEXT_NOT_PROCESSED],
      ['agent_unavailable', 502, TEXT_UNAVAILABLE],
      ['internal_error', 500, TEXT_UNAVAILABLE],
    ])('%s muestra su texto con Reintentar y conserva el conversation_id', (code, status, text) => {
      store.send('Hola');
      const { body: errorBody, opts } = apiError(code, status, CONV);
      expectSend().flush(errorBody, opts);

      expect(kinds()).toEqual(['user', 'error']);
      expect(store.items()[1].text).toBe(text);
      expect(store.retryableItem()).toBe(store.items()[1]);
      expect(storedId()).toBe(CONV);
    });

    it('sin conexión muestra el error de conexión con Reintentar', () => {
      store.send('Hola');
      expectSend().error(new ProgressEvent('error'));

      expect(store.items()[1]).toMatchObject({ kind: 'error', text: TEXT_NO_CONNECTION });
      expect(store.retryableItem()).not.toBeNull();
    });

    it('un 400 se muestra sin Reintentar', () => {
      store.send('Hola');
      const { body: errorBody, opts } = apiError('invalid_message', 400);
      expectSend().flush(errorBody, opts);

      expect(store.items()[1]).toMatchObject({ kind: 'error', text: TEXT_NOT_PROCESSED, retry: null });
      expect(store.retryableItem()).toBeNull();
    });

    it('Reintentar reenvía con retry: true sin duplicar el mensaje en pantalla', () => {
      store.send('Hola');
      const first = expectSend();
      const firstRequestId = body(first).request_id;
      const { body: errorBody, opts } = apiError('agent_unavailable', 502, CONV);
      first.flush(errorBody, opts);

      store.retry();

      const second = expectSend();
      expect(body(second)).toEqual({
        message: 'Hola', conversation_id: CONV, request_id: expect.stringMatching(UUID), retry: true,
      });
      expect(body(second).request_id).not.toBe(firstRequestId);
      expect(kinds()).toEqual(['user']);
      expect(store.phase()).toBe('sending');

      second.flush(okReply());
      expect(kinds()).toEqual(['user', 'assistant']);
    });

    it('Reintentar la primera consulta sin ID conocido va sin retry', () => {
      store.send('Hola');
      expectSend().error(new ProgressEvent('error'));

      store.retry();

      const req = expectSend();
      expect(body(req)).toMatchObject({ message: 'Hola', conversation_id: null, retry: false });
      req.flush(okReply());
      expect(kinds()).toEqual(['user', 'assistant']);
    });

    it('a los 100 s aborta la petición y avisa al backend para cancelarla', () => {
      vi.useFakeTimers();
      store.send('Hola');
      const req = expectSend();
      const requestId = body(req).request_id;

      vi.advanceTimersByTime(environment.chatRequestTimeoutMs);

      expect(req.cancelled).toBe(true);
      http.expectOne({ method: 'POST', url: `${API}/requests/${requestId}/cancel` })
        .flush({ conversation_id: CONV });
      expect(store.items()[1]).toMatchObject({ kind: 'error', text: TEXT_NO_CONNECTION });
      expect(storedId()).toBe(CONV);
    });

    it('404 en el envío: olvida el ID y reenvía como conversación nueva, sin error (D-008.3)', () => {
      storeId(CONV);
      store.restore();
      http.expectOne(`${API}/conversations/${CONV}`).flush({ conversation_id: CONV, messages: [] });

      store.send('Hola');
      const { body: errorBody, opts } = apiError('conversation_not_found', 404);
      expectSend().flush(errorBody, opts);

      const resend = expectSend();
      expect(body(resend)).toMatchObject({ message: 'Hola', conversation_id: null, retry: false });
      resend.flush(okReply(OTHER));

      expect(kinds()).toEqual(['user', 'assistant']);
      expect(storedId()).toBe(OTHER);
    });
  });

  describe('quitar advertencias', () => {
    it('quita un error que ya no ofrece Reintentar, pero no el que sí lo ofrece', () => {
      store.send('Hola');
      const { body: errorBody, opts } = apiError('agent_unavailable', 502, CONV);
      expectSend().flush(errorBody, opts);
      const error = store.items()[1];

      store.dismiss(error);
      expect(kinds()).toEqual(['user', 'error']);

      store.send('Otra');
      expectSend().flush(okReply());
      store.dismiss(error);

      expect(kinds()).toEqual(['user', 'user', 'assistant']);
    });

    it('no quita mensajes que no son errores', () => {
      store.send('Hola');
      expectSend().flush(okReply());
      store.dismiss(store.items()[1]);
      expect(kinds()).toEqual(['user', 'assistant']);
    });
  });

  describe('cancelar (US #14)', () => {
    it('aborta, avisa al backend, muestra el aviso y desbloquea', () => {
      store.send('Hola');
      const req = expectSend();
      const requestId = body(req).request_id;

      store.cancel();

      expect(req.cancelled).toBe(true);
      http.expectOne({ method: 'POST', url: `${API}/requests/${requestId}/cancel` })
        .flush({ conversation_id: CONV });
      expect(kinds()).toEqual(['user', 'notice']);
      expect(store.items()[1].text).toBe(CANCELLED_NOTICE);
      expect(store.phase()).toBe('idle');
      expect(store.retryableItem()).toBeNull();
      expect(store.canSend('Otra')).toBe(true);
      expect(storedId()).toBe(CONV);
    });

    it('el ID del cancel no reemplaza al que ya había', () => {
      storeId(CONV);
      store.restore();
      http.expectOne(`${API}/conversations/${CONV}`).flush({ conversation_id: CONV, messages: [] });
      store.send('Hola');
      const requestId = body(expectSend()).request_id;
      store.cancel();
      http.expectOne(`${API}/requests/${requestId}/cancel`).flush({ conversation_id: OTHER });

      expect(store.conversationId()).toBe(CONV);
    });

    it('si ya salió otra consulta, se ignora el ID que trae el cancel', () => {
      store.send('Hola');
      const requestId = body(expectSend()).request_id;
      store.cancel();
      const cancelReq = http.expectOne(`${API}/requests/${requestId}/cancel`);
      store.send('Otra');
      const second = expectSend();

      cancelReq.flush({ conversation_id: CONV });
      expect(store.conversationId()).toBeNull();

      second.flush(okReply(OTHER));
      expect(store.conversationId()).toBe(OTHER);
    });

    it('si el cancel falla, igual queda cancelada en pantalla', () => {
      store.send('Hola');
      const requestId = body(expectSend()).request_id;
      store.cancel();
      http.expectOne(`${API}/requests/${requestId}/cancel`).error(new ProgressEvent('error'));

      expect(kinds()).toEqual(['user', 'notice']);
      expect(store.conversationId()).toBeNull();
    });
  });

  describe('recuperar (US #8, #15)', () => {
    it('muestra los mensajes guardados; las fallas, como error sin Reintentar', () => {
      storeId(CONV);
      store.restore();
      expect(store.phase()).toBe('loading');

      http.expectOne({ method: 'GET', url: `${API}/conversations/${CONV}` }).flush({
        conversation_id: CONV,
        messages: [
          apiMessage('user', 'Primera'),
          apiMessage('assistant', 'Respuesta', 'ok'),
          apiMessage('user', 'Segunda'),
          apiMessage('assistant', TEXT_NOT_PROCESSED, 'timeout'),
        ],
      });

      expect(kinds()).toEqual(['user', 'assistant', 'user', 'error']);
      expect(store.retryableItem()).toBeNull();
      expect(store.phase()).toBe('idle');
      const first = store.items()[0];
      expect(first.kind !== 'notice' && first.at.toISOString()).toBe('2026-12-17T20:00:00.000Z');
    });

    it('oculta la falla que se resolvió con Reintentar (seguida de una respuesta)', () => {
      storeId(CONV);
      store.restore();
      http.expectOne(`${API}/conversations/${CONV}`).flush({
        conversation_id: CONV,
        messages: [
          apiMessage('user', 'Hola'),
          apiMessage('assistant', TEXT_UNAVAILABLE, 'agent_error'),
          apiMessage('assistant', 'Respuesta', 'ok'),
          apiMessage('user', 'Otra'),
          apiMessage('assistant', TEXT_NOT_PROCESSED, 'timeout'),
          apiMessage('user', 'Una más'),
        ],
      });

      expect(kinds()).toEqual(['user', 'assistant', 'user', 'error', 'user']);
    });

    it('sin ID, o con el ID vencido, no llama a la API', () => {
      storeId(CONV, Date.now() - CONVERSATION_TTL_MS - 1);
      store.restore();

      http.expectNone(`${API}/conversations/${CONV}`);
      expect(localStorage.getItem(STORAGE_KEY)).toBeNull();
      expect(store.items()).toEqual([]);
    });

    it('refresh() vuelve a leer la conversación que dejó la pestaña propia (D-012)', () => {
      storeId(CONV);
      store.restore();
      http.expectOne(`${API}/conversations/${CONV}`).flush({ conversation_id: CONV, messages: [] });

      const other = '3f1c2b9e-0000-4000-8000-000000000002';
      storeId(other);
      store.refresh();
      expect(store.phase()).toBe('loading');
      http.expectOne(`${API}/conversations/${other}`).flush({
        conversation_id: other,
        messages: [{ id: 1, author: 'user', content: 'Hola', created_at: '2026-12-17T20:00:00+00:00', status: null }],
      });
      expect(store.conversationId()).toBe(other);
      expect(texts()).toEqual(['Hola']);

      // Si la pestaña propia inició una nueva conversación y no envió nada, queda vacía.
      localStorage.removeItem(STORAGE_KEY);
      store.refresh();
      expect(store.conversationId()).toBeNull();
      expect(store.items()).toEqual([]);
      expect(store.phase()).toBe('idle');
    });

    it('refresh() no interrumpe una consulta en curso', () => {
      store.send('Hola');
      store.refresh();
      expect(store.phase()).toBe('sending');
      expect(texts()).toEqual(['Hola']);
      expectSend();
    });

    it('404: olvida el ID y muestra la conversación vacía', () => {
      storeId(CONV);
      store.restore();
      const { body: errorBody, opts } = apiError('conversation_not_found', 404);
      http.expectOne(`${API}/conversations/${CONV}`).flush(errorBody, opts);

      expect(localStorage.getItem(STORAGE_KEY)).toBeNull();
      expect(store.conversationId()).toBeNull();
      expect(store.items()).toEqual([]);
    });

    it('sin conexión: conserva el ID, muestra el error y Reintentar repite la recuperación', () => {
      storeId(CONV);
      store.restore();
      http.expectOne(`${API}/conversations/${CONV}`).error(new ProgressEvent('error'));

      expect(storedId()).toBe(CONV);
      expect(store.items()[0]).toMatchObject({ kind: 'error', text: TEXT_NO_CONNECTION, retry: { kind: 'restore' } });
      expect(store.canSend('Hola')).toBe(false);

      store.retry();
      http.expectOne(`${API}/conversations/${CONV}`).flush({ conversation_id: CONV, messages: [] });

      expect(store.items()).toEqual([]);
      expect(store.canSend('Hola')).toBe(true);
    });

    it('si el ID desaparece antes de reintentar, desbloquea y queda vacía', () => {
      storeId(CONV);
      store.restore();
      http.expectOne(`${API}/conversations/${CONV}`).error(new ProgressEvent('error'));
      localStorage.clear();

      store.retry();

      expect(store.items()).toEqual([]);
      expect(store.conversationId()).toBeNull();
      expect(store.canSend('x')).toBe(true);
    });

    it('recupera solo una vez', () => {
      storeId(CONV);
      store.restore();
      store.restore();
      http.expectOne(`${API}/conversations/${CONV}`).flush({ conversation_id: CONV, messages: [] });
    });
  });

  describe('nueva conversación (US #4, D-009)', () => {
    it('no se puede con la conversación vacía ni durante una consulta', () => {
      expect(store.canStartNew()).toBe(false);
      store.send('Hola');
      expect(store.canStartNew()).toBe(false);
      expectSend().flush(okReply());
      expect(store.canStartNew()).toBe(true);
    });

    it('olvida el ID, vacía la pantalla y da de baja la conversación', () => {
      store.send('Hola');
      expectSend().flush(okReply());

      store.reset();

      expect(store.items()).toEqual([]);
      expect(store.conversationId()).toBeNull();
      expect(localStorage.getItem(STORAGE_KEY)).toBeNull();
      http.expectOne({ method: 'POST', url: `${API}/conversations/${CONV}/close` }).flush({ conversation_id: CONV });
    });

    it('una respuesta tardía del cancel no revive la conversación anterior', () => {
      store.send('Hola');
      const requestId = body(expectSend()).request_id;
      store.cancel();
      const cancelReq = http.expectOne(`${API}/requests/${requestId}/cancel`);

      store.reset();
      cancelReq.flush({ conversation_id: CONV });

      expect(store.conversationId()).toBeNull();
      expect(localStorage.getItem(STORAGE_KEY)).toBeNull();
    });
  });
});
