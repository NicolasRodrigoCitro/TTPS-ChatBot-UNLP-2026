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

import { ChatStore } from './chat-store.service';
import { ChatPage } from './chat.page';

/** Igual que la consulta de móvil de `global.scss` (D-010.1). */
export const MOBILE_QUERY = '(max-width: 767.98px), (max-height: 559.98px)';
const IONIC_OVERLAYS = 'ion-alert, ion-modal, ion-popover, ion-action-sheet, ion-loading, ion-toast, ion-picker';
/** Cuánto se ve el aviso del botón flotante en escritorio antes de ocultarse (D-011.1). */
export const PEEK_MS = 5000;

/** Resultado de una consulta que llegó con el asistente minimizado y todavía no se vio. */
export type Unread = 'reply' | 'error';

/** Textos del aviso de respuesta sin ver: escritorio (título y acción), móvil (subtítulo) y lector de pantalla. */
export const UNREAD_TEXTS: Record<Unread, { title: string; action: string; mobile: string; announce: string }> = {
  reply: {
    title: 'El asistente te respondió',
    action: 'Toca para ver la respuesta',
    mobile: 'Te respondió: toca para ver la respuesta',
    announce: 'El asistente respondió tu consulta.',
  },
  error: {
    title: 'No pudimos responder tu consulta',
    action: 'Toca para ver el detalle',
    mobile: 'No pudo responder: toca para ver el detalle',
    announce: 'El asistente no pudo responder tu consulta.',
  },
};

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
  /** Pantalla completa en escritorio (US #10 esc. 3). Se conserva al minimizar (D-011.2). */
  readonly expanded = signal(false);
  /** El aviso del botón flotante se ve unos segundos; después, solo con hover o foco (D-011.1). */
  readonly peek = signal(false);
  /** El chat tapa la página: en móvil o a pantalla completa. */
  readonly modal = computed(() => this.mobile() || this.expanded());
  /** Una consulta terminó con el asistente minimizado: se avisa y se marca con el punto hasta abrirlo. */
  readonly unread = signal<Unread | null>(null);
  readonly unreadTexts = computed(() => {
    const unread = this.unread();
    return unread ? UNREAD_TEXTS[unread] : null;
  });
  /** Hay un ID guardado o mensajes en pantalla (incluida una consulta en curso). */
  readonly inProgress = computed(() => this.store.conversationId() !== null || this.store.items().length > 0);
  /** No incluye la respuesta sin ver: la anuncia la región `role="status"` (evita leerla dos veces con el foco en el botón). */
  readonly launcherLabel = computed(() =>
    this.inProgress() ? 'Continuar la conversación con el asistente virtual' : 'Abrir asistente virtual',
  );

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
      this.unread();
      if (closed) {
        untracked(() => this.notify());
      }
    });

    // Si la consulta termina (respuesta o error) con el asistente minimizado, queda sin ver hasta abrirlo.
    let previousPhase = untracked(this.store.phase);
    effect(() => {
      const phase = this.store.phase();
      const finished = previousPhase === 'sending' && phase === 'idle';
      previousPhase = phase;
      if (!finished || untracked(this.open)) {
        return;
      }
      const last = untracked(this.store.items).at(-1);
      if (last?.kind === 'assistant' || last?.kind === 'error') {
        this.unread.set(last.kind === 'assistant' ? 'reply' : 'error');
      }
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
  }

  show(): void {
    this.unread.set(null);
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
