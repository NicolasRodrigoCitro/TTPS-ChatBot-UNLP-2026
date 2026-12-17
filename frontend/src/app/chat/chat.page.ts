import { Component, OnInit, computed, effect, inject, signal, viewChild } from '@angular/core';
import { AlertController, IonContent } from '@ionic/angular/lazy';

import { ChatStore, MAX_MESSAGE_LENGTH } from './chat-store.service';

/** Aviso del contador: se muestra al acercarse al límite. */
const COUNTER_FROM = 900;

@Component({
  selector: 'app-chat',
  templateUrl: './chat.page.html',
  styleUrls: ['./chat.page.scss'],
  standalone: false,
})
export class ChatPage implements OnInit {
  readonly store = inject(ChatStore);
  private readonly alerts = inject(AlertController);
  private readonly content = viewChild(IonContent);

  readonly maxLength = MAX_MESSAGE_LENGTH;
  readonly draft = signal('');
  readonly length = computed(() => this.draft().trim().length);
  readonly tooLong = computed(() => this.length() > MAX_MESSAGE_LENGTH);
  readonly showCounter = computed(() => this.length() >= COUNTER_FROM);
  readonly canSend = computed(() => this.store.canSend(this.draft()));
  readonly inputLocked = computed(() => this.store.phase() !== 'idle' || this.store.restoreFailed());

  constructor() {
    // La vista se desplaza sola al último mensaje (US #6 regla 3).
    effect(() => {
      this.store.items();
      this.store.phase();
      setTimeout(() => void this.content()?.scrollToBottom(150));
    });
  }

  ngOnInit(): void {
    this.store.restore();
  }

  onInput(event: Event): void {
    this.draft.set((event.target as HTMLTextAreaElement).value);
  }

  /** Enter envía; Shift+Enter hace salto de línea. */
  onEnter(event: Event): void {
    const keyboard = event as KeyboardEvent;
    if (keyboard.shiftKey || keyboard.isComposing) {
      return;
    }
    event.preventDefault();
    this.submit();
  }

  submit(): void {
    if (!this.canSend()) {
      return;
    }
    this.store.send(this.draft());
    this.draft.set('');
  }

  async confirmNewConversation(): Promise<void> {
    if (!this.store.canStartNew()) {
      return;
    }
    const alert = await this.alerts.create({
      header: '¿Iniciar una nueva conversación?',
      message: 'Se eliminará la conversación actual de este dispositivo y no podrás recuperarla.',
      buttons: [
        { text: 'Cancelar', role: 'cancel' },
        { text: 'Eliminar e iniciar nueva', role: 'confirm', handler: () => this.store.reset() },
      ],
    });
    await alert.present();
  }
}
