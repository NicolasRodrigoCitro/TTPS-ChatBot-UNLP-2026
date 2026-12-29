import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { IonicModule } from '@ionic/angular/lazy';

import { environment } from '../../environments/environment';
import { ApiFaq } from './chat-api.types';
import { ChatPage } from './chat.page';
import { MessageComponent } from './message.component';

// Preguntas frecuentes en la vista del chat (context/specs/faq.md: bienvenida, lista, chips,
// "Ver todas", panel lateral y "Preguntar sobre esto").

const API = environment.chatApiUrl;
const CONV = '3f1c2b9e-0000-4000-8000-000000000001';
const FAQS: ApiFaq[] = [
  { id: 7, question: '¿Cuándo es la inscripción?', answer: 'Del **2 al 10 de marzo**.' },
  { id: 8, question: '¿Dónde veo la cartelera?', answer: 'En la web de la Facultad.' },
];

describe('ChatPage: preguntas frecuentes', () => {
  let fixture: ComponentFixture<ChatPage>;
  let http: HttpTestingController;

  const el = () => fixture.nativeElement as HTMLElement;
  const all = (selector: string) => Array.from(el().querySelectorAll<HTMLElement>(selector));
  const one = (selector: string) => el().querySelector<HTMLElement>(selector);
  const textarea = () => one('textarea') as HTMLTextAreaElement;

  function setup(faqs: ApiFaq[] = FAQS, expanded = false): void {
    TestBed.configureTestingModule({
      declarations: [ChatPage, MessageComponent],
      imports: [IonicModule.forRoot()],
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    http = TestBed.inject(HttpTestingController);
    fixture = TestBed.createComponent(ChatPage);
    fixture.componentRef.setInput('expanded', expanded);
    fixture.detectChanges();
    http.expectOne(`${API}/faqs`).flush({ faqs });
    fixture.detectChanges();
  }

  function choose(faq = FAQS[0], button?: HTMLElement): void {
    (button ?? all('.faq-list .faq-card')[FAQS.indexOf(faq)]).click();
    http.expectOne(`${API}/faqs/${faq.id}/ask`).flush({
      conversation_id: CONV,
      user_message: { id: 1, author: 'user', content: faq.question, created_at: '2026-12-29T20:00:00+00:00', status: null, faq_id: faq.id },
      reply: { id: 2, author: 'assistant', content: faq.answer, created_at: '2026-12-29T20:00:00+00:00', status: 'ok', faq_id: faq.id },
    });
    fixture.detectChanges();
  }

  function type(text: string): void {
    textarea().value = text;
    textarea().dispatchEvent(new Event('input'));
    fixture.detectChanges();
  }

  beforeEach(() => localStorage.clear());
  afterEach(() => http.verify());

  it('en la conversación vacía muestra la lista, y al elegir una aparece el par marcado con la bienvenida', () => {
    setup();
    expect(one('.faq-list h3')?.textContent).toContain('Preguntas frecuentes');
    expect(all('.faq-list .faq-card').map((b) => b.textContent?.trim())).toEqual(FAQS.map((f) => f.question));
    expect(one('.welcome')).toBeNull();

    choose();

    expect(one('.faq-list')).toBeNull();
    const welcome = one('.welcome')!.textContent!;
    expect(welcome).toContain('¡Hola! Soy el asistente virtual de la Facultad de Informática.');
    expect(welcome).toContain('Elige una pregunta frecuente o escribe la tuya.');
    expect(all('app-message .row.user .text').map((p) => p.textContent)).toEqual([FAQS[0].question]);
    expect(one('app-message .faq-tag')?.textContent).toContain('Pregunta frecuente');
    expect(one('app-message .markdown strong')?.textContent).toBe('2 al 10 de marzo');
    expect(one('button.ask-about')?.textContent).toContain('Preguntar sobre esto');
  });

  it('sin preguntas no hay sección ni chips, y la bienvenida no invita a elegir', () => {
    setup([]);
    expect(one('.faq-list')).toBeNull();

    type('Hola');
    textarea().dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', cancelable: true }));
    http.expectOne(`${API}/messages`).flush({
      conversation_id: CONV,
      user_message: { id: 1, author: 'user', content: 'Hola', created_at: '2026-12-29T20:00:00+00:00', status: null },
      reply: { id: 2, author: 'assistant', content: 'Hola', created_at: '2026-12-29T20:00:00+00:00', status: 'ok' },
    });
    fixture.detectChanges();

    expect(one('.faq-chips')).toBeNull();
    expect(one('.welcome')?.textContent).not.toContain('Elige una pregunta frecuente');
    expect(one('button.ask-about')).toBeNull();
  });

  it('con mensajes muestra chips y "Ver todas", que abre la hoja; Escape la cierra sin minimizar', () => {
    setup();
    choose();

    expect(all('.faq-chip:not(.all)').map((b) => b.textContent?.trim())).toEqual(FAQS.map((f) => f.question));
    one('.faq-chip.all')!.click();
    fixture.detectChanges();

    const sheet = one('.faq-sheet [role="dialog"]')!;
    expect(sheet.getAttribute('aria-modal')).toBe('true');
    expect(el().querySelector('dialog')).toBeNull();
    expect(all('.faq-sheet .faq-card').length).toBe(2);

    const parent = vi.fn();
    el().addEventListener('keydown', parent);
    one('.faq-sheet')!.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
    fixture.detectChanges();
    expect(one('.faq-sheet')).toBeNull();
    expect(parent).not.toHaveBeenCalled();
  });

  it('con la hoja abierta lo de atrás es inerte, y al cerrarla el foco vuelve a "Ver todas"', async () => {
    setup();
    choose();
    const opener = one('.faq-chip.all')!;
    opener.click();
    fixture.detectChanges();

    for (const part of ['ion-header', 'ion-content', 'ion-footer']) {
      expect(one(part)!.hasAttribute('inert')).toBe(true);
    }
    one('.faq-sheet-close')!.click();
    fixture.detectChanges();
    await new Promise((resolve) => setTimeout(resolve));

    expect(one('ion-footer')!.hasAttribute('inert')).toBe(false);
    expect(document.activeElement).toBe(one('.faq-chip.all'));
  });

  it('si la recuperación falla, no muestra la bienvenida ni los chips sobre el error', () => {
    TestBed.resetTestingModule();
    localStorage.setItem('chat.conversation', JSON.stringify({ id: CONV, lastActivity: Date.now() }));
    TestBed.configureTestingModule({
      declarations: [ChatPage, MessageComponent],
      imports: [IonicModule.forRoot()],
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    http = TestBed.inject(HttpTestingController);
    fixture = TestBed.createComponent(ChatPage);
    fixture.detectChanges();
    http.expectOne(`${API}/faqs`).flush({ faqs: FAQS });
    http.expectOne(`${API}/conversations/${CONV}`).flush(null, { status: 0, statusText: 'Unknown Error' });
    fixture.detectChanges();

    expect(one('app-message .row.error')).not.toBeNull();
    expect(one('.welcome')).toBeNull();
    expect(one('.faq-chips')).toBeNull();
  });

  it('la bienvenida queda fuera de la región que lee el lector de pantalla', () => {
    setup();
    choose();
    expect(one('.welcome')!.closest('[aria-live]')).toBeNull();
    expect(one('app-message')!.closest('[aria-live]')).not.toBeNull();
  });

  it('elegir en la hoja la cierra y registra la pregunta', () => {
    setup();
    choose();
    one('.faq-chip.all')!.click();
    fixture.detectChanges();

    choose(FAQS[1], all('.faq-sheet .faq-card')[1]);

    expect(one('.faq-sheet')).toBeNull();
    expect(all('app-message .row.user .text').map((p) => p.textContent)).toEqual([FAQS[0].question, FAQS[1].question]);
  });

  it('"Preguntar sobre esto" muestra la referencia, la consulta lleva faq_id y la cruz la quita', () => {
    setup();
    choose();
    one('button.ask-about')!.click();
    fixture.detectChanges();

    expect(one('.faq-topic')?.textContent).toContain(`Sobre: ${FAQS[0].question}`);
    expect(one('.faq-chips')).toBeNull();
    one('.faq-topic button')!.click();
    fixture.detectChanges();
    expect(one('.faq-topic')).toBeNull();

    one('button.ask-about')!.click();
    fixture.detectChanges();
    type('¿Y hasta cuándo?');
    textarea().dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', cancelable: true }));
    const req = http.expectOne(`${API}/messages`);
    expect(req.request.body.faq_id).toBe(FAQS[0].id);
    fixture.detectChanges();
    expect(one('.faq-topic')).toBeNull();

    // Durante la consulta no se puede elegir otra pregunta ni volver a pedir el contexto.
    expect(all('.faq-chip:not(.all)').every((b) => (b as HTMLButtonElement).disabled)).toBe(true);
    expect((one('button.ask-about') as HTMLButtonElement).disabled).toBe(true);
    req.flush({
      conversation_id: CONV,
      user_message: { id: 3, author: 'user', content: '¿Y hasta cuándo?', created_at: '2026-12-29T20:00:00+00:00', status: null },
      reply: { id: 4, author: 'assistant', content: 'Hasta el 10.', created_at: '2026-12-29T20:00:00+00:00', status: 'ok' },
    });
  });

  it('en pantalla completa hay un panel lateral con las preguntas', () => {
    setup(FAQS, true);
    expect(one('.faq-side')).toBeNull(); // vacía: la lista ya está en el centro

    choose();
    expect(all('.faq-side .faq-card').map((b) => b.textContent?.trim())).toEqual(FAQS.map((f) => f.question));
  });
});
