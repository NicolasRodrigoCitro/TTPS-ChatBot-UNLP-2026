// `ng build` reemplaza este archivo por `environment.prod.ts` (ver `fileReplacements` en angular.json).

export const environment = {
  production: false,
  // API de chat de backend-flask (context/specs/backend-api-chat.md).
  chatApiUrl: 'http://localhost:5000/api/v1/chat',
  // Flask espera a n8n hasta 350 s; el frontend, 360 s (D-019).
  chatRequestTimeoutMs: 360_000,
};
