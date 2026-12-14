/* Integration fixture. Run with jsdom 26, a paired test project and WALLFICE_TEST_TOKEN. */
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const {webcrypto}=require('node:crypto'),{JSDOM}=require('jsdom');
const dir='rozszerzenie-gmail/';
const actualToken=process.env.WALLFICE_TEST_TOKEN;assert(actualToken);
let receiver;
const runtime={
  getURL:()=> 'chrome-extension://fixture/',
  onMessage:{addListener:fn=>{receiver=fn;}},
  sendMessage:message=>new Promise(resolve=>receiver(message,{tab:{url:'https://mail.google.com/mail/u/0/'}},resolve))
};
vm.runInNewContext(fs.readFileSync(dir+'worker.js','utf8'),{chrome:{runtime,storage:{local:{get:async()=>({token:actualToken})}}},fetch,crypto:webcrypto,TextEncoder,Uint8Array});
const dom=new JSDOM('<main><div role="dialog"><input name="subjectbox" value="Oferta LT-4"><div><div contenteditable="true" role="textbox" aria-label="Treść wiadomości">Potwierdzam cenę 110 zł netto miesięcznie.</div></div><div class="aDh"><input id="file" type="file"></div><span data-attachment-name="Oferta.pdf">Oferta.pdf</span></div></main>',{url:'https://mail.google.com/mail/u/0/',runScripts:'outside-only',pretendToBeVisual:true});
dom.window.chrome={runtime};dom.window.eval(fs.readFileSync(dir+'gmail.js','utf8'));
const doc=dom.window.document,shadow=doc.querySelector('[data-wallfice]').shadowRoot;
const find=text=>[...shadow.querySelectorAll('button')].find(x=>x.textContent===text);
async function wait(check){for(let i=0;i<200;i++){if(check())return;await new Promise(r=>setTimeout(r,25));}throw Error(shadow.textContent);}
(async()=>{
 const chooser=doc.querySelector('#file');
 const content=fs.readFileSync('examples/Kontrola-wysylki/LT-4-oferta-pierwotna.pdf');
 Object.defineProperty(chooser,'files',{value:[new dom.window.File([content],'Oferta.pdf',{type:'application/pdf'})]});
 chooser.dispatchEvent(new dom.window.Event('change',{bubbles:true}));
 find('Wallfice · Sprawdź przed wysłaniem').click();
 await wait(()=>find('Porównaj z ustaleniami'));
 assert(shadow.querySelector('select').value);find('Porównaj z ustaleniami').click();
 await wait(()=>shadow.textContent.includes('Wykryto różnice · LT-4'));
 assert(shadow.textContent.includes('Strona 2'));assert(shadow.textContent.includes('140 PLN'));
 find('Dopilnuj').click();await wait(()=>find('Rozpoznaj warunki'));
 const [title,sender,due,amount]=shadow.querySelectorAll('.panel input');
 title.value='Potwierdzenie 110 zł i WZ do piątku';sender.value='ola@example.test';
 find('Rozpoznaj warunki').click();await wait(()=>amount.value==='110' && !!due.value);
 find('Zacznij pilnować').click();await wait(()=>shadow.textContent.includes('Zapisano w Wallfice'));
 assert.equal(doc.querySelectorAll('[data-wallfice]').length,1);console.log('Gmail fixture OK: DOM, extension worker, pairing, PDF page two and goal creation.');
})().catch(err=>{console.error(err.message);process.exitCode=1;});
