/** Hora local `HH:mm`; con la fecha si no es de hoy. */
export function formatTime(date: Date, now = new Date()): string {
  const time = date.toLocaleTimeString('es-AR', { hour: '2-digit', minute: '2-digit', hour12: false });
  if (date.toDateString() === now.toDateString()) {
    return time;
  }
  const day = date.toLocaleDateString('es-AR', { day: '2-digit', month: '2-digit' });
  return `${day} ${time}`;
}
