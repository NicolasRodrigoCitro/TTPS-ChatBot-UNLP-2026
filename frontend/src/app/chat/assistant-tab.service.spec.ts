import { ASSISTANT_TAB, AssistantTabService, OPENING_TIMEOUT_MS } from './assistant-tab.service';

/** LockManager mínimo: un lock exclusivo por nombre, concedido en orden de pedido (como el del navegador). */
class FakeLocks {
  private held: string | null = null;
  private readonly queue: Array<{ name: string; callback: () => unknown; done: () => void }> = [];

  request(name: string, callback: () => unknown): Promise<void> {
    return new Promise((done) => {
      this.queue.push({ name, callback, done });
      this.next();
    });
  }

  query(): Promise<{ held: Array<{ name: string }> }> {
    return Promise.resolve({ held: this.held ? [{ name: this.held }] : [] });
  }

  private next(): void {
    if (this.held || this.queue.length === 0) {
      return;
    }
    const { name, callback, done } = this.queue.shift()!;
    this.held = name;
    void Promise.resolve(callback()).then(() => {
      this.held = null;
      done();
      this.next();
    });
  }
}

describe('AssistantTabService', () => {
  const original = Object.getOwnPropertyDescriptor(navigator, 'locks');

  beforeEach(() => {
    Object.defineProperty(navigator, 'locks', { value: new FakeLocks(), configurable: true });
  });

  afterEach(() => {
    if (original) {
      Object.defineProperty(navigator, 'locks', original);
    } else {
      delete (navigator as { locks?: unknown }).locks;
    }
  });

  it('bloquea la página mientras la pestaña propia está abierta y la libera al cerrarla', async () => {
    const page = new AssistantTabService();
    const tab = new AssistantTabService();
    page.watch();
    expect(page.openElsewhere()).toBe(false);

    const close = tab.hold();
    await vi.waitFor(() => expect(page.openElsewhere()).toBe(true));

    close();
    await vi.waitFor(() => expect(page.openElsewhere()).toBe(false));
  });

  it('detecta una pestaña propia que ya estaba abierta al cargar la página', async () => {
    const tab = new AssistantTabService();
    const close = tab.hold();
    await vi.waitFor(async () => {
      const state = await navigator.locks.query();
      expect(state.held?.map((lock) => lock.name)).toEqual([ASSISTANT_TAB]);
    });

    const page = new AssistantTabService();
    page.watch();
    await vi.waitFor(() => expect(page.openElsewhere()).toBe(true));
    close();
    await vi.waitFor(() => expect(page.openElsewhere()).toBe(false));
  });

  it('al tocar el botón bloquea enseguida; si la pestaña no se anuncia a tiempo, se desbloquea', () => {
    vi.useFakeTimers();
    try {
      const page = new AssistantTabService();
      page.expectOpening();
      expect(page.openElsewhere()).toBe(true);
      vi.advanceTimersByTime(OPENING_TIMEOUT_MS - 1);
      expect(page.openElsewhere()).toBe(true);
      vi.advanceTimersByTime(1);
      expect(page.openElsewhere()).toBe(false);
    } finally {
      vi.useRealTimers();
    }
  });

  it('al tocar el botón queda bloqueada hasta que la pestaña se anuncia y se cierra', async () => {
    const page = new AssistantTabService();
    const tab = new AssistantTabService();
    page.watch();
    page.expectOpening();
    const close = tab.hold();
    await vi.waitFor(async () => expect((await navigator.locks.query()).held).toHaveLength(1));
    await new Promise((resolve) => setTimeout(resolve, 20)); // entrega del mensaje del canal
    expect(page.openElsewhere()).toBe(true);
    close();
    await vi.waitFor(() => expect(page.openElsewhere()).toBe(false));
  });

  it('una pestaña que se cierra antes de obtener el lock no se anuncia', async () => {
    const first = new AssistantTabService();
    const closeFirst = first.hold();
    const second = new AssistantTabService();
    const closeSecond = second.hold(); // queda en espera
    closeSecond();

    const page = new AssistantTabService();
    page.watch();
    await vi.waitFor(() => expect(page.openElsewhere()).toBe(true));
    closeFirst();
    await vi.waitFor(() => expect(page.openElsewhere()).toBe(false));
    await new Promise((resolve) => setTimeout(resolve, 20));
    expect(page.openElsewhere()).toBe(false);
  });

  it('sin navigator.locks no bloquea nada', () => {
    delete (navigator as { locks?: unknown }).locks;
    const page = new AssistantTabService();
    page.watch();
    page.hold()();
    page.expectOpening();
    expect(page.openElsewhere()).toBe(false);
  });
});
