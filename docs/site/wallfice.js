'use strict';

function initNavigation() {
  const menu = document.getElementById('menu');
  const sections = document.getElementById('sections');
  const compact = matchMedia('(max-width: 800px)');

  function setOpen(open) {
    menu.hidden = !compact.matches;
    menu.setAttribute('aria-expanded', String(open));
    sections.hidden = compact.matches && !open;
  }
  function toggle() {
    setOpen(sections.hidden);
  }
  setOpen(false);
  compact.addEventListener('change', () => setOpen(false));
  menu.addEventListener('click', toggle);
  document.addEventListener('click', event => {
    if (!sections.hidden && compact.matches && !menu.contains(event.target)) setOpen(false);
  });
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && compact.matches && !sections.hidden) {
      setOpen(false);
      menu.focus();
    }
  });
  document.querySelector('nav').addEventListener('focusout', event => {
    if (event.relatedTarget && !event.currentTarget.contains(event.relatedTarget)) setOpen(false);
  });
}

function initCatalog() {
  const filterBar = document.querySelector('.filter');
  const search = filterBar.querySelector('input');
  const category = filterBar.querySelector('select');
  const count = filterBar.querySelector('output');
  const expand = document.getElementById('expand');
  const fold = value => value.toLocaleLowerCase('pl').normalize('NFD')
    .replace(/\p{M}/gu, '').replaceAll('ł', 'l');
  const aliases = {
    rescue: 'odzyskiwanie usunięte pliki ratunek dysk pendrive FAT naprawa',
    docx: 'edytor tekstu dokumenty', sheet: 'arkusze kalkulacyjne',
    slides: 'prezentacje slajdy', captions: 'transkrypcja tłumaczenie napisów'
  };

  function updateExpand() {
    const visible = groups.filter(group => !group.section.hidden);
    expand.hidden = !visible.length;
    expand.textContent = visible.every(group => !group.list.hidden)
      ? 'Zwiń wszystkie' : 'Rozwiń wszystkie';
  }

  // Pozostaw pełny katalog w HTML dla czytelników bez JavaScriptu.
  const groups = [...document.querySelectorAll('#items .group')].map((section, index) => {
    const heading = section.querySelector('h3');
    const name = heading.textContent;
    const list = section.querySelector('ul');
    const entries = [...list.children].map(item => {
      const labels = [...item.children].map(child => child.textContent);
      const text = [name, ...labels, item.dataset.alias, aliases[item.dataset.key]];
      return { item, text: fold(text.join(' ')) };
    });
    category.add(new Option(name, name));
    const button = document.createElement('button');
    const amount = document.createElement('span');
    button.type = 'button';
    list.id = 'narzedzia-' + index;
    button.setAttribute('aria-controls', list.id);
    button.append(name, amount);
    heading.replaceChildren(button);
    function show(open) {
      list.hidden = !open;
      button.setAttribute('aria-expanded', String(open));
    }
    button.addEventListener('click', () => {
      show(list.hidden);
      updateExpand();
    });
    return { name, section, list, entries, amount, show };
  });

  function filter() {
    const query = fold(search.value.trim());
    const terms = query.split(/\s+/);
    let total = 0;
    for (const group of groups) {
      let visible = 0;
      const selected = !category.value || category.value === group.name;
      for (const { item, text } of group.entries) {
        item.hidden = !selected || !terms.every(term => text.includes(term));
        if (!item.hidden) visible++;
      }
      group.section.hidden = !visible;
      group.amount.textContent = visible;
      group.show(Boolean(query || category.value));
      total += visible;
    }
    count.textContent = total ? 'Liczba narzędzi: ' + total : 'Brak wyników. Zmień filtr lub kategorię.';
    updateExpand();
  }

  search.addEventListener('input', filter);
  category.addEventListener('change', filter);
  expand.addEventListener('click', () => {
    const visible = groups.filter(group => !group.section.hidden);
    const open = visible.some(group => group.list.hidden);
    visible.forEach(group => group.show(open));
    updateExpand();
  });
  document.getElementById('reset').addEventListener('click', () => {
    category.value = '';
    search.value = '';
    filter();
    search.focus();
  });
  filter();
  filterBar.hidden = false;
}

function initGallery() {
  const bar = document.querySelector('.gallerybar');
  const views = document.getElementById('views');
  const gallery = [...document.querySelectorAll('.showcase article')];
  const shortcuts = bar.querySelectorAll('[data-screen]');
  let group;
  gallery.forEach((screen, index) => {
    if (!group || group.label !== screen.dataset.group) {
      group = document.createElement('optgroup');
      group.label = screen.dataset.group;
      views.append(group);
    }
    group.append(new Option(screen.dataset.name, index));
  });
  function displayScreen(index) {
    const pos = (index + gallery.length) % gallery.length;
    views.selectedIndex = pos;
    gallery.forEach((screen, i) => { screen.hidden = pos !== i; });
    const name = gallery[pos].dataset.name;
    for (const button of shortcuts) {
      button.setAttribute('aria-pressed', String(button.dataset.screen === name));
    }
    const position = document.getElementById('position');
    position.textContent = (pos + 1) + ' / ' + gallery.length;
    position.setAttribute('aria-label', name + ', ' + (pos + 1) + ' z ' + gallery.length);
  }
  for (const button of shortcuts) {
    const index = gallery.findIndex(item => item.dataset.name === button.dataset.screen);
    if (index < 0) button.hidden = true;
    else button.addEventListener('click', () => displayScreen(index));
  }
  views.addEventListener('change', () => displayScreen(views.selectedIndex));
  document.getElementById('prev').onclick = () => displayScreen(views.selectedIndex - 1);
  document.getElementById('next').onclick = () => displayScreen(views.selectedIndex + 1);
  displayScreen(0);
  bar.hidden = false;
}

function initZoom() {
  const modal = document.getElementById('zoom');
  if (!modal.showModal) return;
  const photo = modal.querySelector('img');
  function toggleZoom() {
    const enlarged = photo.classList.toggle('actual');
    photo.setAttribute('aria-pressed', String(enlarged));
    if (!enlarged) modal.scrollTo(0, 0);
  }
  document.querySelectorAll('.shot, .showcase article > div a').forEach(link => {
    link.addEventListener('click', event => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      photo.alt = (link.querySelector('img') || link.closest('article').querySelector('img')).alt;
      photo.src = link.href;
      modal.showModal();
      modal.scrollTo(0, 0);
    });
  });
  modal.addEventListener('click', event => { if (event.target === modal) modal.close(); });
  photo.addEventListener('click', toggleZoom);
  photo.addEventListener('keydown', event => {
    if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault();
      toggleZoom();
    }
  });
  modal.addEventListener('close', () => {
    photo.classList.remove('actual');
    photo.setAttribute('aria-pressed', 'false');
  });
}

// Przy wyłączonym JavaScripcie przeglądarka wyświetla własne sterowanie.
function initMovie() {
  const movie = document.querySelector('#film video');
  const playSpot = document.querySelector('.play-spot');
  const fallback = document.querySelector('#film figcaption');
  function showFile() {
    playSpot.hidden = true;
    movie.controls = true;
    fallback.hidden = false;
  }
  if (!movie.canPlayType('video/mp4')) {
    showFile();
    return;
  }
  movie.addEventListener('error', showFile);
  movie.querySelector('source').addEventListener('error', showFile);
  movie.controls = false;
  playSpot.hidden = false;
  playSpot.addEventListener('click', async () => {
    playSpot.hidden = true;
    movie.controls = true;
    movie.focus({ preventScroll: true });
    try {
      await movie.play();
    } catch {
      showFile();
    }
  });
}

// GitHub Actions keeps test packages for a limited time.
function initDownloads() {
  const packages = document.getElementById('packages');
  if (!packages) return;
  const deadline = Date.parse(packages.dataset.until);

  function checkExpiry() {
    const remaining = deadline - Date.now();
    if (remaining > 0) {
      window.setTimeout(checkExpiry, Math.min(remaining, 2147483647));
      return;
    }
    packages.hidden = true;
    document.getElementById('unavailable').hidden = false;
    document.getElementById('download-options').hidden = true;
    document.querySelector('.intro .notice').textContent = 'Pobieranie paczek testowych zakończone.';
    document.querySelector('header .top').href = '#instalacja';
    document.querySelector('header .top').removeAttribute('aria-describedby');
    document.querySelector('header .top').textContent = 'Dostępność';
    document.querySelector('#instalacja h2').textContent = 'Dostępność Wallfice';
    document.getElementById('portable-help').hidden = true;
    for (const link of document.querySelectorAll('a[href="#przenosna"], a[href="#usb"]')) {
      link.href = '#instalacja';
    }
    if (['#przenosna', '#usb'].includes(location.hash)) {
      location.replace('#instalacja');
    }
  }
  checkExpiry();
  const panel = document.getElementById('zip-check');
  if (!panel || !window.crypto?.subtle) return;
  const picker = panel.querySelector('input');
  const status = panel.querySelector('[role=status]');
  panel.hidden = false;
  function showVerifier() {
    if (location.hash === '#zip-check' && !packages.hidden) {
      panel.open = true;
      panel.scrollIntoView();
    }
  }
  showVerifier();
  window.addEventListener('hashchange', showVerifier);
  picker.addEventListener('change', async () => {
    const file = picker.files[0];
    status.textContent = '';
    if (!file) return;
    const exe = file.name.toLowerCase().endsWith('.exe');
    const size = Number(exe ? picker.dataset.exeSize : picker.dataset.size);
    const expected = exe ? picker.dataset.exeSha : picker.dataset.sha;
    if (file.size !== size || (!exe && !file.name.toLowerCase().endsWith('.zip'))) {
      status.textContent = 'Plik nie pasuje do instalatora internetowego Wallfice 1.0. Sprawdź, czy wybrano właściwy ZIP lub EXE.';
      return;
    }
    status.textContent = 'Sprawdzam plik…';
    picker.disabled = true;
    try {
      const digest = await crypto.subtle.digest('SHA-256', await file.arrayBuffer());
      const hex = Array.from(new Uint8Array(digest), b => b.toString(16).padStart(2, '0')).join('');
      status.textContent = hex === expected
        ? 'Plik jest zgodny z kompilacją Wallfice 1.0 (3.0.0.11 · 452036e). Instalator nie ma podpisu wydawcy.'
        : 'Suma SHA-256 jest inna. Nie uruchamiaj tego pliku.';
    } catch {
      status.textContent = 'Nie udało się odczytać pliku. Sprawdź sumę SHA-256 ręcznie.';
    } finally {
      picker.disabled = false;
    }
  });
}

initDownloads();
initNavigation();
initCatalog();
initGallery();
initZoom();
initMovie();
