import { Component, ElementRef, OnInit, computed, effect, inject, input, output, signal, viewChild } from '@angular/core';
import { AlertController, IonContent } from '@ionic/angular/lazy';

import { ChatStore, MAX_MESSAGE_LENGTH } from './chat-store.service';

/** Aviso del contador: se muestra al acercarse al límite. */
const COUNTER_FROM = 900;

@Component({
  selector: 'app-chat',
  templateUrl: './chat.page.html',
  standalone: false,
})
export class ChatPage implements OnInit {
  readonly store = inject(ChatStore);
  private readonly alerts = inject(AlertController);
  private readonly content = viewChild(IonContent);
  private readonly composer = viewChild<ElementRef<HTMLTextAreaElement>>('composer');
  private readonly title = viewChild<ElementRef<HTMLElement>>('title');
  private readonly sheetClose = viewChild<ElementRef<HTMLButtonElement>>('sheetClose');
  private readonly sheetOpener = viewChild<ElementRef<HTMLButtonElement>>('sheetOpener');

  /** Muestra el botón Minimizar (dentro del widget, US #10 regla 4). */
  readonly minimizable = input(false);
  readonly minimize = output<void>();
  /** Muestra el botón Pantalla completa / Reducir a ventana (escritorio, US #10 esc. 3). */
  readonly expandable = input(false);
  readonly expanded = input(false);
  readonly toggleExpanded = output<void>();

  readonly maxLength = MAX_MESSAGE_LENGTH;
  readonly draft = signal('');
  readonly length = computed(() => this.draft().trim().length);
  readonly tooLong = computed(() => this.length() > MAX_MESSAGE_LENGTH);
  readonly showCounter = computed(() => this.length() >= COUNTER_FROM);
  readonly canSend = computed(() => this.store.canSend(this.draft()));
  readonly inputLocked = computed(() => this.store.phase() !== 'idle' || this.store.restoreFailed());
  /** Bienvenida fija: con mensajes, salvo si la recuperación falló (ahí solo se ve el error). */
  readonly showWelcome = computed(
    () => this.store.phase() !== 'loading' && this.store.items().length > 0 && !this.store.restoreFailed(),
  );
  /** Hoja con todas las preguntas frecuentes ("Ver todas"). */
  readonly sheetOpen = signal(false);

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
    this.store.loadFaqs();
  }

  /** Foco al abrir el asistente: el campo de consulta o, si está bloqueado, el título. */
  focus(): void {
    const target = this.inputLocked() ? this.title() : this.composer();
    target?.nativeElement.focus();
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

  openSheet(): void {
    this.sheetOpen.set(true);
    setTimeout(() => this.sheetClose()?.nativeElement.focus());
  }

  /** Cierra la hoja y devuelve el foco a "Ver todas", para que Escape y Tab sigan dentro del asistente. */
  closeSheet(): void {
    this.sheetOpen.set(false);
    setTimeout(() => (this.sheetOpener()?.nativeElement ?? this.title()?.nativeElement)?.focus());
  }

  chooseFromSheet(faqId: number): void {
    this.sheetOpen.set(false);
    this.store.askFaq(faqId);
    setTimeout(() => this.focus());
  }

  /** "Preguntar sobre esto": muestra la referencia y deja el foco en el campo de consulta. */
  askAbout(faqId: number): void {
    this.store.askAbout(faqId);
    setTimeout(() => this.composer()?.nativeElement.focus());
  }

  clearTopic(): void {
    this.store.clearFaqTopic();
    this.composer()?.nativeElement.focus();
  }

  async confirmNewConversation(): Promise<void> {
    if (!this.store.canStartNew()) {
      return;
    }
    const alert = await this.alerts.create({
      cssClass: 'assistant-confirm',
      header: '¿Iniciar una nueva conversación?',
      message: 'Se eliminará la conversación actual de este dispositivo y no podrás recuperarla.',
      buttons: [
        { text: 'Cancelar', role: 'cancel', cssClass: 'confirm-secondary' },
        { text: 'Eliminar e iniciar nueva', role: 'confirm', cssClass: 'confirm-primary', handler: () => this.store.reset() },
      ],
    });
    await alert.present();
  }
}
