"""Estimate a connected background. Work on small maps, keep the full colour image."""
from pathlib import Path
from functools import lru_cache
import hashlib
from threading import RLock
import numpy as np
from PIL import Image

MODEL = ('https://github.com/danielgatis/rembg/releases/download/v0.0.0/u2netp.onnx',
         4574861, '309c8469258dda742793dce0ebea8e6dd393174f89934733ecc8b14c76f4ddd8')
_LOCK = RLock()


def cv():
    import cv2
    from .speech import THREADS
    cv2.setNumThreads(max(1, min(4, THREADS)))
    return cv2


def model_path():
    from .speech import ROOT
    return ROOT.parent / 'photo' / 'u2netp.onnx'


def available():
    path = model_path()
    return path.is_file() and not path.is_symlink() and path.stat().st_size == MODEL[1]


@lru_cache(maxsize=1)
def _load(path, stamp):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != MODEL[2]:
        raise ValueError('Pakiet wycinania jest uszkodzony. Pobierz go ponownie.')
    return cv().dnn.readNetFromONNX(np.frombuffer(data, np.uint8))


def neural(rgb):
    c = cv()
    path = model_path()
    a = c.resize(rgb, (320, 320), interpolation=c.INTER_AREA).astype('f')
    a /= max(1, a.max())
    a -= [.485, .456, .406]
    a /= [.229, .224, .225]
    with _LOCK:
        net = _load(path, path.stat().st_mtime_ns)
        net.setInput(a.transpose(2, 0, 1)[None])
        raw = net.forward(net.getUnconnectedOutLayersNames()[0])[0, 0]
    if not np.isfinite(raw).all() or np.ptp(raw) < .15:
        return None
    return c.resize((raw-raw.min())/np.ptp(raw), (rgb.shape[1], rgb.shape[0]), interpolation=c.INTER_LINEAR)


def refine(rgb, alpha, r):
    # Edge-aware guided filter using a single luminance plane.
    c = cv()
    k = (2*r+1, 2*r+1)
    def mean(a):
        return c.boxFilter(a, -1, k)
    y = c.cvtColor(rgb, c.COLOR_RGB2GRAY).astype('f') / 255
    m, p = mean(y), mean(alpha)
    slope = (mean(y*alpha)-m*p)/(mean(y*y)-m*m+.0014)
    return np.clip(mean(slope)*y+mean(p-slope*m), 0, 1)


def connected(near):
    c = cv()
    # Pad the entire perimeter, so every edge is a seed, including separated corners.
    area = np.pad(near.astype(np.uint8), 1, constant_values=1)
    c.floodFill(area, None, (0,0), 2, flags=4)
    return area[1:-1,1:-1] == 2


def trim(im, tolerance, mode, seed, fallback):
    if min(im.size)<4:
        raise ValueError('Zdjęcie jest za małe.')
    if seed or mode=='color':
        return fallback(im, tolerance, mode, seed), None
    if mode=='auto' and im.mode=='RGBA':
        a=im.getchannel('A')
        if a.getextrema()[0]==0 and a.getbbox() and a.histogram()[0]>.025*im.width*im.height:
            return Image.new('L',im.size,255), None
    c=cv()
    small=im
    if max(im.size)>1900:
        scale=1900/max(im.size)
        small=im.resize(tuple(max(1,round(n*scale)) for n in im.size),Image.Resampling.LANCZOS)
    rgb=np.asarray(small.convert('RGB'))
    h,w=rgb.shape[:2]
    band=max(1,min(6,min(w,h)//180))
    rim=np.concatenate([rgb[:band].reshape(-1,3),rgb[-band:].reshape(-1,3),
                        rgb[:,:band].reshape(-1,3),rgb[:,-band:].reshape(-1,3)])
    # A corner can be part of the subject. Vote over the whole perimeter.
    v=rim.astype(np.int32)//12
    bins=(v[:,0]*22+v[:,1])*22+v[:,2]
    group=bins==np.bincount(bins).argmax()
    base=np.median(rim[group],axis=0)
    distance=np.max(np.abs(rim-base),axis=1)
    same=distance<=18
    # A textured wall can have a dominant colour without being flat.
    # Treat real tonal variation as evidence for semantic segmentation.
    solid=same.mean()>=.58 and (np.percentile(distance[same],94)<10 or same.mean()>.98)
    if mode=='detail' or (not solid and mode=='auto' and available()):
        if not available():
            raise ValueError('Brak lokalnego modelu. Użyj wycinania od brzegu lub przywróć pełny pakiet Wallfice.')
        alpha=neural(rgb)
        if alpha is not None and .005 < (alpha>.5).mean() < .975:
            improved=refine(rgb,alpha,max(2,min(10,min(h,w)//115)))
            # Suppress the low-confidence haze without thresholding hair.
            improved=refine(rgb,improved,max(2,min(6,min(h,w)//145)))
            result=Image.fromarray(np.uint8(np.clip((improved-.044)*281,0,255)))
            return result.resize(im.size,Image.Resampling.LANCZOS),None
        if mode=='detail':
            raise ValueError('Nie rozpoznano obiektu. Wybierz pędzel lub wskaż kolor tła.')
    if not solid:
        return fallback(im,tolerance,mode,seed), None
    base=np.uint8(np.median(rim[same],axis=0))
    ref=c.cvtColor(base.reshape(1,1,3),c.COLOR_RGB2LAB)[0,0]
    lab=c.cvtColor(rgb,c.COLOR_RGB2LAB)
    delta=c.absdiff(lab,tuple(map(int,ref))).astype('f')
    dist=np.sqrt(delta[:,:,0]**2+.98*(delta[:,:,1]**2+delta[:,:,2]**2))
    dev=np.max(np.abs(rim[same].astype('f')-base),axis=1)
    floor=float(np.clip(np.percentile(dev,94)*1.3+1.4,1.4,18))
    cutoff=min(45,max(1.0,floor*max(3,min(150,tolerance))/32))
    close=dist<=cutoff
    eligible=connected(close)
    if not eligible.any() or eligible.all():
        raise ValueError('Nie widać odrębnego obiektu. Wskaż kolor lub użyj pędzla.')
    # Preserve enclosed white print and black details. Only unmix the thin
    # edge connected to the outside, never erase equal colours inside.
    if mode=='auto' and floor<2 and small.getcolors(128) is not None:
        # In a flat logo the centre of a ring can also be transparent. Keep
        # fine lettering and retain an explicit edge-only mode for products.
        count,labels,stats,_=c.connectedComponentsWithStats((close & ~eligible).astype('uint8'))
        holes=stats[:,c.CC_STAT_AREA]>=max(32,w*h*.018)
        holes[0]=False
        eligible |= holes[labels]
    alpha=np.ones((h,w),np.float32)
    alpha[eligible]=0
    kernel=np.ones((3,3),np.uint8)
    ring=(c.dilate(eligible.astype('uint8'),kernel,iterations=2)>0)&~eligible
    if ring.any():
        # Lab is useful for grouping colours, but it is nonlinear in opacity.
        # Estimate coverage in the same colour space used for compositing.
        delta_rgb=c.absdiff(rgb,tuple(map(int,base)))
        signal=c.max(c.max(delta_rgb[:,:,0],delta_rgb[:,:,1]),delta_rgb[:,:,2])
        local=c.dilate(signal,kernel,iterations=3)
        # For a single ink colour, use the same foreground reference for
        # fine lettering and the body of the logo. A local maximum alone
        # makes one-pixel strokes opaque. Reject mixed palettes and photos.
        if floor<2 and mode=='auto':
            stride=max(1,int((h*w/50000)**.5))
            sample=rgb[::stride,::stride].astype('f')-base
            level=signal[::stride,::stride]
            top=float(level.max())
            if top>18:
                ink=sample[level>=top-1]
                points=sample[level>4]
                if len(ink)>max(12,.15*len(points)):
                    vector=np.median(ink,axis=0)
                    coef=np.sum(points*vector,axis=1)/max(1,float(vector@vector))
                    error=np.abs(points-coef[:,None]*vector)
                    if np.percentile(error,99.5)<2 and np.min(coef)>=0:
                        local.fill(round(top))
        offset=max(0.,floor-1.4)*.5
        observed=signal[ring].astype('f')
        peak=local[ring].astype('f')
        f=np.clip((observed-offset)/np.maximum(1,peak-offset),0,1)
        alpha[ring]=np.where(peak<floor*1.4,0,f)
    if floor>4:
        alpha=refine(rgb,alpha,2)
        alpha[eligible & (dist<cutoff*.7)]=0
    mask=Image.fromarray(np.uint8(np.clip(alpha*255+.5,0,255)))
    if mask.size!=im.size:
        mask=mask.resize(im.size,Image.Resampling.LANCZOS)
    if not mask.getbbox():
        raise ValueError('Nie rozpoznano obiektu na zdjęciu.')
    return mask,base


def unmix(im, mask, background):
    if background is None:return im
    result=im.copy()
    # Limit temporary float buffers even for photos from a 50 MP camera.
    for y in range(0,im.height,256):
        box=(0,y,im.width,min(im.height,y+256))
        alpha=np.asarray(mask.crop(box))
        edge=(alpha>0)&(alpha<254)
        if not edge.any():continue
        tile=np.array(im.crop(box))
        a=np.maximum(.06,alpha[edge,None].astype('f')/255)
        tile[edge,:3]=np.clip((tile[edge,:3]-(1-a)*background)/a+.5,0,255)
        result.paste(Image.fromarray(tile),(0,y))
    return result
