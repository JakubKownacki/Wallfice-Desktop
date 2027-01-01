"""Local speech recognition and subtitle translation. All times are source milliseconds."""
from pathlib import Path
import hashlib
import html
import os
import re
from functools import lru_cache

ROOT = Path(__file__).resolve().parents[3] / "speech"
WHISPER = ROOT / "ggml-small-q5_1.bin"
CHECKSUM = "ae85e4a935d7a567bd102fe55afc16bb595bdb618e11b2fc7591bc08120411bb"
RATE = 16000
from ..ai.cpu import automatic, threads
THREADS = min(6, threads(automatic()))


class SilentClip(ValueError):
    pass


def check(stop):
    if stop():
        raise InterruptedError("Anulowano. Projekt pozostał bez zmian.")


def audio_blocks(path, start, end, stop, seconds=60):
    """16 kHz, mono. Keep stream offsets and timestamp gaps. Bound memory per block."""
    import av
    import numpy as np
    if not 0 <= start < end <= 14400:
        raise ValueError("Sprawdź zakres nagrania (maksymalnie 4 godziny).")
    first = round(start * RATE)
    limit = round(end * RATE)
    pos = first
    capacity = seconds * RATE
    buf = np.zeros(capacity, dtype=np.float32)
    count = 0

    def append(samples, n):
        nonlocal pos, count
        index = 0
        while index < n:
            check(stop)
            amount = min(n - index, capacity - count)
            if samples is not None:
                buf[count:count + amount] = samples[index:index + amount]
            count += amount
            pos += amount
            index += amount
            if count == capacity:
                yield (pos - count) / RATE, buf.copy()
                buf.fill(0)
                count = 0

    with Path(path).open("rb") as f, av.open(f, options={"protocol_whitelist": "none"}) as src:
        if not src.streams.audio:
            raise ValueError("Ten plik nie zawiera ścieżki audio.")
        base = (src.start_time or 0) / av.time_base
        if start > 1:
            try:
                src.seek(int((base + start - 1) * av.time_base), backward=True)
            except Exception:
                pass
        sampler = av.AudioResampler(format="flt", layout="mono", rate=RATE)

        def frames():
            for packet in src.decode(audio=0):
                check(stop)
                yield from sampler.resample(packet)
                if pos >= limit:
                    return
            yield from sampler.resample(None)

        for frame in frames():
            offset = round((frame.time - base) * RATE) if frame.pts is not None else pos
            if offset >= limit:
                break
            if offset > pos:
                yield from append(None, offset - pos)
            skip = max(0, pos - offset)
            n = min(frame.samples - skip, limit - pos)
            if n > 0:
                data = np.frombuffer(frame.planes[0], dtype=np.float32, count=frame.samples)
                yield from append(data[skip:], n)
    if count:
        yield (pos - count) / RATE, buf[:count].copy()


def voice_ranges(path, start, end, stop, progress):
    """Keep 220 ms around audible material. Only shorten gaps longer than 1.2 s."""
    import numpy as np
    groups = []
    step = RATE // 25
    for offset, samples in audio_blocks(path, start, end, stop):
        progress(f"Szukanie przerw · {int(offset)} s")
        frames = samples[:len(samples)//step*step].reshape(-1, step)
        levels = np.mean(frames * frames, axis=1)
        for i in np.flatnonzero(levels > .008**2):
            t = offset + int(i)/25
            if not groups or t - groups[-1][1] > 1.2:
                groups.append([t, t + .04])
            else:
                groups[-1][1] = t + .04
    if not groups:
        return [(start, end)]
    return [(round(max(start, a-.22), 3), round(min(end, b+.22), 3)) for a,b in groups]


class EnglishBPE:
    """OPUS English vocabulary, subword-nmt 0.2 word endings."""
    def __init__(self, path):
        lines = path.read_text("utf8").splitlines()[1:]
        self.pieces = lru_cache(maxsize=4096)(self.pieces)
        self.ranks = {tuple(line.split()): i for i, line in enumerate(lines)}

    def pieces(self, word):
        parts = list(word)
        parts[-1] += "</w>"
        while len(parts) > 1:
            pairs = zip(parts, parts[1:])
            best = min(pairs, key=lambda x: self.ranks.get(x, 10**9))
            if best not in self.ranks:
                break
            result = []
            j = 0
            while j < len(parts):
                if j+1 < len(parts) and (parts[j],parts[j+1]) == best:
                    result.append("".join(best))
                    j += 2
                else:
                    result.append(parts[j])
                    j += 1
            parts = result
        parts[-1] = parts[-1].removesuffix("</w>")
        return tuple(v+"@@" if i+1 < len(parts) else v for i,v in enumerate(parts))

    def encode(self, text):
        tokens = re.findall(r"\d+(?:[.,]\d+)*|\w+|'\w+|[^\s]", text.replace("’", "'"))
        return [v for word in tokens for v in self.pieces(html.escape(word).replace("&#x27;", "&apos;"))]

    @staticmethod
    def decode(tokens):
        text = html.unescape(" ".join(tokens).replace("@@ ", ""))
        return re.sub(r"\s+([.,!?%:;)…])", r"\1", text).replace("( ", "(")


def translate(texts, source, stop=lambda: False, progress=lambda s: None):
    if source not in ("en", "pl"):
        raise ValueError("Wybierz język polski albo angielski.")
    check(stop)
    pair = "pl_en" if source == "pl" else "en_pl"
    root = ROOT / f"translate-{pair}-1_9"
    return translate_pair(texts, pair, root, stop, progress)


def translate_pair(texts, pair, root, stop, progress):
    import ctranslate2
    if (root/"sentencepiece.model").is_file():
        import sentencepiece
        sp = sentencepiece.SentencePieceProcessor(model_proto=(root/"sentencepiece.model").read_bytes())
        encode = lambda t: sp.encode(t, out_type=str)
        decode = lambda tokens: "".join(tokens).replace("▁", " ").strip()
    else:
        codec = EnglishBPE(root/"bpe.model")
        encode, decode = codec.encode, codec.decode
    # In-memory files also support Windows profiles with non-ASCII names.
    data = {p.name:p.read_bytes() for p in (root/"model").iterdir()
            if p.name in ("config.json", "model.bin", "shared_vocabulary.json", "shared_vocabulary.txt")}
    translator = ctranslate2.Translator("opus", device="cpu", compute_type="auto",
                                      intra_threads=THREADS, files=data)
    del data
    result = []
    for i in range(0, len(texts), 8):
        check(stop)
        batch = [encode(t.strip()) for t in texts[i:i+8]]
        if any(not x or len(x) > 400 for x in batch):
            raise ValueError("Sprawdź puste lub zbyt długie napisy.")
        progress(f"Tłumaczenie {pair.upper().replace('_',' → ')} · {i+1} z {len(texts)}")
        for item in translator.translate_batch(batch, beam_size=4, max_decoding_length=420,
                                               replace_unknowns=True, no_repeat_ngram_size=4):
            text = decode(item.hypotheses[0]).strip()
            if not text:
                raise ValueError("Brak tłumaczenia jednego z wierszy. Sprawdź jego treść.")
            result.append(text)
    check(stop)
    return result


def detect(w, ctx, samples, languages=("pl", "en")):
    import numpy as np
    if w.whisper_pcm_to_mel(ctx, samples, len(samples), THREADS):
        raise ValueError("Nie można przygotować dźwięku.")
    scores = np.zeros(w.whisper_lang_max_id()+1, dtype=np.float32)
    if w.whisper_lang_auto_detect(ctx, 0, THREADS, scores) < 0:
        raise ValueError("Wybierz język ręcznie.")
    if len(languages) > 2:
        best = int(scores.argmax())
        if not any(w.whisper_lang_id(lang) == best for lang in languages):
            raise ValueError("Nie rozpoznano obsługiwanego języka. Jeśli go znasz, wybierz go z listy.")
    return max(languages, key=lambda lang: scores[w.whisper_lang_id(lang)])


def recognize(path, start, end, language="auto", stop=lambda: False, progress=lambda s: None, *, languages=("pl", "en"), english_for_de=False):
    import numpy as np
    import _pywhispercpp as w
    check(stop)
    if language != "auto" and language not in languages:
        raise ValueError("Wybierz język polski, angielski lub wykrywanie automatyczne.")
    progress("Uruchamiam lokalne rozpoznawanie mowy…")
    with WHISPER.open("rb") as src:
        if hashlib.file_digest(src, "sha256").hexdigest() != CHECKSUM:
            raise ValueError("Uszkodzony model mowy. Zainstaluj Wallfice ponownie.")
    options = w.whisper_context_default_params()
    options.use_gpu = False
    ctx = w.whisper_init_from_file_with_params(str(WHISPER), options)
    if ctx is None:
        raise ValueError("Nie można uruchomić modelu mowy.")
    rows = []
    params = w.whisper_full_default_params(w.WHISPER_SAMPLING_GREEDY)
    try:
        params.n_threads = THREADS
        params.print_progress = params.print_realtime = params.print_timestamps = False
        params.no_context = True
        params.split_on_word = True
        params.token_timestamps = True
        params.max_len = 64
        params.temperature_inc = 0
        params.suppress_nst = True
        w.assign_abort_callback(params, stop)
        for offset, samples in audio_blocks(path, start, end, stop):
            check(stop)
            progress(f"Rozpoznawanie · {offset-start:.0f} z {end-start:.0f} s")
            if np.max(np.abs(samples)) < .003:
                continue
            until = min(round(end*1000), round((offset + len(samples)/RATE)*1000))
            if len(samples) < RATE*2:
                samples = np.pad(samples, (0, RATE*2-len(samples)))
            if language == "auto":
                language = detect(w, ctx, samples, languages)
            params.language = language
            params.translate = False
            block_start = len(rows)
            code = w.whisper_full(ctx, params, samples, len(samples))
            check(stop)
            if code:
                raise ValueError("Nie udało się rozpoznać mowy. Spróbuj krótszego nagrania.")
            for i in range(w.whisper_full_n_segments(ctx)):
                text = w.whisper_full_get_segment_text(ctx, i).decode("utf8", "replace").strip()
                a = round(offset*1000) + w.whisper_full_get_segment_t0(ctx,i)*10
                b = round(offset*1000) + w.whisper_full_get_segment_t1(ctx,i)*10
                a = max(a, rows[-1]["b"] if rows else round(start*1000))
                b = min(until, max(b, a+120))
                if text and b > a:
                    rows.append(dict(a=a,b=b,pl="",en=""))
                    rows[-1][language] = text
            if language == "de" and english_for_de:
                # Translate bounded utterances with the same multilingual Whisper
                # instance. Keep the German timestamps even when English is shorter.
                lines = sentences(rows[block_start:], language)
                params.translate = True
                # Prefer full acoustic context, particularly for very short greetings.
                # Use ordered sentence matches only if both passes agree on boundaries.
                progress("Tłumaczę niemiecką ścieżkę z kontekstem…")
                code=w.whisper_full(ctx,params,samples,len(samples))
                check(stop)
                translated=[]
                if not code:
                    for n in range(w.whisper_full_n_segments(ctx)):
                        text=w.whisper_full_get_segment_text(ctx,n).decode("utf8","replace").strip()
                        a=round(offset*1000)+w.whisper_full_get_segment_t0(ctx,n)*10
                        b=round(offset*1000)+w.whisper_full_get_segment_t1(ctx,n)*10
                        if text:translated.append(dict(en=text,a=a,b=b))
                grouped=sentences(translated,"en")
                if len(grouped)==len(lines) and all(abs(x['a']-y['a'])<1200 for x,y in zip(grouped,lines)):
                    for line,other in zip(lines,grouped):
                        line["en"]=other["en"]
                    rows[block_start:]=lines
                    continue
                for j, line in enumerate(lines,1):
                    check(stop)
                    progress(f"Niemiecki → angielski · {j} z {len(lines)}")
                    begin = max(0, round((line['a']/1000-offset)*RATE))
                    finish = min(len(samples), round((line['b']/1000-offset)*RATE))
                    segment=samples[begin:finish]
                    if len(segment)<2*RATE:
                        segment=np.pad(segment,(0,2*RATE-len(segment)))
                    code=w.whisper_full(ctx,params,segment,len(segment))
                    check(stop)
                    if code:raise ValueError("Nie udało się przetłumaczyć niemieckiego nagrania.")
                    line["en"]=" ".join(w.whisper_full_get_segment_text(ctx,n).decode("utf8","replace").strip()
                                          for n in range(w.whisper_full_n_segments(ctx))).strip()
                    if not line["en"]:
                        raise ValueError(f"Brak tłumaczenia przy {line['a']/1000:.1f} s. Wybierz oryginał lub krótszy klip.")
                rows[block_start:]=lines
    finally:
        w.clear_abort_callback(params)
        w.whisper_free(ctx)
    if not rows:
        raise SilentClip("Nie rozpoznano mowy w tym zakresie. Sprawdź dźwięk i język.")
    if language=="de" and english_for_de:return language,rows
    return language, sentences(rows, language)


def bilingual(path, start, end, language, stop, progress):
    lang, rows = recognize(path, start, end, language, stop, progress)
    target = "en" if lang == "pl" else "pl"
    translations = translate([r[lang] for r in rows], lang, stop, progress)
    for row,text in zip(rows, translations, strict=True):
        row[target] = text
    return lang, short_cues(rows,(lang,target))


def sentences(rows, lang):
    """Repair cuts mid-sentence before translating. Keep time anchors at pauses."""
    result = []
    from .phrasing import sentences as split
    for row in rows:
        text = row[lang].strip()
        if not text:
            continue
        parts = list(split(text))
        if row["b"]-row["a"] < 300*len(parts):
            parts = [text]
        start = row["a"]
        consumed = 0
        for i,part in enumerate(parts):
            consumed += len(part)
            # A short last word after a long sentence still needs time on screen.
            end = row["b"] if i+1 == len(parts) else max(start+300, min(
                row["b"]-300*(len(parts)-i-1),
                row["a"]+round((row["b"]-row["a"])*consumed/len(text))))
            if (result and 0 <= start-result[-1]["b"] < 450
                    and result[-1][lang][-1] not in ".!?…"
                    and end-result[-1]["a"]<=6500
                    and len(result[-1][lang])+len(part)<220):
                result[-1][lang] += " "+part
                result[-1]["b"] = end
            else:
                result.append({**row, lang:part, "a":start, "b":end})
            start = end
            consumed += 1
    return result


def _caption_parts(words, count):
    """Prefer a clause break close to the ideal character count."""
    parts=[]
    index=0
    remaining=sum(map(len,words))+len(words)-1
    for chunks in range(count,1,-1):
        target=remaining/chunks
        size=-1
        best=float("inf")
        for pos in range(index,len(words)-chunks+1):
            word=words[pos]
            size+=len(word)+1
            penalty=abs(size-target)
            if word.endswith((".", "!", "?", "…")):
                penalty-=10
            elif word.endswith((",", ":", ";")):
                penalty-=6
            elif word.casefold() in {"w","z","i","a","o","na","do","the","of","in","zu","de","la"}:
                penalty+=8
            if penalty<best:
                best,end=penalty,pos+1
            if size>target+15:
                break
        chunk=" ".join(words[index:end])
        parts.append(chunk)
        remaining-=len(chunk)+1
        index=end
    return parts+[" ".join(words[index:])]


def short_cues(rows, languages=("pl", "en")):
    """Keep translated lines together; distribute time by source text length."""
    import math
    result=[]
    for row in rows:
        words={lang:row[lang].split() for lang in languages}
        duration=row["b"]-row["a"]
        if duration<=0:
            raise ValueError("Koniec napisu musi wypadać po jego początku.")
        wanted=max(math.ceil(max(len(row[k]) for k in words)/72),math.ceil(duration/6200),1)
        count=min(wanted,max(1,duration//560),*(len(v) for v in words.values()))
        if not count:
            raise ValueError("Brakuje tekstu jednego z języków napisów.")
        parts={key:_caption_parts(v,count) for key,v in words.items()}
        weights=[len(text) for text in next(iter(parts.values()))]
        start=row["a"]
        total=sum(weights)
        consumed=0
        for i,weight in enumerate(weights):
            consumed+=weight
            end=row["b"] if i+1==count else max(start+500,min(
                row["b"]-500*(count-i-1),row["a"]+round(duration*consumed/total)))
            result.append(dict(a=start,b=end,**{lang:v[i] for lang,v in parts.items()}))
            start=end
    return result
