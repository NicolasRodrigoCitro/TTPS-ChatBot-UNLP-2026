/*
 * Panel de posiciones de las preguntas frecuentes (backoffice, D-027).
 * Dibuja los casilleros y las inactivas a partir de los datos del servidor, permite
 * arrastrar o elegir con clic/teclado y deja el resultado en los campos ocultos slot_N.
 * Los textos se insertan con textContent: los escribió un administrador, no son HTML.
 */
(() => {
  // Casilleros y preguntas son <div role="button">: Firefox no arrastra elementos <button>.
  const control = (className, label) => {
    const node = document.createElement('div');
    node.className = className;
    node.tabIndex = 0;
    node.setAttribute('role', 'button');
    if (label) node.setAttribute('aria-label', label);
    node.addEventListener('keydown', (event) => {
      if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); node.click(); }
    });
    return node;
  };
  const el = (tag, className, text) => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text != null) node.textContent = text;
    return node;
  };

  function setup(board) {
    const data = JSON.parse(board.querySelector('[data-faq-board-data]').textContent);
    const inputs = [...board.querySelectorAll('input[name^="slot_"]')];
    const list = board.querySelector('.faq-slots');
    const tray = board.querySelector('[data-faq-tray]');
    const status = board.querySelector('[data-faq-board-status]');
    const current = board.dataset.current || null;
    const currentInput = board.dataset.currentInput ? document.getElementById(board.dataset.currentInput) : null;
    const initial = data.slots.slice();
    let slots = data.slots.slice();
    let picked = null; // { from: 'tray', id } | { from: 'slot', index }

    const question = (id) => {
      if (id === current && currentInput) return currentInput.value.trim() || 'Esta pregunta';
      const item = data.items.find((i) => i.id === id);
      return item ? item.question : '';
    };
    const changed = () => slots.some((id, i) => id !== initial[i]);

    // Al redibujar se recrean los controles: el foco vuelve al equivalente (por casillero o por pregunta).
    function focusKey() {
      const active = document.activeElement;
      return active && board.contains(active) ? active.dataset.key : null;
    }
    function redraw(key = focusKey()) {
      render();
      if (key) board.querySelector(`[data-key="${key}"]`)?.focus();
    }

    function commit(message, key) {
      picked = null;
      inputs.forEach((input, i) => { input.value = slots[i] || ''; });
      redraw(key);
      if (message) status.textContent = message;
      board.dispatchEvent(new CustomEvent('faq-board-change', { bubbles: true, detail: { changed: changed() } }));
    }

    function place(index) {
      if (!picked) return;
      if (picked.from === 'tray') {
        const replaced = slots[index];
        slots[index] = picked.id;
        commit(`«${question(picked.id)}» en la posición ${index + 1}` + (replaced ? `; «${question(replaced)}» queda inactiva.` : '.'), `slot-${index}`);
      } else if (picked.index === index) {
        pick(null);
        status.textContent = 'Elección cancelada.';
      } else {
        const from = picked.index;
        [slots[from], slots[index]] = [slots[index], slots[from]];
        commit(`Posiciones ${from + 1} y ${index + 1} intercambiadas.`, `slot-${index}`);
      }
    }

    function remove(index) {
      const id = slots[index];
      slots[index] = null;
      commit(`«${question(id)}» queda inactiva.`, `slot-${index}`);
    }

    function pick(next) {
      picked = next;
      redraw();
      if (picked) {
        const id = picked.from === 'tray' ? picked.id : slots[picked.index];
        status.textContent = `Elegiste «${question(id)}». Ahora elige una posición.`;
      }
    }

    function render() {
      list.replaceChildren();
      slots.forEach((id, index) => {
        const li = el('li');
        const slot = control('faq-slot' + (id ? '' : ' free'), `Posición ${index + 1}: ${id ? question(id) : 'libre'}`);
        slot.dataset.key = `slot-${index}`;
        const isPicked = Boolean(picked && picked.from === 'slot' && picked.index === index);
        if (picked) slot.classList.add('target');
        if (isPicked) slot.classList.add('picked');
        if (id) slot.setAttribute('aria-pressed', String(isPicked));
        if (id && id === current) slot.classList.add('current');
        if (id) {
          const grip = el('i', 'bi bi-grip-vertical faq-grip');
          grip.setAttribute('aria-hidden', 'true');
          slot.append(grip);
          slot.draggable = true;
          slot.addEventListener('dragstart', (event) => {
            event.dataTransfer.setData('text/plain', id);
            picked = { from: 'slot', index };
          });
        }
        slot.append(el('span', 'faq-num', String(index + 1)), el('span', 'faq-slot-title', id ? question(id) : 'Libre'));
        if (id === current) slot.append(el('span', 'badge bg-secondary', 'Esta'));
        slot.addEventListener('click', () => {
          if (picked) place(index);
          else if (id) pick({ from: 'slot', index });
          else status.textContent = 'Posición libre: primero elige una pregunta inactiva.';
        });
        slot.addEventListener('dragend', () => { picked = null; render(); });
        slot.addEventListener('dragover', (event) => { event.preventDefault(); slot.classList.add('over'); });
        slot.addEventListener('dragleave', (event) => { if (!slot.contains(event.relatedTarget)) slot.classList.remove('over'); });
        slot.addEventListener('drop', (event) => { event.preventDefault(); place(index); });
        li.append(slot);
        if (id) {
          const out = el('button', 'faq-slot-remove');
          out.type = 'button';
          out.dataset.key = `remove-${index}`;
          out.title = 'Sacar del chat';
          out.setAttribute('aria-label', `Sacar del chat: ${question(id)}`);
          out.append(el('i', 'bi bi-x-lg'));
          out.addEventListener('click', () => remove(index));
          li.append(out);
        }
        list.append(li);
      });

      tray.replaceChildren();
      data.items.filter((item) => !slots.includes(item.id)).forEach((item) => {
        const pill = control('faq-pill');
        pill.dataset.key = `item-${item.id}`;
        pill.draggable = true;
        if (picked && picked.from === 'tray' && picked.id === item.id) pill.classList.add('picked');
        if (item.id === current) pill.classList.add('current');
        pill.setAttribute('aria-pressed', String(Boolean(picked && picked.id === item.id)));
        const grip = el('i', 'bi bi-grip-vertical');
        grip.setAttribute('aria-hidden', 'true');
        pill.append(grip, document.createTextNode(question(item.id)));
        if (item.id === current) pill.append(el('span', 'badge bg-secondary', 'Esta'));
        pill.addEventListener('dragstart', (event) => {
          event.dataTransfer.setData('text/plain', item.id);
          picked = { from: 'tray', id: item.id };
        });
        pill.addEventListener('dragend', () => { picked = null; render(); });
        pill.addEventListener('click', () => pick(picked && picked.id === item.id ? null : { from: 'tray', id: item.id }));
        tray.append(pill);
      });
      if (!tray.children.length) tray.append(el('span', 'text-muted small', 'No hay preguntas inactivas.'));
    }

    tray.addEventListener('dragover', (event) => { event.preventDefault(); tray.classList.add('over'); });
    tray.addEventListener('dragleave', (event) => { if (!tray.contains(event.relatedTarget)) tray.classList.remove('over'); });
    tray.addEventListener('drop', (event) => {
      event.preventDefault();
      tray.classList.remove('over');
      if (picked && picked.from === 'slot') remove(picked.index);
    });
    board.addEventListener('keydown', (event) => {
      if (event.key === 'Escape' && picked) { pick(null); status.textContent = 'Elección cancelada.'; }
    });
    if (currentInput) currentInput.addEventListener('input', render);
    board.addEventListener('faq-board-reset', () => { slots = initial.slice(); commit('Cambios descartados.'); });
    render();
  }

  document.querySelectorAll('[data-faq-board]').forEach(setup);
})();
