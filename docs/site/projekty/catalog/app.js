document.documentElement.classList.add('js');
const get = id => document.getElementById(id);
get('year').textContent = new Date().getFullYear();
function menu(open) {
  get('nav').classList.toggle('open', open);
  get('menu').setAttribute('aria-expanded', String(open));
}
get('menu').onclick = () => menu(!get('nav').classList.contains('open'));
get('nav').onclick = () => menu(false);
document.addEventListener('keydown', e => { if(e.key === 'Escape' && get('nav').classList.contains('open')) {menu(false);get('menu').focus();} });
const light = get('light');
document.querySelectorAll('.photo').forEach(button => button.onclick = () => {
  light.querySelector('div').replaceChildren(button.querySelector('img').cloneNode(true));
  light.showModal();
});
get('close').onclick = () => light.close();
const form = get('compose');
if (form) form.onsubmit = e => {
  e.preventDefault();
  const msg = get('msg').value.trim();
  if (msg) location.href = 'mailto:' + form.dataset.mail + '?subject=' + encodeURIComponent(document.title) + '&body=' + encodeURIComponent(msg);
};

document.querySelectorAll('.estimate').forEach(box=>{
  const inputs = [...box.querySelectorAll('input[data-grosze]')];
  const output = box.querySelector('output');
  const zloty = new Intl.NumberFormat('pl-PL',{style:'currency',currency:'PLN'});
  function calculate(){
    const valid = inputs.every(i=>i.value==='' || (i.validity.valid && Number.isInteger(i.valueAsNumber)));
    const cents = inputs.reduce((sum,i)=>sum + Number(i.dataset.grosze)*Number(i.value),0);
    output.textContent = valid && Number.isSafeInteger(cents) ? 'Razem   '+zloty.format(cents/100) : 'Podaj całkowite ilości od 0 do 9999.';
  }
  box.addEventListener('input',calculate);
  box.querySelector('button').onclick=()=>{inputs.forEach(i=>i.value=0);calculate();inputs[0].focus();};
  box.hidden=false;
  calculate();
});
