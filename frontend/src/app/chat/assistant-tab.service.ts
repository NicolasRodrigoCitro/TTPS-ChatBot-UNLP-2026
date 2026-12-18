import { Injectable, signal } from '@angular/core';

/** Nombre del lock y del canal de la pestaña propia del asistente. */
export const ASSISTANT_TAB = 'chat.assistant-tab';
const OPENED = 'opened';
/** Cuánto se espera el anuncio de la pestaña que se acaba de abrir antes de desbloquear. */
export const OPENING_TIMEOUT_MS = 10_000;

/**
 * Pestaña propia del asistente (specs/frontend-chat.md, incremento 3; D-012).
 *
 * La pestaña propia toma un lock web (`navigator.locks`), que el navegador libera recién al cerrarla,
 * y lo anuncia por `BroadcastChannel`. La página con el botón flotante queda bloqueada mientras ese
 * lock esté tomado. Sin `navigator.locks` (contexto no seguro o navegador viejo) no se bloquea.
 */
@Injectable({ providedIn: 'root' })
export class AssistantTabService {
  private readonly locks: LockManager | undefined = typeof navigator === 'undefined' ? undefined : navigator.locks;
  private channel: BroadcastChannel | null = null;
  private readonly openElsewhereSignal = signal(false);
  private watching = false;
  private waiting = false;
  private openingTimer: ReturnType<typeof setTimeout> | undefined;

  /** Hay una pestaña propia abierta en otra pestaña del navegador. */
  readonly openElsewhere = this.openElsewhereSignal.asReadonly();

  /** En la pestaña propia: la marca abierta hasta que se cierra o se llama a la función devuelta. */
  hold(): () => void {
    if (!this.locks) {
      return () => undefined;
    }
    let done = false;
    let release!: () => void;
    const released = new Promise<void>((resolve) => (release = resolve));
    void this.locks.request(ASSISTANT_TAB, () => {
      // Si se liberó antes de obtener el lock, no se anuncia (no bloquea la página un instante).
      if (!done) {
        this.getChannel()?.postMessage(OPENED);
      }
      return released;
    });
    return () => {
      done = true;
      release();
    };
  }

  /** En la página con el botón flotante: sigue si se abre o se cierra la pestaña propia. */
  watch(): void {
    if (!this.locks || this.watching) {
      return;
    }
    this.watching = true;
    const channel = this.getChannel();
    if (channel) {
      channel.onmessage = (event: MessageEvent) => {
        if (event.data === OPENED) {
          this.waitForRelease();
        }
      };
    }
    // Por si la pestaña propia ya estaba abierta al cargar esta página.
    void this.locks.query().then((state) => {
      if (state.held?.some((lock) => lock.name === ASSISTANT_TAB)) {
        this.waitForRelease();
      }
    });
  }

  /**
   * En la página con el botón flotante, al tocar "Abrir en otra pestaña": bloquea ya, sin esperar
   * a que la pestaña nueva cargue y se anuncie. Si no se anuncia a tiempo, se desbloquea.
   */
  expectOpening(): void {
    if (!this.locks || this.waiting) {
      return;
    }
    this.openElsewhereSignal.set(true);
    clearTimeout(this.openingTimer);
    this.openingTimer = setTimeout(() => {
      if (!this.waiting) {
        this.openElsewhereSignal.set(false);
      }
    }, OPENING_TIMEOUT_MS);
  }

  /** Pide el lock: se concede recién cuando la pestaña propia lo libera (al cerrarse). */
  private waitForRelease(): void {
    clearTimeout(this.openingTimer);
    this.openElsewhereSignal.set(true);
    if (this.waiting) {
      return;
    }
    this.waiting = true;
    void this.locks!.request(ASSISTANT_TAB, () => {
      this.waiting = false;
      this.openElsewhereSignal.set(false);
    });
  }

  private getChannel(): BroadcastChannel | null {
    if (!this.channel && typeof BroadcastChannel === 'function') {
      this.channel = new BroadcastChannel(ASSISTANT_TAB);
    }
    return this.channel;
  }
}
