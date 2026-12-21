"""Generate disposable images, delete by filesystem API and verify exported bytes."""
import hashlib
from pathlib import Path
import tempfile
import struct
import shutil
import subprocess
import io
import os
from PIL import Image
from wallfice.office import rescue


def run(cmd, *args):
    subprocess.run([cmd, *args], check=True, stdout=subprocess.DEVNULL)


def verify(path, targets, output):
    before=rescue.digest(path)
    hits=rescue.scan(path, only_deleted=True)
    print(path.name, [(x.name,x.folder,x.length,x.status) for x in hits], flush=True)
    assert len(hits)==len(targets)
    assert all(x.folder and x.name in targets for x in hits)
    recovered=rescue.export(path,rescue.fingerprint(path),hits,output)
    got=[f.read_bytes() for f in recovered.iterdir() if f.name!='Wyniki.jsonl']
    assert sorted(got)==sorted(targets.values())
    assert before==rescue.digest(path)
    print("Zgodne bajty",len(got),"niezmieniony obraz",before)
    print("SHA-256 przywróconych plików", [hashlib.sha256(g).hexdigest() for g in got])


def main(root,out):
    for bits,mb in [(16,32),(32,80)]:
        path=root/f'FAT{bits}.img'
        with path.open('xb') as f:f.truncate(mb<<20)
        run('mkfs.fat','-F',str(bits),path)
        dirname='::/Wakacje nad morzem'
        run('mmd','-i',path,dirname)
        files=[]
        for i in range(75):
            file=root/f'A{i:03}.txt'
            file.write_text('Ten plik zostaje na miejscu '+str(i))
            files.append(file)
        run('mcopy','-i',path,*files,dirname+'/')
        buf=io.BytesIO()
        Image.new('RGB',(141,82),(30,176,136)).save(buf,'PNG')
        targets={'Zdjecie mojej rodziny.png':buf.getvalue(),'Opis podrozy.txt':('Moja wycieczka. Dzień pierwszy. '*30).encode()}
        for name,value in targets.items():
            tmp=root/name
            tmp.write_bytes(value)
            run('mcopy','-i',path,tmp,dirname+'/')
        assert not rescue.scan(path,only_deleted=True)
        for name in targets:
            run('mdel','-i',path,dirname+'/'+name)
        if bits==32:
            # Put an actual volume behind a primary partition at 1 MiB.
            outer=root/'MBR-FAT32.img'
            header=bytearray(512)
            header[510:]=b'\x55\xaa'
            header[450]=0x0c
            struct.pack_into('<II',header,454,2048,path.stat().st_size//512)
            with outer.open('xb') as dest, path.open('rb') as src:
                dest.write(header)
                dest.seek(1<<20)
                shutil.copyfileobj(src,dest)
            path=outer
        verify(path,targets,out)
    from FATtools import Volume
    path=root/'exFAT.img'
    with path.open('xb') as f:f.truncate(64<<20)
    run('mkfs.exfat',path)
    disk=Volume.vopen(str(path),'r+b')
    folder=disk.mkdir('Dokumenty polskie')
    name='Książka nad morzem.txt'
    data=('Początek nowego rozdziału. '*150).encode()
    file=folder.create(name)
    file.write(data)
    file.close()
    folder.flush()
    Volume.vclose(disk)
    assert not rescue.scan(path,only_deleted=True)
    disk=Volume.vopen(str(path),'r+b')
    folder=disk.opendir('Dokumenty polskie')
    folder.erase(name)
    folder.flush()
    Volume.vclose(disk)
    verify(path,{name:data},out)


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as a,tempfile.TemporaryDirectory(dir='/tmp') as b:
        assert os.stat(a).st_dev!=os.stat(b).st_dev
        main(Path(a),Path(b))
