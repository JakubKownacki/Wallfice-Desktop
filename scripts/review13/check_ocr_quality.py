"""Controlled OCR comparison. Requires the packaged models, DejaVu Sans and Liberation Serif."""
from pathlib import Path
from PIL import Image,ImageFont,ImageDraw
from wallfice.readers import ocr_worker as ow
from tesserocr import PyTessBaseAPI,OEM,PSM
from time import perf_counter as clock
def lev(a,b):
 v=list(range(len(b)+1))
 for i,x in enumerate(a,1):
  u=[i]
  for j,y in enumerate(b,1):u.append(min(u[-1]+1,v[j]+1,v[j-1]+(x!=y)))
  v=u
 return v[-1]
lines=['Zawiercie, 9 grudnia 2026 r.','Termin dostawy 26.02.2027','Suma netto 1 257,77 PLN','NIP 123-456-78-90','Montaż i obsługa sprzętu','ul. Wąska 6, 42-700 Lubliniec','Płatność kartą 429,90 zł','Pokój nr 315, trzecie piętro','Numer dokumentu A/331/12','Hello and welcome back.','Deadline for delivery 24 May','Dziękujemy za współpracę!']
samples=[]
for font in [str(Path(ow.__file__).resolve().parents[1]/'resources'/'DMSans_400Regular.ttf'),'DejaVuSans.ttf','LiberationSerif-Regular.ttf']:
 for size in (11,13,17,22):
  f=ImageFont.truetype(font,size)
  for line in lines:
   im=Image.new('L',(round(f.getlength(line)+size),size*2),243)
   ImageDraw.Draw(im).text((size//2,size//4),line,55,font=f)
   samples.append((line,im.convert('RGB')))
with PyTessBaseAPI(path=str(ow.MODELS),lang="pol+eng",oem=OEM.LSTM_ONLY,psm=PSM.AUTO) as api:
 for scale in (1,2.5):
  errs=[];start=clock()
  for a,im in samples:
   img=ow.for_recognition(im) if scale>1 else im
   api.SetPageSegMode(PSM.SINGLE_LINE if scale>1 and img.width>6*img.height and img.height<160 else PSM.AUTO)
   api.SetImage(img);api.SetSourceResolution(300)
   b=' '.join(api.GetUTF8Text().split())
   if not b and scale>1:
    api.SetPageSegMode(PSM.SPARSE_TEXT);api.SetImage(img);api.SetSourceResolution(300)
    b=' '.join(api.GetUTF8Text().split())
   api.Clear()
   errs.append(lev(a,b))
  print('scale, errors, chars, by font, elapsed seconds:',scale,sum(errs),sum(len(a) for a,_ in samples),[sum(errs[i:i+48]) for i in range(0,len(samples),48)],round(clock()-start,2),flush=True)
