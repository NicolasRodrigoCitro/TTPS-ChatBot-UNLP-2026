import { Component, ElementRef, OnInit, computed, effect, inject, input, output, signal, viewChild } from '@angular/core';
import { LocationStrategy } from '@angular/common';
import { AlertController, IonContent } from '@ionic/angular/lazy';

import { ChatStore, MAX_MESSAGE_LENGTH } from './chat-store.service';

/** Ruta del chat en su pestaña propia (app-routing.module.ts). */
export const ASSISTANT_PATH = '/asistente';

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
  private readonly locationStrategy = inject(LocationStrategy);
  private readonly content = viewChild(IonContent);
  private readonly composer = viewChild<ElementRef<HTMLTextAreaElement>>('composer');
  private readonly title = viewChild<ElementRef<HTMLElement>>('title');

  /** Muestra el botón Minimizar (dentro del widget, US #10 regla 4). */
  readonly minimizable = input(false);
  readonly minimize = output<void>();
  /** Muestra el botón Pantalla completa / Reducir a ventana (escritorio, US #10 esc. 3). */
  readonly expandable = input(false);
  readonly expanded = input(false);
  readonly toggleExpanded = output<void>();
  /** Muestra el botón Abrir en otra pestaña (escritorio, US #10 esc. 4). */
  readonly detachable = input(false);
  readonly detach = output<void>();

  readonly maxLength = MAX_MESSAGE_LENGTH;
  readonly draft = signal('');
  readonly length = computed(() => this.draft().trim().length);
  readonly tooLong = computed(() => this.length() > MAX_MESSAGE_LENGTH);
  readonly showCounter = computed(() => this.length() >= COUNTER_FROM);
  readonly canSend = computed(() => this.store.canSend(this.draft()));
  /** Con una consulta o una recuperación en curso no se abre la pestaña propia (D-012). */
  readonly canDetach = computed(() => this.store.phase() === 'idle');
  readonly inputLocked = computed(() => this.store.phase() !== 'idle' || this.store.restoreFailed());

  constructor() {
    // La vista se desplaza sola al último mensaje (US #6 regla 3).
    effect(() => {
      this.store.items();
      this.store.phase();
      setTimeout(() => this.scrollToBottom(150));
    });
  }

  /** Al último mensaje; el widget lo llama al abrir, por si llegó una respuesta minimizado. */
  scrollToBottom(duration = 0): void {
    void this.content()?.scrollToBottom(duration);
  }

  ngOnInit(): void {
    this.store.restore();
  }

  /** Foco al abrir el asistente: el campo de consulta o, si está bloqueado, el título. */
  focus(): void {
    const target = this.inputLocked() ? this.title() : this.composer();
    target?.nativeElement.focus();
  }

  /** Abre el chat en la pestaña propia; el lanzador minimiza el widget (D-012). */
  openInNewTab(): void {
    if (!this.canDetach()) {
      return;
    }
    window.open(this.locationStrategy.prepareExternalUrl(ASSISTANT_PATH), '_blank', 'noopener');
    this.detach.emit();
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
