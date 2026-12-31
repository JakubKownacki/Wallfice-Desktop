"""Lossless transcript exports and optional local video tracks, staged per project."""
import hashlib
import io
import json
import re
import shutil
import tempfile
import wave
from pathlib import Path
from . import subtitles, speech, lingua


def duration(path):
    import av
    with Path(path).open("rb") as f, av.open(f, options={"protocol_whitelist": "none"}) as src:
        if not (src.streams.audio or src.streams.video) or not src.duration or not 0 < src.duration <= 14400 * av.time_base:
            raise ValueError("Wybierz film lub nagranie o znanym czasie do 4 godzin.")
        return src.duration / av.time_base, bool(src.streams.video)


def validate(rows, langs, limit):
    if not rows or len(rows) > 30000 or not langs or set(langs)-lingua.LANGS.keys():
        raise ValueError("Sprawdź języki i listę napisów.")
    warnings = []
    previous = 0
    for i, row in enumerate(rows, 1):
        a,b = row["a"], row["b"]
        if not (type(a) is int and type(b) is int and previous <= a and a + 10 <= b <= limit):
            raise ValueError(f"Wiersz {i} · popraw zakres czasu lub nakładanie się napisów.")
        previous = b
        if "xy" in row:
            xy=row["xy"]
            if not isinstance(xy,(tuple,list)) or len(xy)!=2 or not all(type(v) in (float,int) and 0<=v<=1 for v in xy):
                raise ValueError(f"Wiersz {i} · nieprawidłowa pozycja napisu.")
        for key in langs:
            text = row.get(key, "")
            if not text.strip() or len(text)>350 or re.search(r"[\x00-\x1f]", text) or "-->" in text:
                raise ValueError(f"Wiersz {i} · uzupełnij tekst {key.upper()} (do 350 znaków).")
            if len(text)*1000 > (b-a)*19 or len(text)>84 or "\ufffd" in text:
                warnings.append(f"{i} · {key.upper()}")
    return warnings


def subfile(rows, key, ext):
    if ext in ("srt", "vtt"):
        return subtitles.track([dict(a=r["a"], b=r["b"], pl=r[key], en="") for r in rows], "pl", ext=="vtt")
    if ext == "txt":
        return "".join(f'[{subtitles.clock(r["a"])}] {r[key]}\n' for r in rows)
    if ext not in ("ssa", "ass"):
        raise ValueError("Nieobsługiwany format.")
    old = ext == "ssa"
    ver = "4.00" if old else "4.00+"
    head = f"[Script Info]\nScriptType: v{ver}\nPlayResX: 1280\nPlayResY: 720\n"
    head += "\n[V4 Styles]\n" if old else "\n[V4+ Styles]\n"
    head += "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, "
    if old:
        head += ("TertiaryColour, BackColour, Bold, Italic, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, AlphaLevel, Encoding\n"
                 "Style: Default,Arial,40,16777215,65535,0,0,0,0,1,2,0,2,36,36,40,0,1\n")
    else:
        head += ("OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
                 "Style: Default,Arial,40,&H00FFFFFF,&H0000FFFF,&H00101923,&H80000000,0,0,0,0,100,100,0,0,1,2,0,2,36,36,40,1\n")
    head += "\n[Events]\nFormat: "+("Marked" if old else "Layer")+", Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    def clock(v):
        return subtitles.clock(v, ".")[1:-1]
    for r in rows:
        text = r[key].translate(str.maketrans({"{":"(", "}":")", "\\":"＼"}))
        head += f"Dialogue: {'Marked=0' if old else '0'},{clock(r['a'])},{clock(r['b'])},Default,,0,0,0,,{text}\n"
    return head


def documents(out, rows, lang):
    from docx import Document
    from PySide6.QtGui import QPdfWriter, QTextDocument, QPageSize
    from pypdf import PdfReader
    doc = Document()
    doc.add_heading("Transkrypcja", 0)
    text = []
    for r in rows:
        stamp = subtitles.clock(r["a"])
        p = doc.add_paragraph()
        p.add_run(stamp + "   ").bold = True
        p.add_run(r[lang])
        text.append(p.text)
    doc.save(out / "Transkrypcja.docx")
    if [p.text for p in Document(out/"Transkrypcja.docx").paragraphs][1:] != text:
        raise ValueError("Nie udało się potwierdzić zapisu DOCX.")
    file = out/"Transkrypcja.pdf"
    pdf = QPdfWriter(str(file))
    pdf.setPageSize(QPageSize(QPageSize.A4))
    pdf.setResolution(96)
    page = QTextDocument()
    page.setPlainText("Transkrypcja\n\n" + "\n\n".join(text))
    page.print_(pdf)
    del pdf
    with file.open("rb") as f:
        if not len(PdfReader(f).pages):
            raise ValueError("Brak stron transkrypcji.")


def mux(path, out, rows, keys, stop):
    """Matroska keeps the original audio and video packets and optional SRT tracks."""
    import av
    from contextlib import ExitStack
    from fractions import Fraction
    with ExitStack() as stack:
        raw = stack.enter_context(Path(path).open("rb"))
        src = stack.enter_context(av.open(raw, options={"protocol_whitelist": "none"}))
        target = stack.enter_context(av.open(str(out), "w"))
        mapping = {s.index:target.add_stream_from_template(s) for s in [src.streams.video[0],*src.streams.audio[:1]]}
        tracks = {}
        for key in keys:
            inp = stack.enter_context(av.open(io.BytesIO(subfile(rows,key,"srt").encode()), format="srt"))
            stream = target.add_stream_from_template(inp.streams.subtitles[0])
            stream.metadata["title"] = lingua.LANGS[key]
            stream.metadata["language"] = dict(zip(lingua.LANGS, "pol eng spa deu fra ita por ukr rus ces jpn kor zho ara".split()))[key]
            tracks[key] = stream
        i = 0
        base = (src.start_time or 0) / av.time_base
        def emit(until):
            nonlocal i
            while i<len(rows) and rows[i]["a"] <= until:
                row = rows[i]
                for k, stream in tracks.items():
                    packet = av.Packet(row[k].encode("utf-8"))
                    packet.stream = stream
                    packet.time_base = Fraction(1,1000)
                    packet.pts = packet.dts = row["a"]
                    packet.duration = row["b"]-row["a"]
                    target.mux(packet)
                i += 1
        for packet in src.demux(src.streams.video[0],*src.streams.audio[:1]):
            speech.check(stop)
            if packet.dts is None:
                continue
            shift = round(base/float(packet.time_base))
            packet.dts -= shift
            if packet.pts is not None:
                packet.pts -= shift
            emit(packet.dts*float(packet.time_base)*1000)
            packet.stream = mapping[packet.stream.index]
            target.mux(packet)
        emit(float("inf"))


def verify_movie(file, seconds, tracks=None, stop=lambda: False, *, expect_audio=True):
    import av
    with av.open(str(file)) as inp:
        if not inp.duration or abs(inp.duration/av.time_base-seconds)>max(.5,seconds*.01):
            raise ValueError("Długość filmu różni się od źródła.")
        if tracks:
            got = {s.index:[] for s in inp.streams.subtitles}
            for p in inp.demux(subtitles=list(range(len(got)))):
                speech.check(stop)
                if p.size:
                    got[p.stream.index].append((round(float(p.pts*p.time_base)*1000), bytes(p).decode()))
            if list(got.values()) != tracks:
                raise ValueError("Nie udało się potwierdzić osadzonych napisów.")
    for kind in ("video", "audio"):
        if kind=="audio" and not expect_audio:continue
        with av.open(str(file)) as inp:
            if next(inp.decode(**{kind:0}), None) is None:
                raise ValueError("Nie można odtworzyć wyniku.")


def fingerprint(path, stop):
    state = hashlib.sha256()
    with Path(path).open("rb") as f:
        while chunk := f.read(4 << 20):
            speech.check(stop)
            state.update(chunk)
    return state.hexdigest()


def resume(record, path, seconds, stop=lambda:False):
    """Treat JSON as text and timestamps only. Never take a path or action from it."""
    try:
        with Path(record).open("rb") as f:
            contents = f.read(67108865)
        if len(contents)>67108864:
            raise ValueError()
        data = json.loads(contents)
        if not isinstance(data,dict) or data["sha256"] != fingerprint(path,stop):
            raise ValueError()
        source, selected = data["language"], data["tracks"]
        if not isinstance(selected,list) or not selected or len(selected)>len(lingua.LANGS):
            raise ValueError()
        keys = list(dict.fromkeys([source,*selected]))
        if set(keys)-lingua.LANGS.keys() or len(set(selected))!=len(selected):
            raise ValueError()
        rows = data["rows"]
        if not isinstance(rows,list) or len(rows)>30000:
            raise ValueError()
        cues = [{k:r[k] for k in ["a","b",*keys]+(["xy"] if "xy" in r else [])} for r in rows]
        from . import film_layers
        for row,cue in zip(rows,cues):
            if row.get('style'):
                cue['style']={k:v for k,v in film_layers.style(row['style']).items() if k!='font' and k in row['style']}
            if 'dub_time' in row:cue['dub_time']=list(row['dub_time'])
            if 'spoken' in row:cue['spoken']={k:v for k,v in row['spoken'].items() if k in keys}
        if cues or 'film' not in data:validate(cues, keys, round(seconds*1000))
        if "film" in data:film_layers.check(data['film'].get('layers',[]),round(seconds*1000))
        for key in keys:film_layers.voice_rows(cues,key,round(seconds*1000))
        return source,cues,selected
    except (ValueError,TypeError,KeyError,AttributeError,RecursionError):
        raise ValueError("Nie można połączyć napisów z nagraniem. Sprawdź plik JSON i wybierz dokładnie to samo nagranie.") from None


def study_pack(stage, rows, key):
    """Extractive notes, source cues, slides and a cloze test. Never execute tasks."""
    from . import personal,project_pack
    from pptx import Presentation
    from docx import Document
    text = "\n".join(r[key] for r in rows)
    if len(text)>250000:
        raise ValueError("Podziel materiał do nauki na krótsze nagrania.")
    notes = personal.study(text,"Notatki").split("\n\n")
    lines = []
    for value in notes:
        excerpt = value.removeprefix("• ").strip()
        match = next((r for r in rows if excerpt in r[key]),None)
        if match:
            lines.append(subtitles.clock(match["a"])+"   "+excerpt)
    if not lines:
        raise ValueError("Brak pełnych wypowiedzi do notatek. Sprawdź transkrypcję.")
    doc = Document()
    doc.add_heading("Notatki z nagrania",0)
    doc.add_paragraph("Wybrane cytaty. Czasy odnoszą się do nagrania źródłowego.")
    for line in lines:
        doc.add_paragraph(line)
    actions = [r for r in rows if re.search(r"\b(?:zadani\w*|termin\w*|jutro|do (?:poniedziałku|wtorku|środy|czwartku|piątku|\d+)|ustal\w*|przygotuj\w*|wyśl\w*|deadline|due|tomorrow)\b",r[key],re.I)]
    if actions:
        doc.add_heading("Możliwe ustalenia i terminy do potwierdzenia",1)
        for r in actions:
            doc.add_paragraph(subtitles.clock(r["a"])+"   "+r[key])
    doc.save(stage/"Notatki.docx")
    Document(stage/"Notatki.docx")
    data = project_pack.slides("Notatki z nagrania", [x[:179]+"…" if len(x)>180 else x for x in lines], [], "")
    if not Presentation(io.BytesIO(data)).slides:
        raise ValueError("Brakuje slajdów.")
    (stage/"Notatki.pptx").write_bytes(data)
    for name in ("Fiszki","Test"):
        (stage/(name+".txt")).write_text(personal.study(text,name),encoding="utf-8")


def export(path, folder, rows, original, selected, seconds, stop, progress, *, formats=("srt","vtt","txt"),
           docs=False, learn=False, burn=False, soft=False, voice="", movie=False, speed=160, pitch=48, volume=90,
           background=18, variant="", style=None, all_voices=False, duck=False, voice_captions=False, quick_video="", preview_audio=None,project=None):
    from . import dom_media
    keys = list(dict.fromkeys([original, *selected]))
    warnings = validate(rows, keys, round(seconds*1000)) if rows or project is None else []
    voices=list(dict.fromkeys(selected if all_voices else ([voice] if voice else [])))
    if not rows:
        if voices or not duration(path)[1]:raise ValueError("Dodaj tekst lub wyłącz lektora.")
        quick_video=selected[0]
        formats=();docs=learn=soft=burn=False
    if not selected or (voice and voice not in keys) or (movie and not voices) or (voice_captions and not movie):
        raise ValueError("Wybierz gotowy język napisów lub lektora.")
    if quick_video and quick_video not in selected:raise ValueError("Wybierz język filmu.")
    if not 0 <= background <= 100:
        raise ValueError("Sprawdź głośność tła.")
    real_seconds, video = duration(path)
    import av
    with Path(path).open("rb") as f, av.open(f,options={"protocol_whitelist":"none"}) as src:
        has_audio=bool(src.streams.audio)
    from . import film_layers
    style=dict(style or {},duration=seconds,positions=[r.get("xy") for r in rows],styles=[r.get("style",{}) for r in rows])
    film_layers.check(style.get("layers",[]),round(seconds*1000))
    aspect=style.get('aspect','original')
    preset=style.get('quality',1)
    height=([960,1280,1920] if aspect=='portrait' else [540,720,1080])[preset]
    opts=dict(height=height,quality=[27,22,18][preset],effect=aspect,gain=style.get('gain',100))
    if abs(real_seconds-seconds)>.01 or (not video and (burn or soft or movie or quick_video)):
        raise ValueError("Sprawdź plik źródłowy i rodzaj eksportu.")
    folder = Path(folder)
    stage = Path(tempfile.mkdtemp(prefix=".wallfice-", dir=folder))
    try:
        speech.check(stop)
        progress("Sprawdzam tożsamość nagrania…")
        result = dict(source=Path(path).name, language=original, duration=seconds, rows=rows,
                      tracks=selected, sha256=fingerprint(path,stop), review=warnings)
        if project is not None:result["film"]=project
        (stage/"Transkrypcja.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
        for key in selected:
            for ext in formats:
                speech.check(stop)
                content = subfile(rows,key,ext)
                dest = stage / f"Napisy_{key.upper()}.{ext}"
                dest.write_text(content, encoding="utf-8")
                if dest.read_text("utf-8") != content:
                    raise ValueError("Zapis napisów nie powiódł się.")
            if burn or key==quick_video:
                if rows and not style.get("hide_text") and key in ("zh","ja","ko","ar"):
                    raise ValueError("W tym języku wybierz ścieżki MKV lub oddzielny plik. Wypalanie wymaga zgodnych czcionek.")
                dest = stage / f"Film_{key.upper()}.mp4"
                dom_media.convert(path,dest,"mp4",sub=subfile(rows,key,"srt") if rows and not style.get("hide_text") else "",cancel=stop,progress=progress,style=style,**opts)
                verify_movie(dest, seconds,expect_audio=bool(has_audio or style.get("extra")))
        if docs:
            progress("Zapisuję i otwieram kontrolnie transkrypcję…")
            documents(stage, rows, original)
        if learn:
            study_pack(stage,rows,original)
        if soft:
            progress("Dodaję ścieżki do filmu MKV…")
            dest = stage/"Film.mkv"
            mux(path,dest,rows,selected,stop)
            verify_movie(dest, seconds, [[(r["a"], r[k]) for r in rows] for k in selected],stop,expect_audio=has_audio)
        for voice in voices:
            from .voice import narrate, RATE
            spoken=film_layers.voice_rows(rows,voice,round(seconds*1000))
            dest = stage / f"Lektor_{voice.upper()}.wav"
            if preview_audio and preview_audio[0] == voice:
                # The editor only supplies a complete preview with identical text, timing and settings.
                with preview_audio[1].open("rb") as src, dest.open("xb") as out:
                    while chunk := src.read(1024 * 1024):
                        speech.check(stop)
                        out.write(chunk)
            else:
                narrate(spoken,voice,dest,seconds,stop,progress,speed,pitch,volume,variant)
            with wave.open(str(dest), "rb") as wav:
                if wav.getnframes()!=round(seconds*RATE) or wav.getframerate()!=RATE:
                    raise ValueError("Nie udało się potwierdzić nagrania.")
                if movie:
                    dub = stage / f"Film_lektor_{voice.upper()}.mp4"
                    if voice_captions and voice in ("zh","ja","ko","ar"):
                        raise ValueError("Dla tego języka zapisz napisy osobno lub w MKV.")
                    if duck:
                        wav.duck_cues=[(round(r["a"]*RATE/1000),round(r["b"]*RATE/1000)) for r in spoken]
                        wav.duck_ends=[b for a,b in wav.duck_cues]
                    dom_media.convert(path,dub,"mp4",cancel=stop,progress=progress,voice=wav,background=background,
                                      sub=subfile(rows,voice,"srt") if voice_captions else "",style=style,**opts)
                    verify_movie(dub, seconds)
        with (stage/"SHA256SUMS.txt").open("x", encoding="utf8") as report:
            for item in sorted(stage.iterdir()):
                speech.check(stop)
                if item.name!="SHA256SUMS.txt":
                    with item.open("rb") as f:
                        report.write(hashlib.file_digest(f,"sha256").hexdigest()+"  "+item.name+"\n")
        speech.check(stop)
        name = "Napisy – " + Path(path).stem[:60]
        target = folder/name
        i = 1
        while target.exists() or target.is_symlink():
            i += 1
            target = folder / f"{name} ({i})"
        if fingerprint(path,stop) != result["sha256"]:
            raise ValueError("Nagranie zmieniło się podczas eksportu. Powtórz odczyt.")
        stage.rename(target)
        return target
    except BaseException:
        shutil.rmtree(stage, ignore_errors=True)
        raise
