import { renderMarkdown } from './markdown';

describe('renderMarkdown', () => {
  it('convierte negritas, listas y enlaces', () => {
    const html = renderMarkdown('**Inscripción**\n\n- Cursadas\n- Finales\n\n[Cartelera](https://www.info.unlp.edu.ar)');

    expect(html).toContain('<strong>Inscripción</strong>');
    expect(html).toContain('<li>Cursadas</li>');
    expect(html).toContain(
      '<a href="https://www.info.unlp.edu.ar" target="_blank" rel="noopener noreferrer">Cartelera</a>',
    );
  });

  it('muestra el HTML crudo como texto', () => {
    const html = renderMarkdown('<img src=x onerror="alert(1)">');
    expect(html).not.toContain('<img');
    expect(html).toContain('&lt;img');
  });

  it('no carga imágenes: las muestra como enlace', () => {
    const html = renderMarkdown('![logo](https://example.org/x.png)');
    expect(html).not.toContain('<img');
    expect(html).toContain('<a href="https://example.org/x.png" target="_blank" rel="noopener noreferrer">logo</a>');
  });
});
