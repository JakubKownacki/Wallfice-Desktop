'use strict';
(() => {
  const panel = document.getElementById('package');
  const list = document.getElementById('pieces');
  const button = document.getElementById('get');
  const feedback = document.getElementById('source');
  const cancel = document.getElementById('stop');
  const manifest = window.wallficeFiles;
  if (!Array.isArray(manifest) || manifest.length !== 10) return;
  const allowed = /^(?:Wallfice-Instaluj\.exe|Wallfice-Mowa\.00[1-4]|Wallfice-Qwen\.00[1-5])$/;
  if (new Set(manifest.map(f => f.name)).size !== 10 ||
      manifest.some(f => !allowed.test(f.name) || !/^[a-f0-9]{64}$/.test(f.sha256)
                 || !Number.isSafeInteger(f.bytes) || f.bytes<=0 || f.bytes>500000000)) return;
  for (const f of manifest) {
    const li = document.createElement('li');
    const link = document.createElement('a');
    link.download = f.name;
    link.href = 'wallfice/' + f.name;
    link.textContent = f.name;
    const digest = document.createElement('code');
    digest.textContent = f.sha256;
    li.append(link,' · '+(f.bytes / 1e6).toFixed(1)+' MB',digest);
    list.append(li);
  }
  panel.hidden = false;
  const manual = document.getElementById('manual');
  feedback.textContent = 'Wszystkie 10 plików musi trafić do jednego folderu. Po pobraniu otwórz tylko Wallfice-Instaluj.exe.';
  if (!('showDirectoryPicker' in window) || !window.isSecureContext || !crypto.subtle || location.protocol === 'file:') {
    manual.open = true;
    return;
  }
  button.hidden = false;
  let controller;
  cancel.addEventListener('click', () => controller?.abort());
  async function check(file, info) {
    if (file.size !== info.bytes) throw new Error('Zły rozmiar pliku.');
    const data = await crypto.subtle.digest('SHA-256', await file.arrayBuffer());
    const digest = Array.from(new Uint8Array(data), v => v.toString(16).padStart(2,'0')).join('');
    if (digest !== info.sha256) throw new Error('Niezgodna suma pliku.');
  }
  async function transfer(dir, info, signal) {
    let dest;
    try {
      dest = await dir.getFileHandle(info.name);
    } catch (e) {
      if (e.name !== 'NotFoundError') throw e;
    }
    if (dest) {
      await check(await dest.getFile(), info);
      return;
    }
    const response = await fetch('wallfice/'+info.name,{signal,credentials:'omit',redirect:'error'});
    if (response.status !== 200 || !response.body) throw new Error('Brak pliku na serwerze.');
    const chunks = [];
    let total = 0;
    const reader = response.body.getReader();
    for (;;) {
      const item = await reader.read();
      if (item.done) break;
      total += item.value.byteLength;
      if (total > info.bytes) { await reader.cancel(); throw new Error('Plik jest za duży.'); }
      chunks.push(item.value);
    }
    const blob = new Blob(chunks);
    chunks.length = 0;
    await check(blob,info);
    signal.throwIfAborted();
    dest = await dir.getFileHandle(info.name,{create:true});
    if ((await dest.getFile()).size) throw new Error('Nazwa jest zajęta.');
    const stream = await dest.createWritable();
    try {
      await stream.write(blob);
      await stream.close();
    } catch (error) {
      await stream.abort().catch(()=>{});
      throw error;
    }
    await check(await dest.getFile(),info);
  }
  button.addEventListener('click',async () => {
    button.disabled = true;
    controller = new AbortController();
    try {
      const selected = await window.showDirectoryPicker({mode:'readwrite'});
      cancel.hidden = false;
      const folder = await selected.getDirectoryHandle('Wallfice',{create:true});
      for (const [i,f] of manifest.entries()) {
        controller.signal.throwIfAborted();
        feedback.textContent = 'Pobieranie i sprawdzanie '+(i+1)+' z 10 · '+f.name;
        await transfer(folder, f, controller.signal);
      }
      feedback.textContent = 'Sprawdzono 10 plików. W folderze Wallfice uruchom Wallfice-Instaluj.exe.';
    } catch (error) {
      feedback.textContent = error.name === 'AbortError' ? 'Pobieranie przerwane. Możesz wznowić je w tym samym folderze.' :
        'Nie udało się potwierdzić kompletu. Sprawdź wolne miejsce i dostęp do zapisu. Wybierz pusty folder lub pobierz pliki osobno.';
      manual.open = true;
    } finally {
      button.disabled = false;
      cancel.hidden = true;
    }
  });
})();
