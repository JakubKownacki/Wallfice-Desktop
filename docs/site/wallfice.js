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
      const content=fold([name,[...item.children].map(c=>c.textContent).join(' '),item.dataset.alias,item.dataset.key==='rescue'?'odzyskiwanie usunięte pliki ratunek dysk pendrive FAT naprawa':''].join(' '));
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

document.getElementById('reset').addEventListener('click',()=>{
  category.value='';
  search.value='';
  filter();
  search.focus();
});
const choices=document.querySelector('.choices');
const examples=[...document.querySelectorAll('.showcase article')];
const buttons=examples.map((item,i)=>{
  const button=document.createElement('button');
  button.type='button';
  button.textContent=item.dataset.name;
  button.addEventListener('click',()=>showExample(i));
  choices.append(button);
  return button;
});
function showExample(current){
  examples.forEach((item,i)=>{
    item.hidden=i!==current;
    buttons[i].setAttribute('aria-pressed',String(i===current));
  });
}
showExample(0);
choices.hidden=false;
