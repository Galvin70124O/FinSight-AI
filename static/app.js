document.addEventListener('DOMContentLoaded', () => {
  const root = document.documentElement;
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const store = {
    set(key, value) { try { localStorage.setItem(key, value); } catch (e) { /* private mode: the theme lasts for this page only */ } },
  };

  // ---------- Theme ----------
  const themeButtons = document.querySelectorAll('[data-theme-toggle]');
  const syncTheme = () => {
    const dark = root.getAttribute('data-theme') === 'dark';
    themeButtons.forEach((button) => button.setAttribute('aria-label', dark ? 'Switch to light theme' : 'Switch to dark theme'));
    document.querySelector('meta[name="theme-color"]')?.setAttribute('content', getComputedStyle(root).getPropertyValue('--bg').trim());
  };
  const toggleTheme = () => {
    const next = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
    root.setAttribute('data-theme', next);
    store.set('finsight-theme', next);
    syncTheme();
  };
  themeButtons.forEach((button) => button.addEventListener('click', toggleTheme));
  syncTheme();

  // ---------- Goals live on the overview: its nav link lights up while they are on screen ----------
  const goals = document.getElementById('goals');
  if (goals && 'IntersectionObserver' in window) {
    new IntersectionObserver((entries) => {
      const onGoals = entries[entries.length - 1].isIntersecting;
      document.querySelectorAll('[data-spy]').forEach((link) => {
        const active = (link.dataset.spy === 'goals') === onGoals;
        link.classList.toggle('active', active);
        if (active) link.setAttribute('aria-current', onGoals ? 'location' : 'page'); else link.removeAttribute('aria-current');
      });
    }, { rootMargin: '-35% 0px -55% 0px' }).observe(goals);
  }

  // ---------- Month tabs: on a phone they are one row; bring the open month into it ----------
  document.querySelectorAll('[data-tabs]').forEach((tabs) => {
    const open = tabs.querySelector('[aria-current]');
    if (!open || tabs.scrollWidth <= tabs.clientWidth) return;
    const box = open.getBoundingClientRect();
    tabs.scrollLeft += box.left + box.width / 2 - tabs.getBoundingClientRect().left - tabs.clientWidth / 2;
  });

  // ---------- Charts: the server draws them; pointing at a bar puts its figures in the line above ----------
  const showLatest = (parent) => parent.querySelectorAll('[data-scroll-end]').forEach((el) => {
    el.scrollLeft = el.scrollWidth;
    if (el.scrollWidth <= el.clientWidth) return;
    // Too many months to fit: let Tab reach the chart so the arrow keys can scroll it.
    el.tabIndex = 0;
    el.setAttribute('role', 'group');
    el.setAttribute('aria-label', 'Chart, scrolls sideways');
  });
  showLatest(document);
  document.querySelectorAll('.chart').forEach((chart) => {
    const readout = chart.querySelector('[data-readout]');
    if (!readout) return;
    const resting = readout.textContent;
    chart.addEventListener('pointerover', (event) => {
      const column = event.target.closest('[data-say]');
      if (column) readout.textContent = column.dataset.say;
    });
    chart.querySelector('.cols').addEventListener('pointerleave', (event) => {
      if (event.pointerType === 'mouse') readout.textContent = resting;  // a tap keeps its figures
    });
  });

  // Month / Quarter / Year: all three charts are in the page; show the one picked.
  const rangeButtons = document.querySelectorAll('[data-range]');
  rangeButtons.forEach((button) => button.addEventListener('click', () => {
    rangeButtons.forEach((other) => other.setAttribute('aria-pressed', String(other === button)));
    document.querySelectorAll('[data-spending]').forEach((chart) => {
      chart.hidden = chart.dataset.spending !== button.dataset.range;
      if (!chart.hidden) showLatest(chart);
    });
  }));

  // ---------- Transactions on a phone: the summary, filters and chart open from one button ----------
  document.querySelectorAll('[data-month-more]').forEach((button) => button.addEventListener('click', () => {
    const open = button.getAttribute('aria-expanded') !== 'true';
    button.setAttribute('aria-expanded', String(open));
    const panel = document.getElementById(button.getAttribute('aria-controls'));
    if (open && panel) showLatest(panel);
  }));

  // ---------- Import dropzone ----------
  document.querySelectorAll('[data-dropzone]').forEach((zone) => {
    const input = zone.querySelector('input[type="file"]');
    const label = zone.querySelector('[data-dropzone-label]');
    const original = label?.textContent;
    const showFile = () => {
      const file = input?.files?.[0];
      zone.classList.toggle('has-file', Boolean(file));
      if (label) label.textContent = file ? `${file.name} · ${(file.size / 1024).toFixed(1)} KB` : original;
    };
    input?.addEventListener('change', showFile);
    ['dragenter', 'dragover'].forEach((type) => zone.addEventListener(type, () => zone.classList.add('is-over')));
    ['dragleave', 'drop'].forEach((type) => zone.addEventListener(type, () => zone.classList.remove('is-over')));
  });

  // ---------- Forms sent once: a second tap does nothing (the server also refuses a repeat) ----------
  document.querySelectorAll('form[data-once]').forEach((form) => form.addEventListener('submit', (event) => {
    if (form.dataset.sent) { event.preventDefault(); return; }
    form.dataset.sent = 'true';
    const button = form.querySelector('[type="submit"]');
    if (button) {
      button.dataset.label = button.textContent;
      button.setAttribute('aria-disabled', 'true');
      button.textContent = button.dataset.busy || 'Saving…';
    }
  }));
  // Back restores a sent page from the browser's cache as it was left: let its forms be sent again.
  window.addEventListener('pageshow', (event) => {
    if (!event.persisted) return;
    document.querySelectorAll('form[data-sent]').forEach((form) => {
      delete form.dataset.sent;
      const button = form.querySelector('[type="submit"][data-label]');
      if (button) { button.removeAttribute('aria-disabled'); button.textContent = button.dataset.label; }
    });
  });

  // ---------- Categories: filter merchants as you type (the Search button does the same on the server) ----------
  const merchantFilter = document.querySelector('[data-merchant-filter]');
  if (merchantFilter) {
    const merchants = [...document.querySelectorAll('[data-search]')];
    const none = document.querySelector('[data-merchant-filter-empty]');
    merchantFilter.addEventListener('input', () => {
      const query = merchantFilter.value.trim().toLowerCase();
      let shown = 0;
      merchants.forEach((item) => { item.hidden = !item.dataset.search.includes(query); shown += item.hidden ? 0 : 1; });
      if (none) none.hidden = shown > 0;
    });
  }

  // ---------- Category selects save as soon as one is picked; a toast offers Undo ----------
  const toast = document.getElementById('toast');
  const toastText = toast?.querySelector('[data-toast-text]');
  const toastUndo = toast?.querySelector('[data-toast-undo]');
  let toastTimer;
  const hideToast = () => { if (toast) toast.hidden = true; };
  const failure = (error) => (error instanceof TypeError ? 'no connection. Check it and try again.' : error.message);
  const postJson = async (url, body) => {
    const response = await fetch(url, { method: 'POST', body, headers: { Accept: 'application/json' } });
    const data = await response.json().catch(() => ({}));
    if (!response.ok || !data.ok) throw new Error(data.error || `the server answered ${response.status}.`);
    return data;
  };
  const showToast = (message, undoToken, csrf) => {
    if (!toast) return;
    toastText.textContent = message;
    toastUndo.hidden = !undoToken;
    toastUndo.onclick = async () => {
      toastUndo.disabled = true;
      clearTimeout(toastTimer);
      toastText.textContent = 'Undoing…';
      const body = new FormData();
      body.append('undo', undoToken);
      body.append('csrf_token', csrf);
      try {
        await postJson(toast.dataset.undoUrl, body);
        location.reload();  // every row shows its earlier category again, with "Undone" beside it
      } catch (error) {
        toastText.textContent = `Couldn't undo: ${failure(error)}`;
        toastUndo.disabled = false;
      }
    };
    toast.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(hideToast, 8000);
  };
  toast?.addEventListener('pointerenter', () => clearTimeout(toastTimer));
  toast?.addEventListener('focusin', () => clearTimeout(toastTimer));
  toast?.addEventListener('pointerleave', () => { toastTimer = setTimeout(hideToast, 4000); });

  // Show the new category where it is on screen. Names go in as text; the icon is the server's escaped markup.
  const showCategory = (form, data) => {
    const merchant = form.dataset.merchant;
    if (merchant) {
      const now = document.getElementById(`${merchant}-now`);
      if (now) { now.innerHTML = data.icon; now.append(data.category); }
      document.querySelectorAll(`#${merchant} .cat-rows select[name="category"]`).forEach((select) => {
        select.value = data.category;
        select.dataset.saved = data.category;
      });
      return;
    }
    const row = form.closest('tr');
    if (row) row.dataset.category = data.category;  // for the command menu; the select already shows it
  };

  document.querySelectorAll('form[data-autosave]').forEach((form) => {
    const select = form.querySelector('select[name="category"]');
    const status = form.querySelector('[data-save-status]');
    const say = (text, error = false) => { status.textContent = text; status.classList.toggle('is-error', error); };
    select.dataset.saved = select.value;
    const save = async () => {
      if (!select.value || select.value === select.dataset.saved) { say(''); return; }
      say('Saving…');
      try {
        const data = await postJson(form.action, new FormData(form));
        select.dataset.saved = select.value;
        say('Saved');
        showCategory(form, data);
        showToast(data.message, data.undo, form.elements.csrf_token.value);
      } catch (error) {
        select.value = select.dataset.saved;
        say(`Couldn't save: ${failure(error)}`, true);
      }
    };
    let wait;
    // A closed select changes on every arrow key; save the value the user stops on.
    select.addEventListener('change', () => { clearTimeout(wait); wait = setTimeout(save, 400); });
  });

  // ---------- Command palette (Ctrl/Cmd+K, or "/") ----------
  const palette = document.getElementById('palette');
  if (!palette) return;
  const paletteInput = document.getElementById('paletteInput');
  const paletteList = document.getElementById('paletteList');

  const ICONS = {
    go: '<path d="M5 12h14m-6-6 6 6-6 6"/>',
    section: '<path d="M4 6h16M4 12h10M4 18h7"/>',
    action: '<path d="M13 2 4 14h7l-1 8 9-12h-7z"/>',
  };
  let commands = [];
  try { commands = JSON.parse(document.getElementById('paletteCommands')?.textContent || '[]'); } catch (e) { commands = []; }
  document.querySelectorAll('[data-section]').forEach((section) => {
    if (section.id) commands.push({ group: 'Sections', label: section.dataset.section, target: section.id });
  });
  if (document.getElementById('demoForm')) commands.push({ group: 'Actions', label: 'Load sample data', action: 'demo' });
  const amountOf = (row) => [...row.querySelectorAll('.out, .inn')].map((cell) => cell.textContent.trim()).join('');
  const entries = [...document.querySelectorAll('tr.e')].map((row) => ({
    group: 'Entries on this page',
    label: row.querySelector('.nm').textContent.trim(),
    meta: `${row.dataset.category} · ${row.querySelector('.dt').textContent.trim()} · ₹${amountOf(row)}`,
    row,
  }));

  let results = [];
  let active = 0;
  let lastFocus = null;

  const run = (item) => {
    closePalette();
    if (item.href) { window.location.href = item.href; return; }
    const goTo = (el, block) => el?.scrollIntoView({ behavior: reducedMotion ? 'auto' : 'smooth', block });
    if (item.target) goTo(document.getElementById(item.target), 'start');
    if (item.row) {
      goTo(item.row, 'center');
      item.row.classList.add('flash-row');
      window.setTimeout(() => item.row.classList.remove('flash-row'), 1600);
    }
    if (item.action === 'theme') toggleTheme();
    if (item.action === 'logout') document.getElementById('logoutForm')?.requestSubmit();
    if (item.action === 'demo') document.getElementById('demoForm')?.requestSubmit();
  };

  const highlight = () => {
    paletteList.querySelectorAll('.palette-item').forEach((li) => {
      const selected = li.id === `palette-item-${active}`;
      li.setAttribute('aria-selected', String(selected));
      if (selected) li.scrollIntoView({ block: 'nearest' });
    });
    paletteInput.setAttribute('aria-activedescendant', `palette-item-${active}`);
  };

  const render = () => {
    const query = paletteInput.value.trim().toLowerCase();
    const match = (item) => !query || `${item.label} ${item.meta || ''}`.toLowerCase().includes(query);
    results = commands.filter(match);
    if (query) results = results.concat(entries.filter(match).slice(0, 8));
    active = Math.min(active, Math.max(results.length - 1, 0));

    paletteList.innerHTML = '';
    if (!results.length) {
      const empty = document.createElement('li');
      empty.className = 'palette-empty';
      empty.textContent = `Nothing matches “${paletteInput.value.trim()}”. Try a page, or a word from an entry on this one.`;
      paletteList.appendChild(empty);
      paletteInput.removeAttribute('aria-activedescendant');
      return;
    }
    let group = '';
    results.forEach((item, index) => {
      if (item.group !== group) {
        group = item.group;
        const heading = document.createElement('li');
        heading.className = 'palette-group';
        heading.setAttribute('role', 'presentation');
        heading.textContent = group;
        paletteList.appendChild(heading);
      }
      const li = document.createElement('li');
      li.className = 'palette-item';
      li.id = `palette-item-${index}`;
      li.setAttribute('role', 'option');
      const kind = item.href ? 'go' : item.target || item.row ? 'section' : 'action';
      li.innerHTML = `<svg viewBox="0 0 24 24" aria-hidden="true">${ICONS[kind]}</svg>`;
      const label = document.createElement('span');
      label.className = 'p-label';
      label.textContent = item.label;
      li.appendChild(label);
      if (item.meta) {
        const meta = document.createElement('span');
        meta.className = 'p-meta';
        meta.textContent = item.meta;
        li.appendChild(meta);
      }
      li.addEventListener('mousemove', () => { if (active !== index) { active = index; highlight(); } });
      li.addEventListener('click', () => run(item));
      paletteList.appendChild(li);
    });
    highlight();
  };

  const openPalette = () => {
    if (!palette.hidden) return;
    lastFocus = document.activeElement;
    palette.hidden = false;
    document.body.classList.add('palette-open');
    paletteInput.value = '';
    active = 0;
    render();
    paletteInput.focus();
  };
  function closePalette() {
    if (palette.hidden) return;
    palette.hidden = true;
    document.body.classList.remove('palette-open');
    lastFocus?.focus?.();
  }

  document.querySelectorAll('[data-palette-open]').forEach((button) => button.addEventListener('click', openPalette));
  palette.querySelectorAll('[data-palette-close]').forEach((el) => el.addEventListener('click', closePalette));
  paletteInput.addEventListener('input', () => { active = 0; render(); });
  paletteInput.addEventListener('keydown', (event) => {
    const count = Math.max(results.length, 1);
    if (event.key === 'ArrowDown') { event.preventDefault(); active = (active + 1) % count; highlight(); }
    if (event.key === 'ArrowUp') { event.preventDefault(); active = (active - 1 + count) % count; highlight(); }
    if (event.key === 'Enter' && results[active]) { event.preventDefault(); run(results[active]); }
    if (event.key === 'Tab') event.preventDefault(); // keep focus in the dialog
  });

  document.addEventListener('keydown', (event) => {
    const typing = /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName || '');
    if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
      event.preventDefault();
      if (palette.hidden) openPalette(); else closePalette();
    } else if (event.key === '/' && !typing && palette.hidden) {
      event.preventDefault();
      openPalette();
    } else if (event.key === 'Escape' && !palette.hidden) {
      closePalette();
    }
  });
});
