"""Geometria w pikselach oryginału. Prowadnice istnieją tylko w widoku."""
from dataclasses import dataclass
from PIL import Image,ImageEnhance,ImageStat,ImageFilter
from .quick import white, encode

@dataclass
class Crop:
    im: Image.Image
    w:int=700
    h:int=900
    zoom:float=1.
    x:float=None
    y:float=None
    light:int=100

    def __post_init__(self):
        self.im=white(self.im)
        self.im.info.clear()
        self.x,self.y=self.im.width/2,self.im.height/2

    def rect(self):
        scale=min(self.im.width/self.w,self.im.height/self.h)/self.zoom
        w,h=self.w*scale,self.h*scale
        self.x=min(max(self.x,w/2),self.im.width-w/2)
        self.y=min(max(self.y,h/2),self.im.height-h/2)
        return self.x-w/2,self.y-h/2,w,h

    def frame(self,top,bottom):
        x,y=top;u,v=bottom
        if v-y<max(10,self.im.height*.03):raise ValueError("Najpierw wskaż czubek głowy, poniżej środek brody.")
        self.x=(x+u)/2;self.y=y+(v-y)*.54
        self.zoom=max(1.,min(8.,min(self.im.width*self.h/self.w,self.im.height)*.75/(v-y)))
        l,t,w,h=self.rect()
        pct=(v-y)/h*100
        return f"Głowa zajmuje ok. {pct:.0f}% wysokości. "+("Sprawdź przechylenie głowy. " if abs(x-u)>(v-y)*.12 else "")+("Sprawdź kadr." if 70<=pct<=80 and y>t and v<t+h else "Zmień odległość od aparatu i powtórz ujęcie.")

    def render(self,size=None):
        x,y,w,h=self.rect()
        box=(max(0,x),max(0,y),min(x+w,self.im.width),min(y+h,self.im.height))
        pic=self.im.resize(size or (self.w,self.h),Image.Resampling.LANCZOS,box=box)
        return ImageEnhance.Brightness(pic).enhance(self.light/100) if self.light!=100 else pic

    def inspect(self):
        pic=self.render((240,308)).convert('L')
        face=pic.crop((60,65,180,232));val=ImageStat.Stat(face).mean[0]
        left,right=[ImageStat.Stat(face.crop((x,0,x+60,167))).mean[0] for x in (0,60)]
        warnings=[]
        if ImageStat.Stat(face.filter(ImageFilter.FIND_EDGES).crop((3,3,117,164))).stddev[0]<10:
            warnings.append("Możliwe rozmycie. Ustaw ostrość na oczach.")
        if abs(left-right)>35:warnings.append("Nierówne światło. Stań przodem do okna.")
        if sum(face.histogram()[250:])>face.width*face.height*.03:warnings.append("Sprawdź odblaski na twarzy i okularach.")
        if val<74:warnings.append("Za ciemno. Doświetl twarz.")
        if any(ImageStat.Stat(pic.crop((x,0,x+28,110))).mean[0]<155 for x in (0,212)):
            warnings.append("Sprawdź jasność tła.")
        return max(90,min(110,round(100*143/max(1,val)))),warnings

    def jpg(self,official=True,limit=2500000):
        _,_,w,h=self.rect()
        if official and (w<492-.01 or h<633-.01 or (self.w,self.h)!=(700,900)):
            raise ValueError("Kadr jest zbyt mały. Zmniejsz zbliżenie lub użyj większego zdjęcia. Minimum 492 × 633 px.")
        im=self.render()
        for quality in (97,94,90,85,80,74,67,60):
            data=encode(im,'JPEG',quality=quality,optimize=True)
            if len(data)<=min(2500000 if official else 20000000,limit):return data
        raise ValueError("Nie udało się uzyskać limitu bez dużej utraty jakości.")

    def sheet(self):
        return photo_pdf([self.jpg()],100,150,[(x,y,35,45) for x in (12,53) for y in (5.5,52.5,99.5)])

def photo_pdf(jpegs,width,height,layout=None):
    """Jeden obiekt obrazu na stronę. Jednostki layoutu to mm od dołu."""
    from io import BytesIO
    from pypdf import PdfWriter
    from pypdf.generic import (NameObject as Name,NumberObject as Num,DictionaryObject as Dict,
                                 DecodedStreamObject as Stream)
    writer=PdfWriter();writer.metadata={};factor=72/25.4
    for data in jpegs:
        with Image.open(BytesIO(data),formats=['JPEG']) as pic:w,h=pic.size
        page=writer.add_blank_page(width*factor,height*factor)
        image=Stream();image.set_data(data)
        image.update({Name('/Type'):Name('/XObject'),Name('/Subtype'):Name('/Image'),
                      Name('/Width'):Num(w),Name('/Height'):Num(h),Name('/Filter'):Name('/DCTDecode'),
                      Name('/ColorSpace'):Name('/DeviceRGB'),Name('/BitsPerComponent'):Num(8)})
        page[Name('/Resources')]=Dict({Name('/XObject'):Dict({Name('/Pic'):writer._add_object(image)})})
        scale=min((width-12)/w,(height-12)/h)
        boxes=layout or [((width-w*scale)/2,(height-h*scale)/2,w*scale,h*scale)]
        body=Stream();body.set_data(''.join(f'q {a*factor:.6f} 0 0 {b*factor:.6f} {x*factor:.6f} {y*factor:.6f} cm /Pic Do Q\n' for x,y,a,b in boxes).encode())
        page[Name('/Contents')]=writer._add_object(body)
    if not len(writer.pages):raise ValueError('Wybierz zdjęcia.')
    out=BytesIO();writer.write(out);return out.getvalue()

