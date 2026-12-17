import { TestBed } from '@angular/core/testing';

import { CONVERSATION_TTL_MS, ConversationStorageService, STORAGE_KEY } from './conversation-storage.service';

const ID = '3f1c2b9e-0000-4000-8000-000000000001';
const NOW = 1_800_000_000_000;

describe('ConversationStorageService', () => {
  let storage: ConversationStorageService;

  beforeEach(() => {
    localStorage.clear();
    storage = TestBed.inject(ConversationStorageService);
  });

  it('guarda el ID con la hora de actividad y lo lee mientras está vigente', () => {
    storage.save(ID, NOW);

    expect(JSON.parse(localStorage.getItem(STORAGE_KEY)!)).toEqual({ id: ID, lastActivity: NOW });
    expect(storage.read(NOW + CONVERSATION_TTL_MS)).toBe(ID);
  });

  it('a las 24 h sin actividad descarta el ID (US #8 esc. 3)', () => {
    storage.save(ID, NOW);

    expect(storage.read(NOW + CONVERSATION_TTL_MS + 1)).toBeNull();
    expect(localStorage.getItem(STORAGE_KEY)).toBeNull();
  });

  it.each([
    'no es json',
    JSON.stringify({ id: 'no-es-un-uuid', lastActivity: NOW }),
    JSON.stringify({ id: ID }),
    JSON.stringify(null),
  ])('un valor corrupto se borra: %s', (raw) => {
    localStorage.setItem(STORAGE_KEY, raw);

    expect(storage.read(NOW)).toBeNull();
    expect(localStorage.getItem(STORAGE_KEY)).toBeNull();
  });

  it('forget borra el ID', () => {
    storage.save(ID, NOW);
    storage.forget();
    expect(storage.read(NOW)).toBeNull();
  });
});
