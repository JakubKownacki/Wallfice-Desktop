'use strict';
const all = selector => [...document.querySelectorAll(selector)];
const tabs = all('.tabs button');
const shots = all('.screen');
const viewer = document.querySelector('dialog');
const large = viewer.querySelector('img');
tabs.forEach((tab, i) => tab.addEventListener('click', () => {
  tabs.forEach((item, n) => {
    item.setAttribute('aria-pressed', String(n === i));
    shots[n].hidden = n !== i;
  });
}));
shots.forEach(button => button.addEventListener('click', () => {
  const img = button.querySelector('img');
  large.alt = img.alt;
  large.src = img.src;
  viewer.showModal();
}));
viewer.querySelector('button').addEventListener('click', () => viewer.close());
viewer.addEventListener('click', event => { if (event.target === viewer) viewer.close(); });
const input = document.querySelector('#q');
const plain = text => text.toLocaleLowerCase('pl').normalize('NFD').replace(/[\u0300-\u036f]/g, '').replaceAll('ł','l');
const entries = all('#tools li').map(el => [el, plain(el.textContent)]);
const groups = all('#tools section');
function filter() {
  const words = plain(input.value).trim().split(/\s+/);
  let count = 0;
  entries.forEach(([el, name]) => {
    el.hidden = !words.every(w => name.includes(w));
    if (!el.hidden) count++;
  });
  groups.forEach(group => { group.hidden = !group.querySelector('li:not([hidden])'); });
  document.querySelector('#matches').textContent = count ? count + ' / ' + entries.length : 'Brak wyników. Spróbuj krótszej nazwy.';
}
input.addEventListener('input', filter);
filter();
document.documentElement.classList.add('js');
