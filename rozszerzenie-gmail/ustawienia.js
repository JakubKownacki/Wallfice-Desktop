const token=document.querySelector('#token'),statusBox=document.querySelector('#status');
chrome.storage.local.get('token').then(r=>{if(r.token)statusBox.textContent='Kod jest zapisany w tej przeglądarce.';});
document.querySelector('#save').onclick=async()=>{
  if(!/^[A-Za-z0-9_-]{43}$/.test(token.value.trim())){statusBox.textContent='Sprawdź kod skopiowany z aplikacji.';return;}
  await chrome.storage.local.set({token:token.value.trim()});token.value='';
  const r=await chrome.runtime.sendMessage({op:'cases'});statusBox.textContent=r.error||'Połączono z projektem '+r.project+'.';
};
document.querySelector('#forget').onclick=async()=>{await chrome.storage.local.remove('token');statusBox.textContent='Usunięto kod z przeglądarki.';};
