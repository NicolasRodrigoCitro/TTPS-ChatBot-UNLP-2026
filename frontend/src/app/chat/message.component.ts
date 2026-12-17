import { Component, computed, input, output } from '@angular/core';

import { ChatItem } from './chat-store.service';
import { formatTime } from './format-time';
import { renderMarkdown } from './markdown';

type BubbleItem = Exclude<ChatItem, { kind: 'notice' }>;

/** Una burbuja del hilo: mensaje del usuario, respuesta del asistente o error. */
@Component({
  selector: 'app-message',
  templateUrl: './message.component.html',
  styleUrls: ['./message.component.scss'],
  standalone: false,
})
export class MessageComponent {
  readonly item = input.required<BubbleItem>();
  readonly showRetry = input(false);
  /** Muestra la cruz para quitar la advertencia. */
  readonly dismissible = input(false);
  readonly retry = output<void>();
  readonly dismiss = output<void>();

  readonly html = computed(() => {
    const item = this.item();
    return item.kind === 'assistant' ? renderMarkdown(item.text) : '';
  });
  readonly time = computed(() => formatTime(this.item().at));
}
