"""Offline RAW development, tonal adjustments and panorama assembly."""
from PIL import Image, ImageOps, ImageEnhance, ImageFilter

RAW = {'.nef', '.cr2', '.raf'}


def develop(path):
    try:
        import rawpy
    except ImportError as exc:
        raise ValueError('Brak modułu rawpy do wywołania RAW.') from exc
    try:
        with rawpy.imread(str(path)) as raw:
            if raw.sizes.width * raw.sizes.height > 55_000_000:
                raise ValueError('Zdjęcie przekracza 55 megapikseli.')
            pixels = raw.postprocess(use_camera_wb=True, output_color=rawpy.ColorSpace.sRGB,
                                     highlight_mode=rawpy.HighlightMode.ReconstructDefault)
            return Image.fromarray(pixels).convert('RGBA')
    except rawpy.LibRawError as exc:
        raise ValueError('Nie można odczytać RAW. Sprawdź plik i model aparatu.') from exc


def grain_sigma(rgb):
    """Estimate noise in native-scale tiles. Resizing first hides fine grain."""
    import numpy as np
    w, h = rgb.size
    if min(w,h)<4:
        return 0.
    estimates = []
    for fx,fy in ((.15,.2),(.85,.2),(.5,.5),(.15,.8),(.85,.8)):
        x, y = round(max(0,w-112)*fx), round(max(0,h-112)*fy)
        tile = np.asarray(rgb.crop((x,y,min(w,x+112),min(h,y+112))))
        height,width = (v//2*2 for v in tile.shape[:2])
        pixels = tile[:height,:width].astype('f')
        # Diagonal Haar detail cancels constant gradients. Median resists edges.
        d = pixels[::2] - pixels[1::2]
        detail = np.abs(d[:,::2]-d[:,1::2])
        estimates.append(float(np.median(detail))/1.349)
        if w<=112 and h<=112:
            break
    return float(np.percentile(estimates,40))


def reduce_grain(rgb, amount, sigma=None, *, cancel=None):
    """Local variance filtering with a bounded working set and overlapping tiles."""
    from .cutout import cv
    import numpy as np
    c = cv()
    if sigma is None:
        sigma = grain_sigma(rgb)
    result = rgb.copy()
    strength = float(np.clip(amount/.55,0,1))
    for y in range(0,rgb.height,192):
        if cancel and cancel():
            raise InterruptedError("Anulowano odszumianie.")
        a,b = max(0,y-4), min(rgb.height,y+196)
        tile = np.asarray(rgb.crop((0,a,rgb.width,b)))
        if sigma<3:
            # Remove isolated impulses only. Protect legible edges of clean images.
            median = c.medianBlur(tile,3)
            gray = c.cvtColor(tile,c.COLOR_RGB2GRAY)
            neighbors = (np.ones((3,3),np.uint8))
            neighbors[1,1] = 0
            extreme = (c.subtract(gray,c.dilate(gray,neighbors))>42)|(c.subtract(c.erode(gray,neighbors),gray)>42)
            mixed = tile.copy()
            mixed[extreme] = c.addWeighted(tile,1-strength,median,strength,0)[extreme]
        else:
            src = tile.astype('f')
            mean = c.blur(src,(5,5))
            variance = np.maximum(1,c.blur(src*src,(5,5))-mean*mean)
            weight = np.minimum(1,1.08*min(sigma,55)**2 / variance)
            filtered = src + (mean-src)*weight
            # At edges average only pixels close in colour.
            edge = c.bilateralFilter(tile,5,3.8*sigma,1.6)
            mix = (.24+.6*(1-weight))
            filtered += mix*(edge-filtered)
            mixed = np.clip(src + strength*(filtered-src)+.5,0,255).astype('uint8')
        result.paste(Image.fromarray(mixed[y-a:y-a+192]),(0,y))
    return result


def auto_photo(rgb, *, cancel=None):
    from .cutout import cv
    import numpy as np
    c = cv()
    scale = min(1, 520/max(rgb.size))
    sample = np.asarray(rgb.resize(tuple(max(1,round(n*scale)) for n in rgb.size)))
    y = c.cvtColor(sample, c.COLOR_RGB2GRAY)
    lo, mid, hi = np.percentile(y, [1,50,99])
    if hi-lo < 9:
        return rgb
    grain = grain_sigma(rgb)
    lap = np.abs(c.Laplacian(y,c.CV_32F))
    if grain > 4:
        rgb = reduce_grain(rgb, min(.55, (grain+1)/26),grain,cancel=cancel)
    # Restrict white balance to near-neutral midtones, retain deliberate casts.
    neutral = (np.ptp(sample,axis=2)<19)&(y>65)&(y<215)
    gains = np.ones(3)
    if neutral.mean()>.08:
        means = sample[neutral].mean(axis=0)
        gains = np.clip(means.mean()/means,.96,1.04)
    gamma = np.clip(1+(mid-121)*.003, .73,1.22)
    low = min(9,lo*.42)
    high = max(239,255-(255-hi)*.48)
    lin = np.arange(256)/255
    curve = .7*lin**gamma+.3*np.clip((255*lin-low)/(high-low),0,1)
    rgb = rgb.point(np.clip((gains[:,None]*curve)*255+.5,0,255).astype('uint8').ravel().tolist())
    if np.ptp(sample,axis=2).mean() < 60:
        rgb = ImageEnhance.Color(rgb).enhance(1.05)
    if grain < 6:
        rgb = rgb.filter(ImageFilter.UnsharpMask(1, 45 if lap.mean()<20 else 22, 6))
    return rgb


def adjust(image, op, amount, *, cancel=None):
    rgb = image.convert('RGB')
    if op == 'auto_photo':
        rgb = auto_photo(rgb,cancel=cancel)
    elif op == 'negative':
        # Independent channel endpoints compensate for the film base tint.
        rgb = ImageOps.autocontrast(ImageOps.invert(rgb), cutoff=.5)
    elif op == 'denoise':
        rgb = reduce_grain(rgb,.55,cancel=cancel)
    else:
        strength = max(-100, min(100, amount)) / 100
        def curve(x):
            t = x / 255
            weight = 1-t if op == 'shadows' else t
            return round(x + 240 * strength * t * (1-t) * weight**2)
        rgb = rgb.point(curve)
    rgb.putalpha(image.getchannel('A'))
    return rgb


def panorama(paths, stop, report):
    import cv2
    import numpy as np
    from .quick import pic
    if not 2 <= len(paths) <= 10:
        raise ValueError('Wybierz od 2 do 10 nakładających się ujęć.')
    frames = []
    for path in paths:
        if stop():
            raise InterruptedError
        report('Wczytuję ' + path.name)
        image = pic(path)
        image.thumbnail((2200, 2200), Image.Resampling.LANCZOS)
        frames.append(cv2.cvtColor(np.asarray(image), cv2.COLOR_RGBA2BGR))
    report('Łączę ujęcia…')
    stitcher = cv2.Stitcher_create(cv2.Stitcher_PANORAMA)
    stitcher.setWaveCorrection(True)
    status, result = stitcher.stitch(frames)
    if stop():
        raise InterruptedError
    if status != cv2.Stitcher_OK or len(stitcher.component()) != len(paths):
        raise ValueError('Nie udało się połączyć wszystkich zdjęć. Wybierz ujęcia ze wspólnym fragmentem ok. 1/3 kadru.')
    if hasattr(stitcher,'resultMask'):
        mask = stitcher.resultMask()
        if hasattr(mask,'get'):
            mask = mask.get()
        if mask is not None and mask.shape[:2]==result.shape[:2]:
            # Remove blank margins using the stitcher's coverage, never pixel colour.
            h,w = result.shape[:2]
            x,y,r,b = 0,0,w,h
            for _ in range((h+w)//4):
                edges = [mask[y,x:r],mask[b-1,x:r],mask[y:b,x],mask[y:b,r-1]]
                gaps = [1-np.count_nonzero(e)/len(e) for e in edges]
                if max(gaps)==0:
                    result = result[y:b,x:r]
                    break
                edge = int(np.argmax(gaps))
                y += edge==0
                b -= edge==1
                x += edge==2
                r -= edge==3
                if (b-y)*(r-x)<.8*h*w:
                    break
    return Image.fromarray(cv2.cvtColor(result, cv2.COLOR_BGR2RGB))
