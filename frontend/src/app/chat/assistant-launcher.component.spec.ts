import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { By } from '@angular/platform-browser';
import { IonicModule } from '@ionic/angular/lazy';

import { environment } from '../../environments/environment';
import { AssistantLauncherComponent, PEEK_MS } from './assistant-launcher.component';
import { ChatStore } from './chat-store.service';
import { ChatPage } from './chat.page';
import { MessageComponent } from './message.component';

const API = environment.chatApiUrl;
const CONV = '3f1c2b9e-0000-4000-8000-000000000001';

const userMessage = (content: string) => ({ id: 1, author: 'user', content, created_at: '2026-12-17T20:00:00+00:00', status: null });
const reply = (content: string) => ({ id: 2, author: 'assistant', content, created_at: '2026-12-17T20:00:01+00:00', status: 'ok' });

describe('AssistantLauncherComponent', () => {
  let fixture: ComponentFixture<AssistantLauncherComponent>;
  let http: HttpTestingController;

  const el = () => fixture.nativeElement as HTMLElement;
  const launcher = () => el().querySelector('button.assistant-launcher') as HTMLButtonElement;
  const panel = () => el().querySelector('#assistant-panel') as HTMLElement;
  const textarea = () => el().querySelector('textarea') as HTMLTextAreaElement;
  const isClosed = () => panel().classList.contains('closed') && panel().hasAttribute('inert');
  const expandButton = () => el().querySelector('button.expand') as HTMLButtonElement;
  const minimizeButton = () => el().querySelector('button.minimize') as HTMLButtonElement;

  function setup(saved?: { id: string; lastActivity: number }): void {
    if (saved) {
      localStorage.setItem('chat.conversation', JSON.stringify(saved));
    }
    fixture = TestBed.createComponent(AssistantLauncherComponent);
    fixture.detectChanges();
  }

  async function render(): Promise<void> {
    fixture.detectChanges();
    await fixture.whenStable();
  }

  async function open(): Promise<void> {
    launcher().click();
    await render();
  }

  function type(text: string): void {
    textarea().value = text;
    textarea().dispatchEvent(new Event('input'));
    fixture.detectChanges();
  }

  beforeEach(() => {
    localStorage.clear();
    TestBed.configureTestingModule({
      declarations: [AssistantLauncherComponent, ChatPage, MessageComponent],
      imports: [IonicModule.forRoot()],
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    // El chat pide las preguntas frecuentes al montarse (specs/faq.md); aquí no importan.
    http.match(`${API}/faqs`).forEach((req) => req.flush({ faqs: [] }));
    http.verify();
  });

  it('sin conversación muestra "¿Necesitas ayuda?" y no crea el chat hasta abrirlo', () => {
    setup();
    http.expectNone(() => true);
    expect(launcher().hidden).toBe(false);
    expect(launcher().getAttribute('aria-label')).toBe('Abrir asistente virtual');
    expect(launcher().getAttribute('aria-expanded')).toBe('false');
    expect(launcher().getAttribute('aria-controls')).toBe('assistant-panel');
    expect(launcher().textContent).toContain('¿Necesitas ayuda?');
    expect(launcher().textContent).toContain('Pregúntale al asistente');
    expect(launcher().textContent).not.toContain('conversación en curso');
    expect(launcher().querySelector('.dot')).toBeNull();
    expect(isClosed()).toBe(true);
    expect(el().querySelector('app-chat')).toBeNull();
  });

  it('al tocarlo abre el widget con "Asistente virtual", Nueva conversación y Minimizar, y pone el foco en el campo', async () => {
    setup();
    await open();

    expect(isClosed()).toBe(false);
    expect(launcher().hidden).toBe(true);
    expect(panel().hasAttribute('inert')).toBe(false);
    expect(panel().getAttribute('role')).toBe('dialog');
    const titleId = panel().getAttribute('aria-labelledby')!;
    expect(el().querySelector(`#${titleId}`)?.textContent).toBe('Asistente virtual');
    expect(panel().hasAttribute('aria-modal')).toBe(false);
    expect(el().querySelector('button[aria-label="Nueva conversación"]')).not.toBeNull();
    expect(minimizeButton().getAttribute('aria-label')).toBe('Minimizar asistente');
    expect(document.activeElement).toBe(textarea());
  });

  it('Minimizar oculta el widget, conserva la vista y devuelve el foco al botón flotante', async () => {
    setup();
    await open();
    type('Texto a medio escribir');

    minimizeButton().click();
    await render();

    expect(isClosed()).toBe(true);
    expect(launcher().hidden).toBe(false);
    expect(document.activeElement).toBe(launcher());
    expect(el().querySelector('app-chat')).not.toBeNull();

    await open();
    expect(textarea().value).toBe('Texto a medio escribir');
  });

  it('Escape dentro del widget lo minimiza', async () => {
    setup();
    await open();

    textarea().dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
    await render();

    expect(isClosed()).toBe(true);
    expect(document.activeElement).toBe(launcher());
  });

  it('minimizar durante una consulta no la corta: al volver se ve la respuesta', async () => {
    setup();
    await open();
    type('¿Cuándo son los finales?');
    textarea().dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', cancelable: true }));
    fixture.detectChanges();
    const req = http.expectOne(`${API}/messages`);

    minimizeButton().click();
    await render();
    expect(req.cancelled).toBe(false);
    expect(launcher().textContent).toContain('Tienes una conversación en curso');

    // Con la consulta en curso el campo está bloqueado: el foco va al título. En jsdom el
    // encabezado de Ionic queda invisible (sin hidratar) y no recibe el foco: se espía la llamada.
    const titleFocus = vi.spyOn(el().querySelector('#assistant-title') as HTMLElement, 'focus');
    await open();
    expect(titleFocus).toHaveBeenCalled();

    req.flush({ conversation_id: CONV, user_message: userMessage('¿Cuándo son los finales?'), reply: reply('En **diciembre**.') });
    await render();
    expect(el().querySelector('app-message strong')?.textContent).toBe('diciembre');

    // Si la respuesta llegó minimizado, al volver a abrir se desplaza al final.
    const chat = fixture.debugElement.query(By.directive(ChatPage)).componentInstance as ChatPage;
    const scroll = vi.spyOn(chat, 'scrollToBottom');
    minimizeButton().click();
    await render();
    await open();
    expect(scroll).toHaveBeenCalled();
  });

  it('al cargar con un ID vigente recupera la conversación sin abrir el chat y muestra el aviso en curso', () => {
    setup({ id: CONV, lastActivity: Date.now() });
    http.expectOne(`${API}/conversations/${CONV}`).flush({ conversation_id: CONV, messages: [userMessage('Hola'), reply('Hola')] });
    fixture.detectChanges();

    expect(isClosed()).toBe(true);
    expect(launcher().getAttribute('aria-label')).toBe('Continuar la conversación con el asistente virtual');
    expect(launcher().textContent).toContain('Tienes una conversación en curso');
    expect(launcher().textContent).toContain('Continuar donde la dejaste');
    expect(launcher().textContent).toContain('Asistente virtual');
    expect(launcher().textContent).toContain('Toca para continuar donde lo dejaste');
    // El punto solo marca una respuesta sin ver (2026-12-18), no cualquier conversación en curso.
    expect(launcher().querySelector('.dot')).toBeNull();
  });

  it('con un ID que el servidor no reconoce, lo olvida y no muestra el aviso', () => {
    setup({ id: CONV, lastActivity: Date.now() });
    http.expectOne(`${API}/conversations/${CONV}`).flush(
      { error: { code: 'conversation_not_found', message: 'x' } },
      { status: 404, statusText: 'Not Found' },
    );
    fixture.detectChanges();

    expect(localStorage.getItem('chat.conversation')).toBeNull();
    expect(launcher().textContent).toContain('¿Necesitas ayuda?');
    expect(launcher().textContent).not.toContain('conversación en curso');
  });

  it('después de "Nueva conversación" deja de mostrar el aviso', () => {
    setup({ id: CONV, lastActivity: Date.now() });
    http.expectOne(`${API}/conversations/${CONV}`).flush({ conversation_id: CONV, messages: [userMessage('Hola'), reply('Hola')] });
    fixture.detectChanges();

    TestBed.inject(ChatStore).reset();
    http.expectOne(`${API}/conversations/${CONV}/close`).flush({ conversation_id: CONV });
    fixture.detectChanges();

    expect(launcher().textContent).not.toContain('conversación en curso');
    expect(launcher().getAttribute('aria-label')).toBe('Abrir asistente virtual');
  });

  it('en móvil el widget es modal (aria-modal)', async () => {
    const original = window.matchMedia;
    window.matchMedia = ((query: string) => ({ ...original(query), matches: true })) as typeof window.matchMedia;
    try {
      setup();
      const page = document.createElement('main');
      el().parentElement!.insertBefore(page, el());
      await open();
      expect(panel().getAttribute('aria-modal')).toBe('true');
      expect(page.hasAttribute('inert')).toBe(true);

      minimizeButton().click();
      await render();
      expect(page.hasAttribute('inert')).toBe(false);
      page.remove();
    } finally {
      window.matchMedia = original;
    }
  });

  describe('aviso breve (D-011.1)', () => {
    afterEach(() => vi.useRealTimers());

    it('se ve al cargar y se oculta a los pocos segundos', () => {
      vi.useFakeTimers();
      setup();
      expect(launcher().classList).toContain('peek');

      vi.advanceTimersByTime(PEEK_MS - 1);
      fixture.detectChanges();
      expect(launcher().classList).toContain('peek');
      vi.advanceTimersByTime(1);
      fixture.detectChanges();
      expect(launcher().classList).not.toContain('peek');
    });

    it('con una conversación guardada se ve "en curso" al cargar, y vuelve a verse al minimizar', () => {
      vi.useFakeTimers();
      setup({ id: CONV, lastActivity: Date.now() });
      http.expectOne(`${API}/conversations/${CONV}`).flush({ conversation_id: CONV, messages: [userMessage('Hola'), reply('Hola')] });
      fixture.detectChanges();
      expect(launcher().classList).toContain('peek');
      expect(launcher().textContent).toContain('Tienes una conversación en curso');

      vi.advanceTimersByTime(PEEK_MS);
      fixture.detectChanges();
      expect(launcher().classList).not.toContain('peek');

      launcher().click();
      fixture.detectChanges();
      minimizeButton().click();
      fixture.detectChanges();
      expect(launcher().classList).toContain('peek');
    });
  });

  it('Pantalla completa agranda el widget, lo vuelve modal y se reduce con el mismo botón', async () => {
    setup();
    const page = document.createElement('main');
    const alert = document.createElement('ion-alert');
    el().parentElement!.insertBefore(page, el());
    el().parentElement!.appendChild(alert);
    try {
      await open();
      expect(expandButton().getAttribute('aria-label')).toBe('Pantalla completa');
      expect(panel().classList).not.toContain('expanded');
      expect(page.hasAttribute('inert')).toBe(false);

      expandButton().click();
      await render();
      expect(panel().classList).toContain('expanded');
      expect(panel().getAttribute('aria-modal')).toBe('true');
      expect(page.hasAttribute('inert')).toBe(true);
      expect(alert.hasAttribute('inert')).toBe(false);
      expect(expandButton().getAttribute('aria-label')).toBe('Reducir a ventana');

      // Minimizar conserva el modo: al volver a abrir sigue a pantalla completa.
      minimizeButton().click();
      await render();
      expect(page.hasAttribute('inert')).toBe(false);
      await open();
      expect(panel().classList).toContain('expanded');

      expandButton().click();
      await render();
      expect(panel().classList).not.toContain('expanded');
      expect(panel().hasAttribute('aria-modal')).toBe(false);
    } finally {
      page.remove();
      alert.remove();
    }
  });

  describe('respuesta sin ver (2026-12-18)', () => {
    afterEach(() => vi.useRealTimers());

    async function sendAndMinimize(): Promise<ReturnType<HttpTestingController['expectOne']>> {
      setup();
      await open();
      type('¿Cuándo son los finales?');
      textarea().dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', cancelable: true }));
      fixture.detectChanges();
      const req = http.expectOne(`${API}/messages`);
      minimizeButton().click();
      await render();
      return req;
    }

    const status = () => el().querySelector('.assistant-sr-only[role="status"]') as HTMLElement;

    it('si la respuesta llega minimizado, avisa unos segundos, marca el punto y lo anuncia; al abrir se limpia', async () => {
      const req = await sendAndMinimize();
      expect(launcher().querySelector('.dot')).toBeNull();
      expect(status().textContent?.trim()).toBe('');

      vi.useFakeTimers();
      req.flush({ conversation_id: CONV, user_message: userMessage('¿Cuándo son los finales?'), reply: reply('En diciembre.') });
      fixture.detectChanges();

      expect(launcher().textContent).toContain('El asistente te respondió');
      expect(launcher().textContent).toContain('Toca para ver la respuesta');
      expect(launcher().textContent).toContain('Te respondió: toca para ver la respuesta');
      expect(launcher().getAttribute('aria-label')).toBe('Continuar la conversación con el asistente virtual');
      expect(launcher().querySelector('.dot')).not.toBeNull();
      expect(launcher().classList).toContain('peek');
      expect(status().textContent?.trim()).toBe('El asistente respondió tu consulta.');

      // El aviso es breve; el punto queda hasta abrir.
      vi.advanceTimersByTime(PEEK_MS);
      fixture.detectChanges();
      expect(launcher().classList).not.toContain('peek');
      expect(launcher().querySelector('.dot')).not.toBeNull();

      launcher().click();
      fixture.detectChanges();
      minimizeButton().click();
      fixture.detectChanges();
      expect(launcher().querySelector('.dot')).toBeNull();
      expect(launcher().textContent).toContain('Tienes una conversación en curso');
      expect(status().textContent?.trim()).toBe('');
    });

    it('si la consulta falla minimizado, avisa que no se pudo responder', async () => {
      const req = await sendAndMinimize();
      req.flush({ error: { code: 'agent_unavailable', message: 'x' }, conversation_id: CONV }, { status: 502, statusText: 'Bad Gateway' });
      fixture.detectChanges();

      expect(launcher().textContent).toContain('No pudimos responder tu consulta');
      expect(launcher().textContent).toContain('Toca para ver el detalle');
      expect(launcher().querySelector('.dot')).not.toBeNull();
      expect(status().textContent?.trim()).toBe('El asistente no pudo responder tu consulta.');
    });

    it('si la respuesta llega con el asistente abierto, no hay aviso ni punto', async () => {
      setup();
      await open();
      type('Hola');
      textarea().dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', cancelable: true }));
      fixture.detectChanges();
      http.expectOne(`${API}/messages`).flush({ conversation_id: CONV, user_message: userMessage('Hola'), reply: reply('Hola') });
      await render();

      minimizeButton().click();
      await render();
      expect(launcher().querySelector('.dot')).toBeNull();
      expect(launcher().textContent).toContain('Tienes una conversación en curso');
    });
  });
});
