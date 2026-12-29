import { Component, computed, input, output } from '@angular/core';

import { ChatItem } from './chat-store.service';
import { formatTime } from './format-time';
import { renderMarkdown } from './markdown';

type BubbleItem = Exclude<ChatItem, { kind: 'notice' }>;

/**
 * Separa un texto de error en la primera oración (se muestra en negrita, como el mockup *-error) y el resto.
 * Solo cambia la presentación: el texto completo es el de la tabla de errores (US #3).
 */
export function splitErrorText(text: string): { title: string; detail: string } {
  const cut = text.indexOf('. ');
  return cut < 0 ? { title: text, detail: '' } : { title: text.slice(0, cut + 1), detail: text.slice(cut + 2).trim() };
}

/** Una burbuja del hilo: mensaje del usuario, respuesta del asistente o error. */
@Component({
  selector: 'app-message',
  templateUrl: './message.component.html',
  standalone: false,
})
export class MessageComponent {
  readonly item = input.required<BubbleItem>();
  readonly showRetry = input(false);
  /** Muestra la cruz para quitar la advertencia. */
  readonly dismissible = input(false);
  /** Habilita "Preguntar sobre esto" en la respuesta de una pregunta frecuente (D-026). */
  readonly canAskAbout = input(false);
  readonly retry = output<void>();
  readonly dismiss = output<void>();
  readonly askAbout = output<number>();

  /** Pregunta frecuente de la que vino el mensaje, si vino de una. */
  readonly faqId = computed(() => {
    const item = this.item();
    return item.kind === 'user' || item.kind === 'assistant' ? item.faqId : undefined;
  });

  readonly html = computed(() => {
    const item = this.item();
    return item.kind === 'assistant' ? renderMarkdown(item.text) : '';
  });
  readonly error = computed(() => splitErrorText(this.item().text));
  readonly time = computed(() => formatTime(this.item().at));
}
