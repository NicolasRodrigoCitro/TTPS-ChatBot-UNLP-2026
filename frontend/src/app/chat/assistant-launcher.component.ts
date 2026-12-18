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
  untracked,
  viewChild,
} from '@angular/core';

import { AssistantTabService } from './assistant-tab.service';
import { ChatStore } from './chat-store.service';
import { ChatPage } from './chat.page';

/** Igual que la consulta de móvil de `global.scss` (D-010.1). */
export const MOBILE_QUERY = '(max-width: 767.98px), (max-height: 559.98px)';
const IONIC_OVERLAYS = 'ion-alert, ion-modal, ion-popover, ion-action-sheet, ion-loading, ion-toast, ion-picker';
/** Cuánto se ve el aviso del botón flotante en escritorio antes de ocultarse (D-011.1). */
export const PEEK_MS = 5000;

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
  private readonly tab = inject(AssistantTabService);
  private readonly injector = inject(Injector);
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef);
  private readonly launcher = viewChild.required<ElementRef<HTMLButtonElement>>('launcher');
  private readonly chat = viewChild(ChatPage);

  readonly open = signal(false);
  /** La vista del chat se crea al abrir por primera vez y después solo se oculta, sin `display: none` (D-010.4). */
  readonly mounted = signal(false);
  readonly mobile = signal(false);
  /** Pantalla completa en escritorio (US #10 esc. 3). Se conserva al minimizar (D-011.2). */
  readonly expanded = signal(false);
  /** El aviso del botón flotante se ve unos segundos; después, solo con hover o foco (D-011.1). */
  readonly peek = signal(false);
  /** El chat tapa la página: en móvil o a pantalla completa. */
  readonly modal = computed(() => this.mobile() || this.expanded());
  /** Hay un ID guardado o mensajes en pantalla (incluida una consulta en curso). */
  readonly inProgress = computed(() => this.store.conversationId() !== null || this.store.items().length > 0);
  /** El chat está abierto en su pestaña propia: aquí queda cerrado y bloqueado (D-012). */
  readonly elsewhere = this.tab.openElsewhere;
  readonly launcherLabel = computed(() => {
    if (this.elsewhere()) {
      return 'El asistente virtual está abierto en otra pestaña';
    }
    return this.inProgress() ? 'Continuar la conversación con el asistente virtual' : 'Abrir asistente virtual';
  });

  private peekTimer: ReturnType<typeof setTimeout> | undefined;

  constructor() {
    // Sin matchMedia (fuera de un navegador), escritorio.
    const query = typeof window.matchMedia === 'function' ? window.matchMedia(MOBILE_QUERY) : null;
    if (query) {
      this.mobile.set(query.matches);
      const onChange = (event: MediaQueryListEvent) => this.mobile.set(event.matches);
      query.addEventListener('change', onChange);
      inject(DestroyRef).onDestroy(() => query.removeEventListener('change', onChange));
    }
    inject(DestroyRef).onDestroy(() => clearTimeout(this.peekTimer));

    // Al aparecer el botón (carga, minimizar) o cambiar su aviso, el aviso se ve unos segundos.
    effect(() => {
      const closed = !this.open();
      this.inProgress();
      this.elsewhere();
      if (closed) {
        untracked(() => this.notify());
      }
    });

    // Al abrirse la pestaña propia, el widget se minimiza; al cerrarse, se trae la conversación
    // como la dejó esa pestaña (D-012).
    let wasElsewhere = false;
    effect(() => {
      const elsewhere = this.elsewhere();
      untracked(() => {
        if (elsewhere) {
          this.minimize();
        } else if (wasElsewhere) {
          this.store.refresh();
        }
      });
      wasElsewhere = elsewhere;
    });

    // En móvil o a pantalla completa el chat tapa la página (aria-modal): el resto queda inerte.
    // Solo se tocan los elementos que este componente volvió inertes, nunca los overlays de Ionic
    // (la alerta de "Nueva conversación" también se agrega a ion-app).
    const inerted = new Set<Element>();
    effect(() => {
      const modal = this.open() && this.modal();
      if (modal) {
        for (const sibling of Array.from(this.host.nativeElement.parentElement?.children ?? [])) {
          if (sibling !== this.host.nativeElement && !sibling.matches(IONIC_OVERLAYS) && !sibling.hasAttribute('inert')) {
            sibling.setAttribute('inert', '');
            inerted.add(sibling);
          }
        }
      } else {
        inerted.forEach((element) => element.removeAttribute('inert'));
        inerted.clear();
      }
    });
  }

  ngOnInit(): void {
    // Al cargar la página, para saber si hay una conversación en curso (D-010.5).
    this.store.restore();
    this.tab.watch();
  }

  show(): void {
    if (this.elsewhere()) {
      return;
    }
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

  toggleExpanded(): void {
    this.expanded.update((expanded) => !expanded);
  }

  /** Se abrió la pestaña propia: bloquea ya, sin esperar a que cargue (D-012). */
  detach(): void {
    this.minimize();
    this.tab.expectOpening();
  }

  minimize(): void {
    if (!this.open()) {
      return;
    }
    this.open.set(false);
    afterNextRender(() => this.launcher().nativeElement.focus(), { injector: this.injector });
  }

  private notify(): void {
    this.peek.set(true);
    clearTimeout(this.peekTimer);
    this.peekTimer = setTimeout(() => this.peek.set(false), PEEK_MS);
  }
}
