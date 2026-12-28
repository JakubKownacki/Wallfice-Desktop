from pathlib import Path
import zipfile,hashlib,sys
changes=["src/wallfice/office/site_art.py", "src/wallfice/office/site_brief.py", "src/wallfice/office/site_composer.py", "src/wallfice/office/webcraft.py", "src/wallfice/resources/studio/photo-00.jpg", "src/wallfice/resources/studio/photo-01.jpg", "src/wallfice/resources/studio/photo-02.jpg", "src/wallfice/resources/studio/photo-03.jpg", "src/wallfice/resources/studio/photo-04.jpg", "src/wallfice/resources/studio/photo-05.jpg", "src/wallfice/resources/studio/photo-06.jpg", "src/wallfice/resources/studio/photo-07.jpg", "src/wallfice/resources/studio/photo-08.jpg", "src/wallfice/resources/studio/photo-09.jpg", "src/wallfice/resources/studio/photo-10.jpg", "src/wallfice/resources/studio/photo-11.jpg", "src/wallfice/resources/studio/photo-12.jpg", "src/wallfice/ui/comparison.py", "src/wallfice/ui/everyday.py", "src/wallfice/ui/launchpad.py", "src/wallfice/ui/site_canvas.py", "src/wallfice/ui/site_panels.py", "src/wallfice/ui/site_studio.py", "src/wallfice/ui/tool_commands.py", "docs/Instrukcja.md"]
with zipfile.ZipFile(sys.argv[1]) as old, zipfile.ZipFile(sys.argv[2],'x') as out:
    for name in old.namelist():
        if name.removeprefix('Wallfice/') in changes:continue
        info=zipfile.ZipInfo(name,(2026,12,24,0,0,0))
        out.writestr(info,old.read(name),zipfile.ZIP_DEFLATED,6)
    for path in changes:
        info=zipfile.ZipInfo('Wallfice/'+path,(2026,12,28,3,37,52))
        out.writestr(info,Path(path).read_bytes(),zipfile.ZIP_DEFLATED,8)
with open(sys.argv[2],'rb') as f:
    print('Portable:',hashlib.file_digest(f,'sha256').hexdigest())
