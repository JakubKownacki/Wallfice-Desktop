"""Small editable PowerPoint illustrations. No downloaded photos or inferred statistics."""
import math,re
from .intent import clean

TOPICS={
    'plants':'ziol|roslin|ogrod|balkon|kwiat|upraw|sadz|nasion|lasu|drzew|przyrod|gleb|ekolog',
    'water':'ocean|morze|morzach|wod|rzek|jezior|deszcz|pogod|klimat|powodz',
    'power':'energ|elektr|prad|solarn|fotowolta|wiatrak|turbina',
    'science':'atom|fizyk|chem|naukow|nauka|laborator|czastecz|badani|eksperyment',
    'health':'zdrow|medyc|serc|organizm|odporn|szpital|lekar|leczen|sen |snu|stres',
    'books':'ksiazk|literat|lektur|wiersz|poez|poet|mickiewicz|pisarz|jezyk|powiesc|czyta|naucz|szkol|edukac',
    'history':'histor|starozyt|sredniowie|wojn|rzym|rewoluc|dziedzictw|wladc|zabyt|panstw|demokr|prawa',
    'tech':'komputer|sztuczn|inteligenc|program|robot|sieci|internet|technolog|informat|algorytm|cyfrow|cyber|aplikac|danych|procesor',
    'business':'biznes|finans|sprzedaz|marketing|przedsiebior|firm|rynk|ekonom|inwest|pieniad|budzet|koszt',
    'city':'miast|budyn|architekt|mieszk|transport|urban|domu|budow|zabudow',
    'travel':'podroz|turyst|krajobraz|gory|gorach|szlak|geograf|wyciecz|wulkan|kontynent',
    'sport':'sport|mecz|pilk|trening|kondyc|biegan|biegac|olimp|lekkoatlet',
    'art':'sztuk|malar|fotograf|obraz|kultur|grafik|projektow|film|muzyk|kompozy',
    'food':'kuchni|zywien|dieta|jedzeni|gotowa|owoc|warzyw|zywnos|posilek',
    'people':'rodzin|przyjaz|ludzi|zespol|spolecz|relacj|komunikac|czlowiek|psycholog|emocj',
    'time':'czas|planow|harmonogram|termin|kolejnosc|etap|proces|organizac',
}
def subject(text):
    value=clean(text)
    return next((k for k,p in TOPICS.items() if re.search(r'\b(?:'+p+')',value)),None)

def choose(model,brief,cards,stop,msg):
    if stop.is_set():raise InterruptedError()
    default=subject(brief) or subject(cards[0][0])
    result=[subject(t) or default or subject(a) for t,a,_ in cards]
    if not all(result):
        msg('Dobieram ilustracje do treści…')
        keys=[str(i) for i,v in enumerate(result) if not v]
        schema={'type':'object','required':keys,'additionalProperties':False,
                'properties':{k:{'type':'string','enum':list(TOPICS)+['abstract']} for k in keys}}
        try:
            ans=model.ask('Dobierz najtrafniejszy motyw graficzny do każdego nagłówka. Gdy nie pasuje żaden, wybierz abstract.',
                {k:cards[int(k)][0] for k in keys},schema,120+25*len(keys))
        except ValueError:ans={}
        for k in keys:
            if ans.get(k) in TOPICS:result[int(k)]=ans[k]
    return result

def paint(shape,x,kind,i,a,b,ink,bg,dark):
    from pptx.enum.shapes import MSO_SHAPE as S
    def disc(dx,dy,r,c):
        return shape(x+dx-r,268+dy-r,r*2,r*2,c)
    def bar(dx,dy,w,h,c,angle=0):
        obj=shape(x+dx-w/2,268+dy-h/2,w,h,c,S.RECTANGLE)
        if angle:obj.rotation=angle
        return obj
    def line(x1,y1,x2,y2,c,t=5):
        bar((x1+x2)/2,(y1+y2)/2,math.hypot(x2-x1,y2-y1),t,c,math.degrees(math.atan2(y2-y1,x2-x1))%360)
    def oval(dx,dy,w,h,c,angle=0):
        obj=shape(x+dx-w/2,268+dy-h/2,w,h,c)
        if angle:obj.rotation=angle
    base='214741' if bg=='112F2C' else ('152B45' if dark else 'DFE8E9')
    cream='FFF3D2'
    disc(0,0,157,base)
    disc(117,-117,11,a)
    disc(-124,103,7,b)
    if kind=='plants':
        a,b='83D999','209475'
        if i%3==2:
            for j in range(5):
                bar(-84+j*42,44-j*10,6,84+j*20,b)
                oval(-72+j*42,-j*20,42,19,a if j%2 else b,325)
                oval(-96+j*42,18-j*20,36,16,b,35)
            bar(0,89,222,10,ink)
        else:
            bar(0,-14,8,186,b)
            for k in range(4):
                z=1 if k%2 else -1
                oval(z*34,10-k*34,84,38,b if k%2 else a,32 if z<0 else 328)
            if i%3:
                for j in range(6):
                    ang=j*math.pi/3
                    disc(26*math.cos(ang),-101+26*math.sin(ang),16,'FF9469')
                disc(0,-101,17,'FFDB70')
            bar(0,78,100,72,'D16D4A');bar(0,44,124,20,'FFAE79')
    elif kind=='water':
        disc(40,-53,51,'FFBF67')
        for k in range(3):
            for j in range(8):
                disc(-98+28*j,19+29*k+10*math.sin(j+i),20,('388EDB','63D5CE','1B5999')[k])
    elif kind=='power':
        for dx,dy,r in ((-55,9,65),(66,-16,48)):
            bar(dx,dy+55,8,110,ink)
            for j in range(3):
                angle=2*math.pi*j/3+i*.3
                line(dx,dy,dx+r*math.cos(angle),dy+r*math.sin(angle),a if dark else b,11)
            disc(dx,dy,10,b)
        bar(0,105,182,7,b)
    elif kind=='science':
        for k in range(3):
            shape(x-128,228,256,80,ink,outline=True).rotation=60*k
            ang=(k+i)*math.pi/3
            disc(122*math.cos(ang),122*math.sin(ang),11,a if k%2 else b)
        disc(0,0,29,'FF8657')
    elif kind=='health':
        bar(0,0,76,195,'EA6565');bar(0,0,195,76,'EA6565')
        pts=[(-110,0),(-40,0),(-21,-37),(5,47),(29,-19),(47,0),(110,0)]
        for p,q in zip(pts,pts[1:]):line(*p,*q,cream,6)
    elif kind=='books':
        if i%3==2:
            bar(-16,0,148,193,cream)
            for j in range(7):bar(-22,-59+j*18,83 if j<6 else 53,4,'55786F')
            bar(69,-5,19,183,a,32)
            bar(118,-83,19,17,b,32)
            line(21,70,12,86,ink,6)
        elif i%3==1:
            for j in range(5):
                bar(0,82-j*41,190-j*9,35,(a,b,ink)[j%3])
                bar(8,82-j*41,151-j*9,20,cream)
        else:
            bar(0,7,246,165,b)
            for z in (-1,1):
                bar(z*56,-5,105,152,cream)
                for j in range(6):bar(z*56,-46+j*17,56 if j==5 else 72,4,'6A778B')
            bar(66,-64,14,57,'EC705C')
    elif kind=='history':
        for j in range(4):
            dx=-81+j*54
            bar(dx,9,26,125,ink);bar(dx,-51,38,12,b);bar(dx,74,38,12,b)
        bar(0,93,245,17,ink);bar(0,-68,238,13,ink)
        for k in range(8):bar(0,-76-k*8,222-27*k,8,a if dark else b)
    elif kind=='tech':
        for j in range(5):
            for z in (-1,1):
                bar(z*88,34*j-68,44,7,ink);bar(34*j-68,z*88,7,44,ink)
        bar(0,0,157,157,b);bar(0,0,117,117,bg)
        for j in range(3):
            for k in range(3):bar(34*j-34,34*k-34,23,23,a if (j+k+i)%3 else b)
    elif kind=='business':
        for k in range(4):
            dx=-74+k*45
            for j in range(3+(k+i)%4*2):
                oval(dx,76-j*16,54,23,'C58124');oval(dx,70-j*16,54,23,'FFCE6D')
    elif kind=='city':
        for j,h in enumerate([125,167,206,140]):
            dx=-84+j*56
            bar(dx,90-h/2,51,h,b if j%2 else '476988')
            for k in range(h//32):
                for z in (-10,10):bar(dx+z,64-k*30,11,15,cream if (j+k+i)%3 else a)
        bar(0,91,238,8,ink)
    elif kind=='travel':
        disc(55,-64,42,'FFBC63')
        for dx,dy,c in [(-40,-83,b),(44,-40,'289B83')]:
            for j in range(21):bar(dx,dy+j*8,8+8*j,9,cream if j<5 else c)
    elif kind=='sport':
        disc(0,0,106,'F18B4D')
        bar(0,0,212,7,bg,i*20);bar(0,0,7,212,bg,i*20)
        shape(x-48,162,96,212,bg,outline=True).rotation=i*20
    elif kind=='art':
        for j in range(12):
            ang=j*math.pi/6
            oval(math.cos(ang)*74,math.sin(ang)*74,100,32,('ED7263','F9C456',a,b)[(j+i)%4],j*30)
        disc(0,0,39,ink);disc(0,0,21,bg)
    elif kind=='food':
        disc(0,0,119,ink);disc(0,0,103,bg)
        for j in range(6):
            ang=j*math.pi/3
            disc(math.cos(ang)*59,math.sin(ang)*59,30,('F37D60','ECB242','54BE89')[(j+i)%3])
        disc(0,0,30,cream)
    elif kind=='people':
        for dx,dy,col in [(-75,-18,b),(75,-18,b),(0,9,a)]:
            disc(dx,dy-40,33,col);oval(dx,dy+50,104,89,col)
    elif kind=='time':
        disc(0,0,114,ink);disc(0,0,100,bg)
        line(0,0,0,-68,ink,8);line(0,0,57,38,b,10);disc(0,0,11,a)
    else:
        for j in range(7):
            ang=(j+i)*math.pi*2/7
            dx,dy=106*math.cos(ang),106*math.sin(ang)
            line(0,0,dx,dy,ink,3);disc(dx,dy,16+j%3*4,a if j%2 else b)
        disc(0,0,40,b);disc(0,0,16,a)
