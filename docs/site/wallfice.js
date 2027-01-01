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
  menu.closest('nav').classList.add('ready');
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
    cut: 'usuń wytnij tło przezroczyste png włosy usuwanie tła', retouch: 'raw nef cr2 raf wywołanie odszumianie odszum negatyw panorama panoramę cienie światła',
    code: 'strony www tworzenie witryn witryny kreator sklep internetowy zrób z ai html',
    rescue: 'odzyskiwanie plików usunięte pliki ratunek dysk pendrive FAT naprawa',
    docx: 'edytor tekstu dokumenty word', sheet: 'arkusze kalkulacyjne excel',
    cv: 'życiorys resume', pdf: 'łącz scal połącz łączenie pdf',
    quiz: 'fiszek nauka powtórki testy kartkówka',
    slides: 'prezentacje slajdy powerpoint', captions: 'transkrypcja tłumaczenie napisów'
  };

  // Offer a known workflow even if the user's sentence isn't a catalogue title.
  const routes = [
    [/(?:usun|wytnij|usunac|bez).*tl[oa]|przezroczyst/, 'cut', 'poprawa-zdjec', 'Jak usunąć tło i zapisać PNG?'],
    [/\b(?:raw|nef|cr2|raf)\b|panoram|negatyw|odszum.*zdjec/, 'retouch', 'poprawa-zdjec', 'Jak wywołać RAW lub połączyć panoramę?'],
    [/znikn|skasow|zgubil|odzysk|usunalem|przepad|nie moge znalezc/, 'rescue', 'odzyskiwanie-plikow', 'Jak szukać utraconego pliku?'],
    [/podpis(?!y do)|podpsiz/, '', 'podpis-pdf', 'Jak wstawić podpis graficzny do PDF?'],
    [/usun.*(?:obiekt|osob|przechod|przedmiot)|retusz|zdjec.*wyblak|stare zdjec|popraw.*zdjec/, 'retouch', 'poprawa-zdjec', 'Jak poprawić zdjęcie i zachować oryginał?'],
    [/gosia|napisy|napisow|lektor|transkry|podpisy do filmu/, 'captions', 'napisy-do-filmu', 'Jak dodać napisy i głos lektora?'],
    [/(?:polacz|scal|zlacz).*pdf|pdf.*(?:polacz|scal)/, 'pdf', 'laczenie-pdf', 'Jak połączyć kilka plików PDF?'],
    [/(?:tlumacz|otworzyc).*(?:dokument|word|docx|xlsx|pptx|excel)/, '', 'otwieranie-docx-xlsx-pptx', 'Jak otworzyć i sprawdzić dokument?']
  ];
  const tip = document.querySelector('#guide-tip');
  const help = tip.querySelector('a');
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

  const entriesTotal = groups.reduce((sum, group) => sum + group.entries.length, 0);
  function filter() {
    const query = fold(search.value.trim());
    const route = !category.value && !/kwalifik|certyfikat|elektroniczn/.test(query) && routes.find(([pattern]) => pattern.test(query));
    tip.hidden = !route;
    if (route) {
      help.href = 'poradniki/' + route[2] + '/';
      help.textContent = route[3];
    }
    const words = query.split(/\s+/);
    const keywords = words.filter(word => !['zrob', 'mi', 'chce', 'jak', 'do', 'w', 'na', 'z'].includes(word));
    const terms = keywords.length ? keywords : words;
    let total = 0;
    for (const group of groups) {
      let visible = 0;
      const selected = !category.value || category.value === group.name;
      for (const { item, text } of group.entries) {
        item.hidden = !selected || (!(route && route[1] === item.dataset.key) && !terms.every(term => text.includes(term)));
        if (!item.hidden) visible++;
      }
      group.section.hidden = !visible;
      group.amount.textContent = visible;
      group.show(Boolean(query || category.value));
      total += visible;
    }
    count.textContent = total ? total + ' z ' + entriesTotal + ' narzędzi' : route ? 'Zobacz poradnik poniżej.' : 'Brak wyników. Zmień filtr lub kategorię.';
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
  const bar = document.querySelector('.shortcuts');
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
  function selectAnchor() {
    const index = gallery.findIndex(item => item.id && '#' + item.id === location.hash);
    if (index < 0) return;
    displayScreen(index);
    gallery[index].scrollIntoView();
  }
  displayScreen(0);
  window.addEventListener('hashchange', selectAnchor);
  document.querySelectorAll('a[href="#studio-www"],a[href^="#pracownia"]').forEach(link => {
    link.addEventListener('click', () => {
      if (link.hash === location.hash) selectAnchor();
    });
  });
  bar.hidden = false;
  document.querySelector('.controls').hidden = false;
  selectAnchor();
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

function initMovie() {
  const link = document.getElementById('film');
  const dialog = document.getElementById('movie');
  if (!dialog.showModal) return;
  const video = dialog.querySelector('video');
  const showFile = () => { document.getElementById('playback').hidden = false; };
  video.addEventListener('error', showFile);
  video.querySelector('source').addEventListener('error', showFile);
  link.addEventListener('click', event => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    if (!video.poster) video.poster = video.dataset.poster;
    dialog.showModal();
    video.play().catch(error => {
      if (error.name === 'NotSupportedError') showFile();
    });
  });
  dialog.addEventListener('close', () => video.pause());
  dialog.addEventListener('click', event => { if (event.target === dialog) dialog.close(); });
}

function initDemo() {
  const cards = [['Portugalia', 'Lizbona'], ['Norwegia', 'Oslo'], ['Włochy', 'Rzym'],
    ['Austria', 'Wiedeń'], ['Grecja', 'Ateny']];
  const copy = document.getElementById('copy-command');
  const command = copy.previousElementSibling;
  if (navigator.clipboard?.writeText) {
    copy.hidden = false;
    let timer;
    copy.addEventListener('click', async () => {
      try {
        await navigator.clipboard.writeText(command.textContent);
        copy.textContent = 'Skopiowano';
      } catch {
        const selection = window.getSelection();
        selection.selectAllChildren(command);
        copy.textContent = 'Zaznaczono';
      }
      clearTimeout(timer);
      timer = setTimeout(() => { copy.textContent = 'Kopiuj'; }, 2500);
    });
  }
  const review = document.getElementById('review');
  const question = document.getElementById('capital');
  const prompt = question.textContent;
  let index = 0;
  let answered = false;
  review.addEventListener('click', () => {
    if (answered) index = (index + 1) % cards.length;
    answered = !answered;
    document.getElementById('round').textContent = 'Fiszka ' + (index + 1) + ' z ' + cards.length;
    document.getElementById('country').textContent = cards[index][0];
    question.textContent = answered ? cards[index][1] : prompt;
    question.classList.toggle('answer', answered);
    review.firstChild.textContent = !answered ? 'Pokaż odpowiedź '
      : index === cards.length - 1 ? 'Powtórz zestaw ' : 'Następna fiszka ';
  });
  review.hidden = false;
}

function initAnchors() {
  function reveal() {
    const target = document.getElementById(location.hash.slice(1));
    const section = target?.closest('details');
    if (!section) return;
    section.open = true;
    section.scrollIntoView();
  }
  window.addEventListener('hashchange', reveal);
  document.addEventListener('click', event => {
    const link = event.target.closest('a[href^="#"]');
    if (link && link.hash === location.hash) reveal();
  });
  reveal();
}

function initDownloads() {
  const panel = document.getElementById('zip-check');
  if (!panel || !window.crypto?.subtle) return;
  const picker = panel.querySelector('input');
  const status = panel.querySelector('[role=status]');
  document.getElementById('file-choice').hidden = false;
  picker.addEventListener('change', async () => {
    const file = picker.files[0];
    status.textContent = '';
    if (!file) return;
    const exe = file.name.toLowerCase().endsWith('.exe');
    const src = !exe && file.size === Number(picker.dataset.srcSize);
    const size = Number(exe ? picker.dataset.exeSize : src ? picker.dataset.srcSize : picker.dataset.size);
    const expected = exe ? picker.dataset.exeSha : src ? picker.dataset.srcSha : picker.dataset.sha;
    if (file.size !== size || (!exe && !file.name.toLowerCase().endsWith('.zip'))) {
      status.textContent = 'Plik nie pasuje do wydania Wallfice 1.3.4. Sprawdź, czy wybrano właściwy ZIP lub EXE.';
      return;
    }
    status.textContent = 'Sprawdzam plik…';
    picker.disabled = true;
    try {
      const digest = await crypto.subtle.digest('SHA-256', await file.arrayBuffer());
      const hex = Array.from(new Uint8Array(digest), b => b.toString(16).padStart(2, '0')).join('');
      status.textContent = hex === expected
        ? 'Plik jest zgodny z wydaniem Wallfice 1.3.4. Instalator nie ma podpisu wydawcy.'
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
initDemo();
initAnchors();

{
  const copy = document.querySelector('#copy-download');
  const link = document.querySelector('#download-options .button');
  if (copy && link && navigator.clipboard?.writeText) {
    copy.hidden = false;
    copy.addEventListener('click', async () => {
      try {
        await navigator.clipboard.writeText(link.href);
        copy.textContent = 'Skopiowano link do instalatora Windows';
      } catch {
        copy.textContent = 'Przytrzymaj przycisk pobierania i wybierz Kopiuj link';
      }
    });
  }
}
