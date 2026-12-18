import { Component, DestroyRef, afterRenderEffect, inject, viewChild } from '@angular/core';

import { AssistantTabService } from '../chat/assistant-tab.service';
import { ChatStore } from '../chat/chat-store.service';
import { ChatPage } from '../chat/chat.page';

/**
 * El chat en su pestaña propia (US #10 esc. 4; specs/frontend-chat.md, incremento 3).
 * Mientras está abierta, la página que la abrió queda con el asistente bloqueado (D-012).
 */
@Component({
  selector: 'app-assistant-page',
  template: '<app-chat class="ion-page" />',
  standalone: false,
})
export class AssistantPage {
  private readonly chat = viewChild.required(ChatPage);

  constructor() {
    const release = inject(AssistantTabService).hold();
    inject(DestroyRef).onDestroy(release);

    // Al terminar de cargar (fin de la recuperación), el foco va al campo de consulta, o al título
    // si la recuperación falló. Una sola vez.
    const store = inject(ChatStore);
    let focused = false;
    afterRenderEffect(() => {
      if (!focused && store.phase() !== 'loading') {
        focused = true;
        this.chat().focus();
      }
    });
  }
}
