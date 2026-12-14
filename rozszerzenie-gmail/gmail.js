(() => {
  const editors='[contenteditable="true"][role="textbox"],[contenteditable="true"][g_editable="true"]';
  const sessions=new WeakMap();
  let active=null;
  function rootOf(editor){
    return editor.closest('[role="dialog"]') || editor.closest('.M9,.ip,.aoI,form');
  }
  function element(tag,text){
    const e=document.createElement(tag); if(text!==undefined)e.textContent=text; return e;
  }
  function button(text,fn){
    const b=element('button',text);b.type='button';b.onclick=fn;return b;
  }
  function editorText(editor){
    const copy=editor.cloneNode(true);
    copy.querySelectorAll('blockquote,.gmail_quote,.gmail_signature').forEach(n=>n.remove());
    copy.querySelectorAll('br').forEach(n=>n.replaceWith('\n'));
    copy.querySelectorAll('div,p').forEach(n=>n.append('\n'));return copy.textContent.trim();
  }
  function attachmentNames(root){
    const list=new Set();
    for(const n of root.querySelectorAll('.vI .vJ,.dL .vJ,[download_url],[data-attachment-name]')){
      const name=(n.getAttribute('data-attachment-name')||n.getAttribute('download')||n.textContent).trim();
      if(name && name.length<220)list.add(name);
    }
    return list;
  }
  function capture(files,session){
    if (!session) return;
    for(const f of files || [])session.files.set(f.name,f);
  }
  document.addEventListener('change',e=>{
    if(e.target instanceof HTMLInputElement && e.target.type==='file'){
      const outer=e.target.closest('[role="dialog"],.M9,.ip,.aoI,form');
      capture(e.target.files,(outer && sessions.get(outer)) || (!outer && active?.root.isConnected ? active:null));
    }
  },true);
  document.addEventListener('drop',e=>{
    const ed=e.target.closest?.(editors);
    const root=ed?rootOf(ed):e.target.closest?.('[role="dialog"],.M9,.ip,.aoI,form');
    if(root)capture(e.dataTransfer?.files,sessions.get(root));
  },true);
  async function ask(msg){
    const reply=await chrome.runtime.sendMessage(msg);
    if(!reply || reply.error)throw Error(reply?.error || 'Brak odpowiedzi Wallfice.');return reply;
  }
  function file64(file){
    return new Promise((ok,bad)=>{const reader=new FileReader();reader.onload=()=>ok(reader.result.split(',')[1]);reader.onerror=bad;reader.readAsDataURL(file);});
  }
  function install(root,editor){
    if(sessions.has(root))return;
    const host=element('div');host.dataset.wallfice='tools';const shadow=host.attachShadow({mode:'open'});
    const style=element('style',':host{display:block;position:relative;font:13px Arial,sans-serif;color:#173044;margin:4px 0}button,select{font:inherit;border:1px solid #abb8c6;border-radius:6px;padding:6px 9px;margin:2px;background:#fff;color:#153b5c;cursor:pointer}button:focus,select:focus{outline:2px solid #1864a2}.panel{padding:10px;border:1px solid #c5d4db;background:#f7fafb;border-radius:8px;max-height:280px;overflow:auto}p{margin:6px 0;white-space:pre-wrap}strong{display:block}details{margin:5px 0}small{display:block;color:#4b6170}');
    shadow.append(style);
    const tools=element('div');shadow.append(tools);
    const panel=element('div');panel.className='panel';panel.hidden=true;shadow.append(panel);
    const sess={root,files:new Map()};sessions.set(root,sess);
    root.addEventListener('focusin',()=>active=sess);
    root.addEventListener('pointerdown',()=>active=sess,true);
    const bar=root.querySelector('.aDh,.aoP .btC') || editor.parentElement;
    if(bar.contains(editor))bar.insertAdjacentElement('afterend',host);else bar.prepend(host);
    const status=element('p');status.setAttribute('role','status');
    async function checkPanel(){
      panel.hidden=false;panel.replaceChildren(status);status.textContent='Łączenie z Wallfice…';
      try{
        const data=await ask({op:'cases'});panel.replaceChildren();
        const subject=root.querySelector('[name="subjectbox"]')?.value || '';
        const select=element('select');select.setAttribute('aria-label','Sprawa');
        select.append(new Option('Wybierz sprawę',''));
        for(const c of data.cases)select.append(new Option(c.name,c.id));
        const matched=data.cases.filter(c=>(subject+' '+editorText(editor)).toLowerCase().includes(c.code.toLowerCase()));
        if(matched.length===1)select.value=matched[0].id;
        panel.append(element('strong','Projekt: '+data.project),select);
        const filesBox=element('div'),choices=new Map();panel.append(filesBox);
        const fileInput=element('input');fileInput.type='file';fileInput.multiple=true;fileInput.hidden=true;
        const names=attachmentNames(root);
        function option(name,file,selected){
          if(choices.has(name)){const v=choices.get(name);if(file){v.file=file;v.box.checked=true;}return;}
          const label=element('label'),box=element('input');box.type='checkbox';box.checked=selected;label.style.display='block';
          label.append(box,document.createTextNode(' '+name));filesBox.append(label);choices.set(name,{box,file});
        }
        for(const name of names)option(name,sess.files.get(name),true);
        for(const [name,file] of sess.files)if(!names.has(name))option(name,file,false);
        fileInput.onchange=()=>{for(const f of fileInput.files)option(f.name,f,true);};
        panel.append(element('small','Zaznacz pliki należące do tego szkicu. Jeśli ponownie otwarto maila, wskaż plik z dysku do porównania.'),fileInput,button('Wskaż plik',()=>fileInput.click()));
        const out=element('div');
        const run=button('Porównaj z ustaleniami',async()=>{
          if(!select.value){status.textContent='Najpierw wybierz sprawę w projekcie.';return;}
          run.disabled=true;out.replaceChildren();status.textContent='Odczyt szkicu i wybranych plików…';
          try{
            const files=[],unread=[];let total=0;
            for(const [name,v] of choices){
              if(!v.box.checked){if(names.has(name))unread.push(name);continue;}
              if(!v.file||v.file.size>8*1024*1024||total+v.file.size>16*1024*1024||files.length>=8){unread.push(name);continue;}
              total+=v.file.size;files.push({name,data:await file64(v.file)});
            }
            const result=await ask({op:'review',case:Number(select.value),body:editorText(editor),files,unread});
            status.textContent=result.summary+' · '+result.case;
            out.append(element('small','Przeczytane pliki: '+(result.files.join(', ')||'brak')+'. Porównane wartości: '+result.checks+'.'));
            for(const n of result.issues){
              const d=element('details');d.append(element('summary',n.title));
              for(const s of n.sources)d.append(element('p',s.name+' · '+s.label+'\n„'+s.quote+'”'));
              out.append(d);
            }
            if(result.issues.some(i=>i.level==='różnica')){
              out.append(button('Zmień załącznik',()=>{
                const attach=root.querySelector('[aria-label*="Dołącz pliki"],[aria-label*="Attach files"],[data-tooltip*="Dołącz pliki"],[data-tooltip*="Attach files"]');
                status.textContent='Usuń starą wersję w Gmailu i wybierz właściwy plik. Potem ponownie sprawdź szkic.';
                if(attach)attach.click();
              }));
            }
          }catch(e){status.textContent=e.message;}finally{run.disabled=false;}
        });
        panel.append(run,button('Zamknij',()=>panel.hidden=true),status,out);status.textContent='';
      }catch(e){status.textContent=e.message;panel.append(button('Parowanie',()=>ask({op:'options'})),button('Zamknij',()=>panel.hidden=true));}
    }
    tools.append(button('Wallfice · Sprawdź przed wysłaniem',checkPanel));
    tools.append(button('Dopilnuj',async()=>{
      panel.hidden=false;panel.replaceChildren(status);status.textContent='Wczytywanie spraw…';
      try{
        const data=await ask({op:'cases'});panel.replaceChildren(element('strong','Dopilnuj · '+data.project));
        const select=element('select');select.setAttribute('aria-label','Sprawa do pilnowania');select.append(new Option('Wybierz sprawę',''));
        for(const c of data.cases)select.append(new Option(c.name,c.id));panel.append(select);
        const subject=root.querySelector('[name="subjectbox"]')?.value || '';
        const match=data.cases.filter(c=>(subject+' '+editorText(editor)).includes(c.code));if(match.length===1)select.value=match[0].id;
        function input(name,type='text'){
          const row=element('label',name+' '),field=element('input');field.type=type;row.style.display='block';row.append(field);panel.append(row);return field;
        }
        const title=input('Dopilnuj czego?');title.placeholder='Do piątku potwierdzenie 110 zł i WZ';
        const sender=input('Adres rozmówcy','email'),due=input('Do dnia','date'),amount=input('Kwota');
        const contacts=[...root.querySelectorAll('[email]')].map(e=>e.getAttribute('email')).filter(Boolean);
        if(new Set(contacts).size===1)sender.value=contacts[0];
        const unit=element('select'),doc=element('select');unit.setAttribute('aria-label','Waluta');doc.setAttribute('aria-label','Oczekiwany dokument');
        for(const u of ['PLN','EUR','USD'])unit.append(new Option(u,u));
        for(const d of ['','WZ','Faktura','Zamówienie','Oferta'])doc.append(new Option(d||'Bez dokumentu',d));
        panel.append(unit,doc);
        panel.append(button('Rozpoznaj warunki',async()=>{try{const v=await ask({op:'goal_preview',title:title.value});amount.value=v.amount;unit.value=v.unit;doc.value=v.document;if(v.due)due.value=v.due;status.textContent='Sprawdź warunki i zatwierdź.';}catch(e){status.textContent=e.message;}}));
        const save=button('Zacznij pilnować',async()=>{
          if(!select.value || !title.value.trim() || !sender.value || !due.value){status.textContent='Wybierz sprawę, podaj polecenie, adres i datę.';return;}
          save.disabled=true;
          try{await ask({op:'goal_create',case:Number(select.value),sender:sender.value,title:title.value,due:due.value,amount:amount.value,unit:unit.value,document:doc.value});status.textContent='Zapisano w Wallfice. Sprawa jest w zakładce Dopilnuj.';}
          catch(e){status.textContent=e.message;save.disabled=false;}
        });
        panel.append(save,button('Zamknij',()=>panel.hidden=true),status);status.textContent='';
      }catch(e){status.textContent=e.message;}
    }));
    tools.append(button('Gotowa odpowiedź',async()=>{
      panel.hidden=false;panel.replaceChildren(status);
      try{
        const local=root.closest('[data-legacy-thread-id]');
        const visible=[...document.querySelectorAll('main [data-legacy-thread-id],[role=main] [data-legacy-thread-id]')].filter(n=>n.getClientRects().length);
        const source=local || (visible.length===1 ? visible[0]:null);
        const thread=source?.getAttribute('data-legacy-thread-id') || '';
        const accountNode=[...document.querySelectorAll('a[aria-label],button[aria-label]')].find(e=>/Google Account|Konto Google/i.test(e.getAttribute('aria-label')));
        const account=accountNode?.getAttribute('aria-label')?.match(/[\w.+-]+@[\w.-]+\.[a-z]+/i)?.[0] || '';
        const r=await ask({op:'reply',thread,account});
        if(!r.draft){status.textContent='Brak dopasowania konta i wątku. Gotowe propozycje znajdziesz również w aplikacji w Asystencie poczty.';return;}
        panel.append(element('p',r.question),element('p',r.draft),button('Kopiuj odpowiedź',()=>navigator.clipboard.writeText(r.draft)));
        status.textContent='Sprawdź szkic przed użyciem.';
      }catch(e){status.textContent=e.message;}finally{panel.append(button('Zamknij',()=>panel.hidden=true));}
    }));
  }
  function scan(){for(const editor of document.querySelectorAll(editors)){const root=rootOf(editor);if(root && (root.querySelector('[name="subjectbox"],.aDh,.btC') || /treść wiadomości|message body/i.test(editor.getAttribute('aria-label')||'')))install(root,editor);}}
  let queued=false;
  new MutationObserver(()=>{if(!queued){queued=true;requestAnimationFrame(()=>{queued=false;scan();});}}).observe(document.documentElement,{childList:true,subtree:true});
  scan();
})();
