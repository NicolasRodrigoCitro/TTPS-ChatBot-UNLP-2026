import {
  Component,
  DestroyRef,
  ElementRef,
  Injector,
  OnInit,
  afterNextRender,
  effect,
  computed,
  inject,
  signal,
  viewChild,
} from '@angular/core';

import { ChatStore } from './chat-store.service';
import { ChatPage } from './chat.page';

/** Igual que la consulta de móvil de `global.scss` (D-010.1). */
export const MOBILE_QUERY = '(max-width: 767.98px), (max-height: 559.98px)';

/**
 * Botón flotante y widget del asistente (specs/frontend-chat.md, incremento 2).
 * En escritorio el widget es una ventana chica; en móvil, el CSS lo lleva a pantalla completa.
 */
@Component({
  selector: 'app-assistant-launcher',
  templateUrl: './assistant-launcher.component.html',
  standalone: false,
})
export class AssistantLauncherComponent implements OnInit {
  private readonly store = inject(ChatStore);
  private readonly injector = inject(Injector);
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef);
  private readonly launcher = viewChild.required<ElementRef<HTMLButtonElement>>('launcher');
  private readonly chat = viewChild(ChatPage);

  readonly open = signal(false);
  /** La vista del chat se crea al abrir por primera vez y después solo se oculta, sin `display: none` (D-010.4). */
  readonly mounted = signal(false);
  readonly mobile = signal(false);
  /** Hay un ID guardado o mensajes en pantalla (incluida una consulta en curso). */
  readonly inProgress = computed(() => this.store.conversationId() !== null || this.store.items().length > 0);
  readonly launcherLabel = computed(() =>
    this.inProgress() ? 'Continuar la conversación con el asistente virtual' : 'Abrir asistente virtual',
  );

  constructor() {
    // Sin matchMedia (fuera de un navegador), escritorio.
    const query = typeof window.matchMedia === 'function' ? window.matchMedia(MOBILE_QUERY) : null;
    if (query) {
      this.mobile.set(query.matches);
      const onChange = (event: MediaQueryListEvent) => this.mobile.set(event.matches);
      query.addEventListener('change', onChange);
      inject(DestroyRef).onDestroy(() => query.removeEventListener('change', onChange));
    }

    // En móvil el chat tapa la página (aria-modal): el resto queda inerte para que el foco no salga.
    effect(() => {
      const modal = this.open() && this.mobile();
      for (const sibling of Array.from(this.host.nativeElement.parentElement?.children ?? [])) {
        if (sibling !== this.host.nativeElement) {
          sibling.toggleAttribute('inert', modal);
        }
      }
    });
  }

  ngOnInit(): void {
    // Al cargar la página, para saber si hay una conversación en curso (D-010.5).
    this.store.restore();
  }

  show(): void {
    this.mounted.set(true);
    this.open.set(true);
    afterNextRender(
      () => {
        this.chat()?.scrollToBottom();
        this.chat()?.focus();
      },
      { injector: this.injector },
    );
  }

  minimize(): void {
    if (!this.open()) {
      return;
    }
    this.open.set(false);
    afterNextRender(() => this.launcher().nativeElement.focus(), { injector: this.injector });
  }
}
