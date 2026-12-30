import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { AlertController, AlertOptions, IonicModule } from '@ionic/angular/lazy';

import { environment } from '../../environments/environment';
import { ChatPage } from './chat.page';
import { MessageComponent } from './message.component';

const API = environment.chatApiUrl;
const CONV = '3f1c2b9e-0000-4000-8000-000000000001';

describe('ChatPage', () => {
  let fixture: ComponentFixture<ChatPage>;
  let http: HttpTestingController;
  let alertOptions: AlertOptions | undefined;

  const el = () => fixture.nativeElement as HTMLElement;
  const textarea = () => el().querySelector('textarea') as HTMLTextAreaElement;
  const sendButton = () => el().querySelector('button.send') as HTMLButtonElement | null;
  const newButton = () => el().querySelector('button[aria-label="Nueva conversación"]') as HTMLButtonElement;

  function type(text: string): void {
    textarea().value = text;
    textarea().dispatchEvent(new Event('input'));
    fixture.detectChanges();
  }

  function pressEnter(shiftKey = false): void {
    textarea().dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', shiftKey, cancelable: true }));
    fixture.detectChanges();
  }

  function sendAndAnswer(text: string): void {
    type(text);
    pressEnter();
    http.expectOne(`${API}/messages`).flush({
      conversation_id: CONV,
      user_message: { id: 1, author: 'user', content: text, created_at: '2026-12-17T20:00:00+00:00', status: null },
      reply: { id: 2, author: 'assistant', content: '**Hola**', created_at: '2026-12-17T20:00:01+00:00', status: 'ok' },
    });
    fixture.detectChanges();
  }

  function setup(): void {
    TestBed.configureTestingModule({
      declarations: [ChatPage, MessageComponent],
      imports: [IonicModule.forRoot()],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        {
          provide: AlertController,
          useValue: {
            create: async (options: AlertOptions) => {
              alertOptions = options;
              return { present: async () => undefined };
            },
          },
        },
      ],
    });
    http = TestBed.inject(HttpTestingController);
    fixture = TestBed.createComponent(ChatPage);
    fixture.detectChanges();
  }

  beforeEach(() => {
    localStorage.clear();
    alertOptions = undefined;
    setup();
  });

  afterEach(() => {
    // El chat pide las preguntas frecuentes al montarse (specs/faq.md); aquí no importan.
    http.match(`${API}/faqs`).forEach((req) => req.flush({ faqs: [] }));
    http.verify();
  });

  it('muestra la conversación vacía y el aviso de anonimato', () => {
    expect(el().textContent).toContain('¿En qué puedo ayudarte?');
    expect(el().textContent).toContain('Consulta sobre cursadas, finales, cartelera y trámites de la Facultad de Informática.');
    expect(el().textContent).toContain('Anónimo · La IA puede cometer errores');
    expect(newButton().disabled).toBe(true);
  });

  it('Enviar está deshabilitado con el campo vacío o con más de 1000 caracteres', () => {
    expect(sendButton()!.disabled).toBe(true);
    type('   ');
    expect(sendButton()!.disabled).toBe(true);
    type('x'.repeat(1001));
    expect(sendButton()!.disabled).toBe(true);
    expect(el().querySelector('.counter')?.textContent).toContain('Máximo 1000 caracteres');
    type('x'.repeat(1000));
    expect(sendButton()!.disabled).toBe(false);
  });

  it('Shift+Enter no envía', () => {
    type('Hola');
    pressEnter(true);
    http.expectNone(`${API}/messages`);
  });

  it('durante la consulta bloquea el campo y cambia Enviar por Cancelar', () => {
    type('Hola');
    pressEnter();
    const req = http.expectOne(`${API}/messages`);

    expect(textarea().disabled).toBe(true);
    expect(el().querySelector('form.composer')!.classList).toContain('locked');
    // Texto del mockup *-enviando (D-014.6; antes "Espera la respuesta…").
    expect(textarea().placeholder).toBe('Esperando respuesta…');
    expect(textarea().value).toBe('');
    expect(sendButton()).toBeNull();
    expect(el().textContent).toContain('Procesando tu consulta');

    (el().querySelector('button.cancel') as HTMLButtonElement).click();
    fixture.detectChanges();

    expect(req.cancelled).toBe(true);
    http.expectOne(`${API}/requests/${(req.request.body as { request_id: string }).request_id}/cancel`)
      .flush({ conversation_id: CONV });
    fixture.detectChanges();
    expect(el().querySelector('.notice')?.textContent).toContain('Cancelaste la consulta.');
    expect(textarea().disabled).toBe(false);
    expect(el().querySelector('form.composer')!.classList).not.toContain('locked');
  });

  it('la advertencia con Reintentar no tiene cruz; cuando la conversación sigue, se puede quitar', () => {
    type('Hola');
    pressEnter();
    http.expectOne(`${API}/messages`).flush(
      { error: { code: 'agent_unavailable', message: 'x' }, conversation_id: CONV },
      { status: 502, statusText: 'Bad Gateway' },
    );
    fixture.detectChanges();
    expect(el().querySelector('.retry')).not.toBeNull();
    expect(el().querySelector('.dismiss')).toBeNull();

    sendAndAnswer('Otra');
    expect(el().querySelector('.retry')).toBeNull();
    (el().querySelector('.dismiss') as HTMLButtonElement).click();
    fixture.detectChanges();

    expect(el().querySelectorAll('app-message').length).toBe(3);
    expect(el().textContent).not.toContain('Servicio de la Facultad fuera de servicio');
  });

  it('"Nueva conversación" pide confirmación con los textos de la US #4', async () => {
    sendAndAnswer('Hola');
    expect(el().querySelector('app-message strong')?.textContent).toBe('Hola');
    expect(newButton().disabled).toBe(false);

    newButton().click();
    await fixture.whenStable();

    expect(alertOptions?.header).toBe('¿Iniciar una nueva conversación?');
    expect(alertOptions?.message).toBe('Se eliminará la conversación actual de este dispositivo y no podrás recuperarla.');
    const buttons = alertOptions?.buttons as { text: string; role: string; handler?: () => void }[];
    expect(buttons.map((b) => b.text)).toEqual(['Cancelar', 'Eliminar e iniciar nueva']);

    buttons.find((b) => b.role === 'confirm')!.handler!();
    fixture.detectChanges();

    http.expectOne(`${API}/conversations/${CONV}/close`).flush({ conversation_id: CONV });
    expect(el().textContent).toContain('¿En qué puedo ayudarte?');
    expect(localStorage.getItem('chat.conversation')).toBeNull();
  });

  it('sin minimizable no muestra Minimizar; con él, lo muestra y avisa al tocarlo', () => {
    expect(el().querySelector('button.minimize')).toBeNull();

    fixture.componentRef.setInput('minimizable', true);
    fixture.detectChanges();
    let minimized = 0;
    fixture.componentInstance.minimize.subscribe(() => minimized++);
    const button = el().querySelector('button.minimize') as HTMLButtonElement;
    expect(button.getAttribute('aria-label')).toBe('Minimizar asistente');

    button.click();
    expect(minimized).toBe(1);
  });

  it('focus() va al campo; si está bloqueado, al título', () => {
    document.body.appendChild(el());
    try {
      fixture.componentInstance.focus();
      expect(document.activeElement).toBe(textarea());

      type('Hola');
      pressEnter();
      const req = http.expectOne(`${API}/messages`);
      // En jsdom el encabezado de Ionic queda invisible (sin hidratar) y no recibe el foco: se espía la llamada.
      const titleFocus = vi.spyOn(el().querySelector('#assistant-title') as HTMLElement, 'focus');
      fixture.componentInstance.focus();
      expect(titleFocus).toHaveBeenCalled();
      req.flush({ error: { code: 'invalid_request', message: 'x' } }, { status: 400, statusText: 'Bad Request' });
    } finally {
      el().remove();
    }
  });

  it('Pantalla completa solo aparece si es expandible y cambia de etiqueta según el modo', () => {
    expect(el().querySelector('button.expand')).toBeNull();

    fixture.componentRef.setInput('expandable', true);
    fixture.detectChanges();
    const toggled = vi.fn();
    fixture.componentInstance.toggleExpanded.subscribe(toggled);
    const button = () => el().querySelector('button.expand') as HTMLButtonElement;
    expect(button().getAttribute('aria-label')).toBe('Pantalla completa');

    button().click();
    expect(toggled).toHaveBeenCalledTimes(1);

    fixture.componentRef.setInput('expanded', true);
    fixture.detectChanges();
    expect(button().getAttribute('aria-label')).toBe('Reducir a ventana');
  });

  // Identidad visual, D-014 (estructura; el aspecto se prueba en el navegador).

  it('la conversación vacía tiene el ícono en círculo, el título y el subtítulo', () => {
    const empty = el().querySelector('.empty')!;
    expect(empty.querySelector('.empty-icon svg')).not.toBeNull();
    expect(empty.querySelector('h2')?.textContent).toBe('¿En qué puedo ayudarte?');
    expect(empty.querySelector('p')?.textContent).toContain('Consulta sobre cursadas');
  });

  it('"Procesando" es una burbuja del asistente con avatar, tres puntos y el texto; Cancelar tiene el arco', () => {
    type('Hola');
    pressEnter();
    const req = http.expectOne(`${API}/messages`);

    const typing = el().querySelector('.typing')!;
    expect(typing.getAttribute('role')).toBe('status');
    expect(typing.querySelector('.avatar svg')).not.toBeNull();
    expect(typing.querySelectorAll('.dots i').length).toBe(3);
    expect(typing.textContent).toContain('Procesando tu consulta…');
    expect(el().querySelector('button.cancel .spin')).not.toBeNull();

    req.flush({ error: { code: 'invalid_request', message: 'x' } }, { status: 400, statusText: 'Bad Request' });
    fixture.detectChanges();
    expect(el().querySelector('.typing')).toBeNull();
  });

  it('al recuperar muestra el esqueleto, el anillo y los textos', () => {
    TestBed.resetTestingModule();
    localStorage.setItem('chat.conversation', JSON.stringify({ id: CONV, lastActivity: Date.now() }));
    setup();
    const req = http.expectOne(`${API}/conversations/${CONV}`);

    const recovering = el().querySelector('.recovering')!;
    expect(recovering.querySelectorAll('.skeleton .sk').length).toBe(4);
    expect(recovering.querySelector('.ring')).not.toBeNull();
    expect(recovering.textContent).toContain('Recuperando tu conversación…');
    expect(recovering.textContent).toContain('Esto tomará solo unos segundos');
    expect(el().querySelector('.empty')).toBeNull();

    req.flush({ conversation_id: CONV, messages: [] });
    fixture.detectChanges();
    expect(el().querySelector('.recovering')).toBeNull();
  });

  it('la confirmación usa los estilos del asistente sin cambiar textos ni roles', async () => {
    sendAndAnswer('Hola');
    newButton().click();
    await fixture.whenStable();

    expect(alertOptions?.cssClass).toBe('assistant-confirm');
    const buttons = alertOptions?.buttons as { text: string; role: string; cssClass: string }[];
    expect(buttons.map((b) => [b.role, b.cssClass])).toEqual([
      ['cancel', 'confirm-secondary'],
      ['confirm', 'confirm-primary'],
    ]);
  });
});
