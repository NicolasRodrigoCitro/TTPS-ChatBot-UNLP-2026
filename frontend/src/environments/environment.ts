// `ng build` reemplaza este archivo por `environment.prod.ts` (ver `fileReplacements` en angular.json).

export const environment = {
  production: false,
  // API de chat de backend-flask (context/specs/backend-api-chat.md).
  chatApiUrl: 'http://localhost:5000/api/v1/chat',
  // Flask y el frontend esperan hasta 6 minutos (D-019).
  chatRequestTimeoutMs: 360_000,
};
