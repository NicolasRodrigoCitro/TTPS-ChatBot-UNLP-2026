import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { IonicModule } from '@ionic/angular/lazy';

import { environment } from '../../environments/environment';
import { AssistantTabService } from '../chat/assistant-tab.service';
import { provideRouter } from '@angular/router';

import { AssistantPageModule } from './assistant.module';
import { AssistantPage } from './assistant.page';

const API = environment.chatApiUrl;
const CONV = '3f1c2b9e-0000-4000-8000-000000000001';

describe('AssistantPage', () => {
  let http: HttpTestingController;
  const release = vi.fn();

  beforeEach(() => {
    localStorage.clear();
    release.mockClear();
    TestBed.configureTestingModule({
      imports: [IonicModule.forRoot(), AssistantPageModule],
      providers: [
        provideRouter([]),
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: AssistantTabService, useValue: { hold: () => release } },
      ],
    });
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('muestra el chat solo con "Nueva conversación": sin Minimizar, Pantalla completa ni Abrir en otra pestaña', async () => {
    const fixture = TestBed.createComponent(AssistantPage);
    document.body.appendChild(fixture.nativeElement);
    try {
      fixture.detectChanges();
      await fixture.whenStable();
      const el = fixture.nativeElement as HTMLElement;

      expect(el.querySelector('h1')?.textContent).toBe('Asistente virtual');
      expect(el.querySelector('button[aria-label="Nueva conversación"]')).not.toBeNull();
      expect(el.querySelector('button.minimize, button.expand, button.detach')).toBeNull();
      expect(el.querySelector('[role="dialog"]')).toBeNull();
      // Sin ID guardado: conversación vacía, sin llamar a la API, y el foco en el campo.
      expect(el.textContent).toContain('¿En qué puedo ayudarte?');
      expect(document.activeElement).toBe(el.querySelector('textarea'));

      fixture.destroy();
      expect(release).toHaveBeenCalledTimes(1);
    } finally {
      fixture.nativeElement.remove();
    }
  });

  it('si la recuperación falla, pone el foco en el título', async () => {
    localStorage.setItem('chat.conversation', JSON.stringify({ id: CONV, lastActivity: Date.now() }));
    const fixture = TestBed.createComponent(AssistantPage);
    document.body.appendChild(fixture.nativeElement);
    try {
      fixture.detectChanges();
      await fixture.whenStable();
      const title = (fixture.nativeElement as HTMLElement).querySelector('h1') as HTMLElement;
      const focusTitle = vi.spyOn(title, 'focus'); // en jsdom el encabezado de Ionic no es enfocable

      http.expectOne(`${API}/conversations/${CONV}`).error(new ProgressEvent('error'));
      fixture.detectChanges();
      await fixture.whenStable();

      expect(focusTitle).toHaveBeenCalled();
    } finally {
      fixture.destroy();
      fixture.nativeElement.remove();
    }
  });

  it('recupera la conversación guardada y, al terminar, pone el foco en el campo', async () => {
    localStorage.setItem('chat.conversation', JSON.stringify({ id: CONV, lastActivity: Date.now() }));
    const fixture = TestBed.createComponent(AssistantPage);
    document.body.appendChild(fixture.nativeElement);
    try {
      fixture.detectChanges();
      await fixture.whenStable();
      const el = fixture.nativeElement as HTMLElement;
      expect(document.activeElement).not.toBe(el.querySelector('textarea'));

      http.expectOne(`${API}/conversations/${CONV}`).flush({
        conversation_id: CONV,
        messages: [
          { id: 1, author: 'user', content: 'Hola', created_at: '2026-12-17T20:00:00+00:00', status: null },
          { id: 2, author: 'assistant', content: 'Respuesta', created_at: '2026-12-17T20:00:01+00:00', status: 'ok' },
        ],
      });
      fixture.detectChanges();
      await fixture.whenStable();

      expect(el.textContent).toContain('Respuesta');
      expect(document.activeElement).toBe(el.querySelector('textarea'));
    } finally {
      fixture.destroy();
      fixture.nativeElement.remove();
    }
  });
});
