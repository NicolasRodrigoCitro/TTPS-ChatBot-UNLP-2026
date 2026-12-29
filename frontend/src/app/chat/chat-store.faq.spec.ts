import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, TestRequest, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { environment } from '../../environments/environment';
import { ApiMessage, SendMessageRequest } from './chat-api.types';
import { TEXT_NO_CONNECTION } from './chat-error';
import { ChatStore, TEXT_FAQ_UNAVAILABLE } from './chat-store.service';
import { STORAGE_KEY } from './conversation-storage.service';

// Preguntas frecuentes en el estado del chat (context/specs/faq.md, D-016.3, D-026).

const API = environment.chatApiUrl;
const CONV = '3f1c2b9e-0000-4000-8000-000000000001';
const FAQ = { id: 7, question: '¿Cuándo es la inscripción?', answer: 'Del **2 al 10 de marzo**.' };

function message(author: 'user' | 'assistant', content: string, faqId: number | null = null): ApiMessage {
  return { id: 1, author, content, created_at: '2026-12-29T20:00:00+00:00', status: author === 'user' ? null : 'ok', faq_id: faqId };
}

function faqPair(conversationId = CONV) {
  return {
    conversation_id: conversationId,
    user_message: message('user', FAQ.question, FAQ.id),
    reply: message('assistant', FAQ.answer, FAQ.id),
  };
}

function storedId(): string | null {
  const raw = localStorage.getItem(STORAGE_KEY);
  return raw ? (JSON.parse(raw) as { id: string }).id : null;
}

describe('ChatStore: preguntas frecuentes', () => {
  let store: ChatStore;
  let http: HttpTestingController;

  const expectAsk = (id = FAQ.id): TestRequest => http.expectOne({ method: 'POST', url: `${API}/faqs/${id}/ask` });
  const expectSend = (): TestRequest => http.expectOne({ method: 'POST', url: `${API}/messages` });
  const sendBody = (req: TestRequest) => req.request.body as SendMessageRequest;
  const error = (code: string, status: number) => [{ error: { code, message: 'detalle' } }, { status, statusText: 'Error' }] as const;

  /** Una conversación en la que ya se eligió FAQ. */
  function choose(): void {
    store.askFaq(FAQ.id);
    expectAsk().flush(faqPair());
  }

  beforeEach(() => {
    localStorage.clear();
    TestBed.configureTestingModule({ providers: [provideHttpClient(), provideHttpClientTesting()] });
    store = TestBed.inject(ChatStore);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  describe('listado', () => {
    it('las pide una sola vez', () => {
      store.loadFaqs();
      store.loadFaqs();
      http.expectOne(`${API}/faqs`).flush({ faqs: [FAQ] });
      expect(store.faqs()).toEqual([FAQ]);
    });

    it('si fallan, queda sin preguntas y se puede seguir enviando', () => {
      store.loadFaqs();
      http.expectOne(`${API}/faqs`).flush(null, { status: 0, statusText: 'Unknown Error' });
      expect(store.faqs()).toEqual([]);
      expect(store.canSend('Hola')).toBe(true);
    });
  });

  describe('elegir una pregunta (D-016.3)', () => {
    it('sin conversación la crea, guarda el ID y muestra el par marcado', () => {
      store.askFaq(FAQ.id);

      const req = expectAsk();
      expect(req.request.body).toEqual({ conversation_id: null });
      expect(store.phase()).toBe('asking');
      expect(store.canAskFaq()).toBe(false);
      expect(store.canSend('otra')).toBe(false);

      req.flush(faqPair());
      expect(store.items().map((i) => [i.kind, i.text, 'faqId' in i ? i.faqId : undefined])).toEqual([
        ['user', FAQ.question, FAQ.id],
        ['assistant', FAQ.answer, FAQ.id],
      ]);
      expect(store.conversationId()).toBe(CONV);
      expect(storedId()).toBe(CONV);
      expect(store.phase()).toBe('idle');
    });

    it('en una conversación existente la manda con su ID', () => {
      choose();
      store.askFaq(FAQ.id);
      expect(expectAsk().request.body).toEqual({ conversation_id: CONV });
    });

    it('no se puede elegir mientras se procesa una consulta', () => {
      store.send('Hola');
      store.askFaq(FAQ.id);
      http.expectNone(`${API}/faqs/${FAQ.id}/ask`);
      expectSend().flush({ conversation_id: CONV, user_message: message('user', 'Hola'), reply: message('assistant', 'Hola') });
    });

    it('si dejó de estar publicada, avisa sin Reintentar y actualiza la lista', () => {
      store.askFaq(FAQ.id);
      expectAsk().flush(...error('faq_not_found', 404));

      expect(store.items().map((i) => [i.kind, i.text])).toEqual([['error', TEXT_FAQ_UNAVAILABLE]]);
      expect(store.retryableItem()).toBeNull();
      http.expectOne(`${API}/faqs`).flush({ faqs: [] });
      expect(store.faqs()).toEqual([]);
    });

    it('si la conversación ya no existe, la olvida y la pregunta abre una nueva (como D-008.3)', () => {
      choose();
      store.askFaq(FAQ.id);
      expectAsk().flush(...error('conversation_not_found', 404));

      const again = expectAsk();
      expect(again.request.body).toEqual({ conversation_id: null });
      again.flush(faqPair('3f1c2b9e-0000-4000-8000-000000000002'));
      expect(store.conversationId()).toBe('3f1c2b9e-0000-4000-8000-000000000002');
    });

    it('sin conexión ofrece Reintentar, que vuelve a elegirla', () => {
      store.askFaq(FAQ.id);
      expectAsk().flush(null, { status: 0, statusText: 'Unknown Error' });
      expect(store.retryableItem()?.text).toBe(TEXT_NO_CONNECTION);

      store.retry();
      expectAsk().flush(faqPair());
      expect(store.items().map((i) => i.kind)).toEqual(['user', 'assistant']);
    });
  });

  describe('"Preguntar sobre esto" (D-026)', () => {
    it('la consulta siguiente lleva faq_id y la referencia desaparece; la otra, no', () => {
      choose();
      store.askAbout(FAQ.id);
      expect(store.faqTopic()).toEqual({ faqId: FAQ.id, question: FAQ.question });

      store.send('¿Y hasta cuándo?');
      const req = expectSend();
      expect(sendBody(req).faq_id).toBe(FAQ.id);
      expect(sendBody(req).conversation_id).toBe(CONV);
      expect(store.faqTopic()).toBeNull();
      req.flush({ conversation_id: CONV, user_message: message('user', 'x'), reply: message('assistant', 'y') });

      store.send('Otra cosa');
      const next = expectSend();
      expect('faq_id' in sendBody(next)).toBe(false);
      next.flush({ conversation_id: CONV, user_message: message('user', 'x'), reply: message('assistant', 'y') });
    });

    it('quitar la referencia manda la consulta sin contexto', () => {
      choose();
      store.askAbout(FAQ.id);
      store.clearFaqTopic();
      store.send('¿Y hasta cuándo?');
      const req = expectSend();
      expect('faq_id' in sendBody(req)).toBe(false);
      req.flush({ conversation_id: CONV, user_message: message('user', 'x'), reply: message('assistant', 'y') });
    });

    it('Reintentar repite la consulta con el mismo faq_id', () => {
      choose();
      store.askAbout(FAQ.id);
      store.send('¿Y hasta cuándo?');
      expectSend().flush(...error('agent_timeout', 504));

      store.retry();
      const req = expectSend();
      expect(sendBody(req).faq_id).toBe(FAQ.id);
      expect(sendBody(req).retry).toBe(true);
      req.flush({ conversation_id: CONV, user_message: message('user', 'x'), reply: message('assistant', 'y') });
    });

    it('si la conversación ya no existe, reenvía la consulta en una nueva sin faq_id', () => {
      choose();
      store.askAbout(FAQ.id);
      store.send('¿Y hasta cuándo?');
      expectSend().flush(...error('conversation_not_found', 404));

      const again = expectSend();
      expect(sendBody(again).conversation_id).toBeNull();
      expect('faq_id' in sendBody(again)).toBe(false);
      again.flush({ conversation_id: CONV, user_message: message('user', 'x'), reply: message('assistant', 'y') });
    });

    it('si la conversación se perdió y se abrió otra, el par viejo ya no permite preguntar sobre él', () => {
      choose();
      store.send('Hola');
      expectSend().flush(...error('conversation_not_found', 404));
      expectSend().flush({ conversation_id: '3f1c2b9e-0000-4000-8000-000000000002', user_message: message('user', 'Hola'), reply: message('assistant', 'Hola') });

      store.askAbout(FAQ.id);
      expect(store.faqTopic()).toBeNull();
    });

    it('elegir otra pregunta quita la referencia anterior', () => {
      choose();
      store.askAbout(FAQ.id);
      store.askFaq(8);
      expectAsk(8).flush(faqPair());
      expect(store.faqTopic()).toBeNull();
    });

    it('si llegan dos listas, queda la del último pedido', () => {
      store.loadFaqs();
      const first = http.expectOne(`${API}/faqs`);
      store.loadFaqs(true);
      const second = http.match(`${API}/faqs`)[0];
      second.flush({ faqs: [FAQ] });
      first.flush({ faqs: [] });
      expect(store.faqs()).toEqual([FAQ]);
    });

    it('solo funciona con una pregunta elegida en esta conversación', () => {
      store.askAbout(FAQ.id);
      expect(store.faqTopic()).toBeNull();
    });

    it('"Nueva conversación" quita la referencia', () => {
      choose();
      store.askAbout(FAQ.id);
      store.reset();
      http.expectOne(`${API}/conversations/${CONV}/close`).flush({ conversation_id: CONV });
      expect(store.faqTopic()).toBeNull();
    });

    it('al recuperar la conversación, el par sigue marcado y se puede preguntar sobre él', () => {
      localStorage.setItem(STORAGE_KEY, JSON.stringify({ id: CONV, lastActivity: Date.now() }));
      store.restore();
      http.expectOne(`${API}/conversations/${CONV}`).flush({
        conversation_id: CONV,
        messages: [message('user', FAQ.question, FAQ.id), message('assistant', FAQ.answer, FAQ.id), message('user', 'Hola')],
      });

      expect(store.items().map((i) => ('faqId' in i ? i.faqId : undefined))).toEqual([FAQ.id, FAQ.id, undefined]);
      store.askAbout(FAQ.id);
      expect(store.faqTopic()?.question).toBe(FAQ.question);
    });
  });
});
