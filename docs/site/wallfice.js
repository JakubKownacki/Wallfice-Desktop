'use strict';
const search=document.querySelector('input[type=search]');
const category=document.querySelector('select');
const groups=Array.from(document.querySelectorAll('.group'));
const count=document.querySelector('output');
const fold=s=>s.toLocaleLowerCase('pl').normalize('NFD').replace(/\p{M}/gu,'').replaceAll('ł','l');
for (const group of groups) {
  const name=group.querySelector('h3').textContent;
  category.add(new Option(name,name));
}
function filter() {
  const terms=fold(search.value.trim()).split(/\s+/);
  let total=0;
  for (const group of groups) {
    const name=group.querySelector('h3').textContent;
    let visible=0;
    for (const item of group.querySelectorAll('li')) {
      const content=fold([name,item.textContent,item.dataset.alias].join(' '));
      item.hidden=!!(category.value && category.value!==name)||!terms.every(term=>content.includes(term));
      if (!item.hidden) visible++;
    }
    group.hidden=visible===0;
    total+=visible;
  }
  count.textContent=total?'Znaleziono '+total:'Brak wyników. Zmień filtr lub kategorię.';
}
search.addEventListener('input',filter);
category.addEventListener('change',filter);
filter();
