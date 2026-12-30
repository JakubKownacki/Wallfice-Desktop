"""Local playback. Decoding and filtering run outside the GUI. No URL playlists."""
import ctypes as C
from pathlib import Path
import math,sys,os,queue,threading,time,shutil,tempfile,hashlib,io
from . import quick
AUDIO={'.mp3','.wav','.flac','.m4a','.aac','.ogg','.opus'}
NAMES=['Próba 1 – jasny motyw','Próba 2 – spokojny motyw','Próba 3 – wysoki motyw']
DEMO=Path(__file__).resolve().parents[1]/'resources'/'fala'
EQ={'Neutralnie':(0,0,0),'Bas':(5,0,-1),'Głos':(-4,4,0),'Wieczór':(-3,1,-2),'Pop':(3,-1,3)}
def times(n):
    n=max(0,int(n));return (str(n//3600)+':' if n>=3600 else '')+f'{n//60%60:02}:{n%60:02}'

def check_file(path):
    p=Path(path)
    if str(p).startswith(('\\\\','//')) or p.suffix.lower() not in AUDIO or p.is_symlink() or not p.is_file():
        raise ValueError('Wybierz dostępny lokalny plik audio.')
    return p.resolve()
def sources(items):
    for item in items:
        p=Path(item)
        if str(p).startswith(('\\\\','//')) or p.is_symlink():continue
        if p.is_dir():
            for base,ds,fs in os.walk(p):
                ds[:]=[d for d in sorted(ds) if not d.startswith('.') and not (Path(base)/d).is_symlink() and not getattr(Path(base)/d,'is_junction',lambda:False)()]
                for f in sorted(fs):
                    t=Path(base)/f
                    if t.suffix.lower() in AUDIO and not t.is_symlink():yield t
        elif p.suffix.lower() in ('.m3u8','.m3u'):
            if p.stat().st_size>8_000_000:raise ValueError('Playlista przekracza 8 MB.')
            for row in p.read_text('utf-8-sig',errors='replace').splitlines():
                row=row.strip()
                if not row or row.startswith(('#','//','\\\\')) or '://' in row:continue
                q=Path(row)
                q=q if q.is_absolute() else p.parent/q
                if q.suffix.lower() in AUDIO:yield q
        else:yield p
def open_local(file):
    import av
    # Limit the demuxer to audio containers. No playlists, devices or network transports.
    return av.open(file,mode='r',options={'protocol_whitelist':'','format_whitelist':'mov,mp4,m4a,3gp,3g2,mj2,mp3,flac,wav,aac,ogg'})
def info(path,cover=False):
    import av
    p=check_file(path)
    with p.open('rb') as f,open_local(f) as c:
        if not c.streams.audio:raise ValueError('Brak ścieżki audio.')
        st=c.streams.audio[0]
        if cover:
            from PIL import Image
            for v in c.streams.video:
                if v.codec_context.name not in ('mjpeg','png','webp'):continue
                for packet in c.demux(v):
                    if 0<packet.size<4000000:
                        with Image.open(io.BytesIO(bytes(packet)),formats=['PNG','JPEG','WEBP']) as im:
                            if im.width*im.height>16000000:return
                            im.thumbnail((260,260));return quick.encode(im.convert('RGB'))
                    break
            return
        tags={k.lower():str(v).strip()[:160] for k,v in {**c.metadata,**st.metadata}.items()}
        length=float(st.time_base*st.duration) if st.duration else float(c.duration or 0)/av.time_base
        artist,sep,name=p.stem.partition(' - ')
        return dict(path=str(p),title=tags.get('title') or (name if sep else p.stem),artist=tags.get('artist') or (artist if sep else 'Moje pliki'),album=tags.get('album',''),length=max(0,length))
def demos():
    return [dict(path=str(DEMO/f'{i}.wav'),title=n,artist='Wallfice',album='Dźwięki syntetyczne • demo',length=d,demo=i) for i,(n,d) in enumerate(zip(NAMES,[24,27,25]))]
def playlist(rows):
    if not rows:raise ValueError('Dodaj utwory do kolejki.')
    return ('#EXTM3U\n'+'\n'.join(str(check_file(t['path'])).replace('\n','').replace('\r','') for t in rows)+'\n').encode('utf-8')
def tape(rows,out,limit,stop=lambda:False,progress=lambda s:None):
    paths=[check_file(t['path']) for t in rows]
    if not paths:raise ValueError('Kolejka jest pusta.')
    size=sum(p.stat().st_size for p in paths)
    if size>limit or size+65536>shutil.disk_usage(out).free:raise ValueError('Za mało miejsca lub przekroczony limit muzyki.')
    dest=Path(tempfile.mkdtemp(dir=out,prefix='Fala-'));names=[]
    try:
        for i,p in enumerate(paths,1):
            if stop():raise InterruptedError('Anulowano')
            name=f'{i:03d} - '+quick.clean(p.stem)[:95]+p.suffix.lower()
            target=dest/name
            progress(f'{i} / {len(paths)}  ·  {p.name}')
            before=p.stat();sha=hashlib.sha256()
            with p.open('rb') as s,target.open('xb') as f:
                while buf:=s.read(1024*1024):
                    if stop():raise InterruptedError('Anulowano')
                    sha.update(buf);f.write(buf)
                f.flush();os.fsync(f.fileno())
            with target.open('rb') as f:actual=hashlib.file_digest(f,'sha256')
            if sha.digest()!=actual.digest() or before.st_mtime_ns!=p.stat().st_mtime_ns:raise ValueError('Plik zmienił się podczas kopiowania.')
            names.append(name)
        quick.write_new(dest/'Fala.m3u8',('#EXTM3U\n'+'\n'.join(names)+'\n').encode('utf8'))
        return dest
    except BaseException:
        shutil.rmtree(dest,ignore_errors=True);raise

def pcm(path,offset=0,speed=1.,gains=(0,0,0),volume=lambda:60,stop=lambda:False,movie=False):
    import av
    from fractions import Fraction
    if not .5<=speed<=2:raise ValueError('Nieprawidłowe tempo.')
    source=Path(path) if movie else check_file(path)
    if movie and (source.suffix.lower() not in quick.MEDIA|{'.opus','.m4v'} or str(path).startswith(('\\\\','//'))):raise ValueError('Wybierz lokalny film.')
    with source.open('rb') as f,(av.open(f,options={'protocol_whitelist':'none'}) if movie else open_local(f)) as c:
        stream=c.streams.audio[0]
        origin=(c.start_time or 0)/av.time_base if movie else float((stream.start_time or 0)*stream.time_base)
        seek=max(0,offset-.3)
        if seek:
            try:c.seek(int((origin+seek)*av.time_base))
            except Exception:pass
        resampler=av.AudioResampler(format='fltp',layout='stereo',rate=44100)
        graph=av.filter.Graph()
        chain=[graph.add_abuffer(sample_rate=44100,format='fltp',layout='stereo',time_base=Fraction(1,44100))]
        for freq,g in zip((100,1000,8000),gains):
            if g:chain.append(graph.add('equalizer',f'f={freq}:t=o:w=1:g={int(g)}'))
        if speed!=1:chain.append(graph.add('atempo',str(float(speed))))
        chain.extend([graph.add('aformat','sample_fmts=s16:channel_layouts=stereo'),graph.add('abuffersink')])
        graph.link_nodes(*chain);graph.configure()
        from array import array
        def emit(frame):
            graph.push(frame)
            while not stop():
                try:block=graph.pull()
                except (av.error.BlockingIOError,av.error.EOFError):return
                raw=bytes(block.planes[0])[:block.samples*4]
                gain=min(100,max(0,volume()))/100
                if gain!=1:
                    a=array('h',raw)
                    raw=array('h',(int(v*gain) for v in a)).tobytes()
                yield raw
        passed=0
        for source in c.decode(stream):
            if stop():return
            pos=float(source.time)-origin if source.time is not None else passed
            passed=pos+source.samples/source.sample_rate
            if pos<offset and passed<=offset:continue
            for frame in resampler.resample(source):
                frame.pts=None
                yield from emit(frame)
        for frame in resampler.resample(None):
            frame.pts=None;yield from emit(frame)
        yield from emit(None)

class WaveOut:
    """Windows PCM output. Keep headers and audio buffers alive until WHDR_DONE."""
    class Format(C.Structure):
        _pack_=1
        _fields_=[('fmt',C.c_uint16),('channels',C.c_uint16),('rate',C.c_uint32),('bps',C.c_uint32),('align',C.c_uint16),('bits',C.c_uint16),('extra',C.c_uint16)]
    class Header(C.Structure):
        _fields_=[('data',C.c_void_p),('size',C.c_uint32),('used',C.c_uint32),('user',C.c_size_t),('flags',C.c_uint32),('loops',C.c_uint32),('next',C.c_void_p),('reserved',C.c_size_t)]
    def __init__(self):
        self.api=C.WinDLL('winmm');self.out=C.c_void_p();self.busy=[]
        spec=self.Format(1,2,44100,176400,4,16,0)
        if self.api.waveOutOpen(C.byref(self.out),C.c_uint32(-1),C.byref(spec),0,0,0):
            raise OSError('Nie można uruchomić głośników. Sprawdź urządzenie audio.')
    def drain(self,stop,count=0):
        while len(self.busy)>count:
            buf,head=self.busy[0]
            if not head.flags&1:
                if stop():return
                time.sleep(.003);continue
            if self.api.waveOutUnprepareHeader(self.out,C.byref(head),C.sizeof(head)):raise OSError('Błąd urządzenia audio.')
            self.busy.pop(0)
    def write(self,raw,stop):
        self.drain(stop,5)
        if stop():return
        buf=C.create_string_buffer(raw);h=self.Header(C.addressof(buf),len(raw))
        if self.api.waveOutPrepareHeader(self.out,C.byref(h),C.sizeof(h)):raise OSError('Domyślne wyjście audio jest niedostępne.')
        self.busy.append((buf,h))
        if self.api.waveOutWrite(self.out,C.byref(h),C.sizeof(h)):raise OSError('Sprawdź połączenie słuchawek.')
    def close(self):
        self.api.waveOutReset(self.out)
        for _,h in self.busy:self.api.waveOutUnprepareHeader(self.out,C.byref(h),C.sizeof(h))
        self.api.waveOutClose(self.out);self.busy.clear()

class Pulse:
    def __init__(self):
        class Spec(C.Structure):_fields_=[('format',C.c_int),('rate',C.c_uint),('channels',C.c_uint8)]
        self.api=C.CDLL('libpulse-simple.so.0');self.api.pa_simple_new.restype=C.c_void_p
        self.out=C.c_void_p(self.api.pa_simple_new(None,b'Wallfice',1,None,b'Fala',C.byref(Spec(3,44100,2)),None,None,None))
        if not self.out:raise OSError('Nie wykryto wyjścia audio.')
    def write(self,raw,stop):
        if self.api.pa_simple_write(self.out,raw,C.c_size_t(len(raw)),None)<0:raise OSError('Odłączono urządzenie audio.')
    def drain(self,stop):
        if not stop():self.api.pa_simple_drain(self.out,None)
    def close(self):self.api.pa_simple_free(self.out)

class Stream:
    def __init__(self,output=None):
        self.output=output or (WaveOut if sys.platform=='win32' else Pulse)
        self.volume=55;self.position=0;self.levels=[0]*21;self.done=queue.SimpleQueue()
        self.token=threading.Event();self.worker=None;self.running=False
    def halt(self):
        self.token.set();self.running=False
    def start(self,path,offset,speed,gains,movie=False,*,preview=None):
        self.halt();prev=self.worker;self.token=token=threading.Event()
        self.running=True;self.position=offset
        def run():
            sink=None;message='';length=0
            try:
                if prev:prev.join(2)
                if token.is_set():return
                sink=self.output()
                samples=(preview(offset, token.is_set) if preview is not None else
                         pcm(path,offset,speed,gains,lambda:self.volume,token.is_set,movie=movie))
                for raw in samples:
                    if token.is_set():return
                    sink.write(raw,token.is_set)
                    length+=len(raw)
                    if token.is_set():return
                    self.position=offset+speed*length/176400
                    self.levels=(self.levels+[min(1,max((min(i,256-i) for i in raw[1::32]),default=0)/45)])[-21:]
                if not length:raise ValueError('Brak dźwięku w wybranym fragmencie.')
                sink.drain(token.is_set)
            except Exception as e:message=str(e)
            finally:
                if sink:sink.close()
                if not token.is_set():self.done.put((token,message))
        self.worker=threading.Thread(target=run,daemon=True);self.worker.start()


def output_id():
    """Name of the default audio device as reported by the Windows sound mapper."""
    if sys.platform!='win32':return None
    try:
        # DRVM_MAPPER_PREFERRED_GET
        api=C.WinDLL('winmm');num=C.c_uint32();flags=C.c_uint32()
        if api.waveOutMessage(C.c_void_p(-1),0x2015,C.byref(num),C.byref(flags)):return None
        caps=C.create_string_buffer(84)
        if api.waveOutGetDevCapsW(num,caps,C.sizeof(caps)):return None
        return num.value,caps.raw[:72]
    except (OSError,ValueError):return None

