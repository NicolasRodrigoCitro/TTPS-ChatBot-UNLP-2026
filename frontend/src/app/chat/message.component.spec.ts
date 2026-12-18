import { ComponentFixture, TestBed } from '@angular/core/testing';

import { TEXT_NOT_PROCESSED, TEXT_UNAVAILABLE } from './chat-error';
import { ChatItem } from './chat-store.service';
import { MessageComponent } from './message.component';

describe('MessageComponent', () => {
  let fixture: ComponentFixture<MessageComponent>;

  function render(item: Exclude<ChatItem, { kind: 'notice' }>, showRetry = false, dismissible = false): HTMLElement {
    fixture.componentRef.setInput('item', item);
    fixture.componentRef.setInput('showRetry', showRetry);
    fixture.componentRef.setInput('dismissible', dismissible);
    fixture.detectChanges();
    return fixture.nativeElement as HTMLElement;
  }

  beforeEach(() => {
    TestBed.configureTestingModule({ declarations: [MessageComponent] });
    fixture = TestBed.createComponent(MessageComponent);
  });

  it('muestra la respuesta del asistente como Markdown, sin los símbolos', () => {
    const el = render({ kind: 'assistant', id: 1, text: '**Hola** y [enlace](https://example.org)', at: new Date() });

    expect(el.querySelector('.markdown strong')?.textContent).toBe('Hola');
    expect(el.querySelector('.markdown a')?.getAttribute('target')).toBe('_blank');
    expect(el.textContent).not.toContain('**');
  });

  it('el sanitizador de Angular neutraliza enlaces javascript:', () => {
    const el = render({ kind: 'assistant', id: 1, text: '[x](javascript:alert(1))', at: new Date() });

    const href = el.querySelector('.markdown a')?.getAttribute('href') ?? '';
    expect(href.startsWith('javascript:')).toBe(false);
  });

  it('el mensaje del usuario se muestra como texto plano', () => {
    const el = render({ kind: 'user', id: 1, text: '**no es markdown** <b>x</b>', at: new Date() });

    expect(el.querySelector('.text')?.textContent).toBe('**no es markdown** <b>x</b>');
    expect(el.querySelector('b')).toBeNull();
  });

  it('el botón Reintentar aparece solo si se pide y emite retry', () => {
    const item: ChatItem = { kind: 'error', id: 1, text: 'Error', at: new Date(), retry: null };
    expect(render(item).querySelector('.retry')).toBeNull();

    const retried = vi.fn();
    fixture.componentInstance.retry.subscribe(retried);
    (render(item, true).querySelector('.retry') as HTMLButtonElement).click();

    expect(retried).toHaveBeenCalledOnce();
  });

  it('muestra la hora local', () => {
    const at = new Date();
    at.setHours(9, 5);
    const el = render({ kind: 'user', id: 1, text: 'x', at });
    expect(el.querySelector('time')?.textContent).toBe('09:05');
  });

  it('la cruz aparece solo si se pide y emite dismiss', () => {
    const item: ChatItem = { kind: 'error', id: 1, text: 'Error', at: new Date(), retry: null };
    expect(render(item).querySelector('.dismiss')).toBeNull();

    const dismissed = vi.fn();
    fixture.componentInstance.dismiss.subscribe(dismissed);
    (render(item, false, true).querySelector('.dismiss') as HTMLButtonElement).click();

    expect(dismissed).toHaveBeenCalledOnce();
  });

  it('el error muestra la primera oración en negrita y el resto aparte', () => {
    const text = TEXT_UNAVAILABLE;
    const el = render({ kind: 'error', id: 1, text, at: new Date(), retry: null });

    expect(el.querySelector('.error .text strong')?.textContent).toBe('Servicio de la Facultad fuera de servicio.');
    expect(el.querySelector('.detail')?.textContent).toBe('No pudimos procesar tu consulta en este momento: haz otra consulta o inténtalo más tarde.');
    // Solo cambia la presentación: título + detalle es el texto completo de la tabla.
    expect(`${el.querySelector('.error .text strong')?.textContent} ${el.querySelector('.detail')?.textContent}`).toBe(text);
  });

  it('un error de una sola oración se muestra entero en negrita, sin detalle', () => {
    const el = render({ kind: 'error', id: 1, text: TEXT_NOT_PROCESSED, at: new Date(), retry: null });

    expect(el.querySelector('.error .text strong')?.textContent).toBe(TEXT_NOT_PROCESSED);
    expect(el.querySelector('.detail')).toBeNull();
  });
});
