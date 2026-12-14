chrome.runtime.onMessage.addListener((message,sender,done)=>{
  const page=sender.tab?.url || sender.url || '';
  const own=page.startsWith(chrome.runtime.getURL(''));
  if (!own && !page.startsWith('https://mail.google.com/')) return false;
  (async()=>{
    if(message.op==='options'){await chrome.runtime.openOptionsPage();return {};}
    if(!['cases','review','reply','goal_preview','goal_create'].includes(message.op))throw Error('Nieznana operacja.');
    const {token}=await chrome.storage.local.get('token');
    if(!token)throw Error('Kliknij ikonę rozszerzenia i wpisz kod z Wallfice.');
    const hex=bytes=>Array.from(new Uint8Array(bytes),n=>n.toString(16).padStart(2,'0')).join('');
    const utf=new TextEncoder(),secret=await crypto.subtle.digest('SHA-256',utf.encode(token)),id=hex(await crypto.subtle.digest('SHA-256',secret));
    const nonce=hex(crypto.getRandomValues(new Uint8Array(32)));
    const hello=await fetch('http://127.0.0.1:48761/hello',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id,nonce}),credentials:'omit',cache:'no-store',redirect:'error'});
    const response=await hello.json();
    const key=await crypto.subtle.importKey('raw',secret,{name:'HMAC',hash:'SHA-256'},false,['sign']);
    if(!hello.ok||hex(await crypto.subtle.sign('HMAC',key,utf.encode(nonce)))!==response.proof)throw Error('Nie rozpoznano projektu. Sparuj rozszerzenie ponownie w Wallfice.');
    const r=await fetch('http://127.0.0.1:48761/v1',{method:'POST',headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'},body:JSON.stringify(message),redirect:'error',cache:'no-store',credentials:'omit'});
    const data=await r.json();if(!r.ok)throw Error(data.error||'Błąd połączenia');return data;
  })().then(done).catch(e=>done({error:e.message==='Failed to fetch'?'Uruchom Wallfice i włącz połączenie z rozszerzeniem.':e.message}));return true;
});
