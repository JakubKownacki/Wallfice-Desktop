'use strict';
const search=document.querySelector('input[type=search]');
const category=document.querySelector('.filter select');
const groups=Array.from(document.querySelectorAll('.group'));
const count=document.querySelector('.filter output');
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
const views = document.getElementById('views');
const gallery = [...document.querySelectorAll('.showcase article')];
let group;
gallery.forEach((screen,index) => {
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
  gallery.forEach((screen,i) => { screen.hidden = pos !== i; });
  document.getElementById('position').textContent = (pos+1) + ' / ' + gallery.length;
}
views.addEventListener('change', () => displayScreen(views.selectedIndex));
document.getElementById('prev').onclick = () => displayScreen(views.selectedIndex - 1);
document.getElementById('next').onclick = () => displayScreen(views.selectedIndex + 1);
displayScreen(0);
document.querySelector('.gallerybar').hidden = false;

const modal = document.getElementById('zoom');
if (modal.showModal) {
  const photo = modal.querySelector('img');
  document.querySelectorAll('.shot, .showcase article > div a').forEach(link => {
    link.addEventListener('click', event => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      photo.alt = (link.querySelector('img') || link.closest('article').querySelector('img')).alt;
      photo.src = link.href;
      modal.showModal();
    });
  });
  modal.addEventListener('click', e => { if (e.target === modal) modal.close(); });
  photo.onclick = () => photo.classList.toggle('actual');
  modal.addEventListener('close', () => photo.classList.remove('actual'));
}

// Przy wyłączonym JavaScripcie przeglądarka wyświetla własne sterowanie.
const movie=document.querySelector('#film video');
const playSpot=document.querySelector('.play-spot');
if(movie && playSpot && movie.canPlayType('video/mp4')){
  movie.controls=false;
  playSpot.hidden=false;
  playSpot.addEventListener('click',async()=>{
    playSpot.hidden=true;
    movie.controls=true;
    movie.focus({preventScroll:true});
    try{
      await movie.play();
    }catch{
      // Przy blokadzie odtwarzania pozostaw sterowanie i link do MP4.
      movie.controls=true;
    }
  });
}
