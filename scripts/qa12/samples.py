"""Generate two deterministic offline test reels with synthetic narration."""
from pathlib import Path
import math
import subprocess
import wave
import numpy as np
from PIL import Image,ImageDraw,ImageFont
HERE=Path(__file__).parent
TARGET=HERE.parents[1]/'examples'/'Napisy'
TARGET.mkdir(exist_ok=True,parents=True)
for lang,stem in (('PL','polski'),('EN','english')):
    wav=HERE/(stem+'.wav')
    with wave.open(str(wav)) as f:
        rate=f.getframerate()
        data=np.frombuffer(f.readframes(f.getnframes()),dtype='<i2').astype(float)/32768
    width,height=960,540
    y,x=np.ogrid[0:height,0:width]
    a=np.exp(-((x-720)**2+(y-165)**2)/(255**2))
    b=np.exp(-((x-65)**2+(y-90)**2)/(450**2))
    image=Image.fromarray(np.stack((14+9*a+10*b,33+57*a+21*b,59+57*a+15*b),axis=2).astype('uint8'))
    accent='#68e4c4' if lang=='PL' else '#ffcf7e'
    draw=ImageDraw.Draw(image)
    def face(size,heavy=False):
        return ImageFont.truetype('DejaVuSans'+('-Bold' if heavy else '')+'.ttf',size)
    draw.text((68,61),'WALLFICE    /    STUDIO',font=face(18,True),fill=accent)
    draw.text((63,156),'Próba głosu' if lang=='PL' else 'Sound check',font=face(60,True),fill='white')
    draw.text((68,246),'Język polski' if lang=='PL' else 'English',font=face(31),fill='#b7d5e0')
    draw.rounded_rectangle((812,57,883,97),20,outline=accent,width=2)
    draw.text((847,77),lang,anchor='mm',font=face(20,True),fill=accent)
    for r in (90,104,121):draw.ellipse((722-r,230-r,722+r,230+r),outline='#316174',width=2)
    args=['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','960x540','-r','24','-i','-',
        '-i',str(wav),'-pix_fmt','yuv420p','-c:v','libx264','-preset','veryfast','-crf','20','-c:a','aac',
        '-b:a','112k','-movflags','+faststart',str(TARGET/(stem+'.mp4'))]
    with subprocess.Popen(args,stdin=subprocess.PIPE) as proc:
        for i in range(math.ceil(len(data)/rate*24)):
            t=i/24
            frame=image.copy()
            pen=ImageDraw.Draw(frame)
            for k in range(-9,10):
                mid=int(rate*(t+k*.022))
                samples=data[max(0,mid-220):max(0,mid+220)]
                amp=math.sqrt(np.mean(samples**2)) if len(samples) else 0
                half=round((5+min(1,amp*6)*70)*(1-abs(k)/14))
                u=722+8*k
                pen.rounded_rectangle((u-2,230-half,u+2,230+half),2,fill=accent)
            pen.line((68,370,892,370),fill='#376073',width=3)
            pen.line((68,370,68+int(824*t*rate/len(data)),370),fill=accent,width=3)
            proc.stdin.write(frame.tobytes())
        proc.stdin.close()
        if proc.wait():raise RuntimeError('ffmpeg')
