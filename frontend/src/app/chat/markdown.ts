import { Marked, Tokens } from 'marked';

function escapeHtml(text: string): string {
  return text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

const markdown = new Marked({
  async: false,
  gfm: true,
  breaks: true,
  renderer: {
    // El HTML crudo de la respuesta se muestra como texto, no se interpreta.
    html({ text }: Tokens.HTML | Tokens.Tag): string {
      return escapeHtml(text);
    },
    // Sin imágenes: cargarían URLs externas elegidas por el modelo (RNF 02). Se muestra un enlace.
    image({ href, text }: Tokens.Image): string {
      const label = escapeHtml(text || href);
      return `<a href="${escapeHtml(href)}" target="_blank" rel="noopener noreferrer">${label}</a>`;
    },
    link({ href, title, tokens }: Tokens.Link): string {
      const text = this.parser.parseInline(tokens);
      const titleAttr = title ? ` title="${escapeHtml(title)}"` : '';
      return `<a href="${escapeHtml(href)}"${titleAttr} target="_blank" rel="noopener noreferrer">${text}</a>`;
    },
  },
});

/**
 * Markdown → HTML para las respuestas del asistente (D-004.4). El resultado se
 * inserta con `[innerHTML]`, que además pasa por el sanitizador de Angular.
 */
export function renderMarkdown(text: string): string {
  return markdown.parse(text) as string;
}
