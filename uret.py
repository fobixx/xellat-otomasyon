import os, sys, json, random, subprocess, datetime, asyncio
from pathlib import Path

MOCK = os.environ.get("MOCK") == "1"
KEY = os.environ.get("PEXELS_API_KEY", "").strip()
PIXABAY = os.environ.get("PIXABAY_API_KEY", "").strip()
W, H = 1080, 1920
BASLANGIC = datetime.date(2026, 12, 17)
CIKTI, GECICI = Path("cikti"), Path("gecici")
FONTDIR = "/usr/share/fonts/truetype/dejavu"
SES = "tr-TR-AhmetNeural"
BOSLUK, ON, SON = 0.45, 0.5, 1.2


def run(cmd):
    subprocess.check_call(cmd)


def sure(path):
    o = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)])
    return float(o.decode().strip())


# ---------------- Seslendirme ----------------
async def _edge(text, path):
    import edge_tts
    c = edge_tts.Communicate(text, SES, rate="-8%", pitch="-4Hz")
    await c.save(str(path))


def seslendir(text, path):
    if MOCK:
        run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "sine=frequency=220",
             "-t", f"{max(2.0, len(text) * 0.065):.2f}", "-c:a", "libmp3lame", str(path)])
        return
    for deneme in range(3):
        try:
            asyncio.run(_edge(text, path))
            if Path(path).exists() and Path(path).stat().st_size > 1000:
                return
        except Exception as e:
            print("edge-tts hata:", e)
    print("edge-tts olmadi, gTTS deneniyor")
    from gtts import gTTS
    gTTS(text, lang="tr").save(str(path))


# ---------------- Pexels ----------------
def klip_pixabay(sorgu, tohum, hedef):
    import requests
    for q in (sorgu, "dark night fog"):
        r = requests.get("https://pixabay.com/api/videos/",
                         params={"key": PIXABAY, "q": q, "per_page": 30, "safesearch": "true"}, timeout=30)
        r.raise_for_status()
        adaylar = []
        for v in r.json().get("hits", []):
            if v.get("duration", 0) < 5:
                continue
            vs = v.get("videos", {})
            for boyut in ("large", "medium"):
                f = vs.get(boyut)
                if f and f.get("url") and f.get("height", 0) >= 720:
                    adaylar.append(f["url"])
                    break
        if adaylar:
            random.Random(tohum).shuffle(adaylar)
            with requests.get(adaylar[0], stream=True, timeout=120) as d:
                d.raise_for_status()
                with open(hedef, "wb") as fh:
                    for parca in d.iter_content(1 << 20):
                        fh.write(parca)
            return
    raise RuntimeError("Pixabay'da uygun video bulunamadi: " + sorgu)


def klip_indir(sorgu, tohum, hedef):
    if MOCK:
        run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"testsrc2=size={W}x{H}:rate=30:duration=8",
             "-pix_fmt", "yuv420p", str(hedef)])
        return
    if not KEY and PIXABAY:
        return klip_pixabay(sorgu, tohum, hedef)
    import requests
    for q in (sorgu, "dark night fog"):
        r = requests.get("https://api.pexels.com/videos/search", headers={"Authorization": KEY},
                         params={"query": q, "orientation": "portrait", "size": "medium", "per_page": 15}, timeout=30)
        r.raise_for_status()
        adaylar = []
        for v in r.json().get("videos", []):
            if v.get("duration", 0) < 5:
                continue
            dosyalar = [f for f in v["video_files"] if f.get("file_type") == "video/mp4" and f.get("width") and f.get("height")
                        and f["height"] > f["width"] and f["height"] >= 1280]
            if dosyalar:
                f = min(dosyalar, key=lambda f: abs(f["height"] - 1920))
                adaylar.append(f["link"])
        if adaylar:
            random.Random(tohum).shuffle(adaylar)
            with requests.get(adaylar[0], stream=True, timeout=120) as d:
                d.raise_for_status()
                with open(hedef, "wb") as fh:
                    for parca in d.iter_content(1 << 20):
                        fh.write(parca)
            return
    raise RuntimeError("Pexels'te uygun video bulunamadi: " + sorgu)


# ---------------- Altyazi (ASS) ----------------
def ass_zaman(t):
    return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"


def altyazi_yaz(satirlar, baslar, konusma, sureler, yol):
    ust = ("[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\nWrapStyle: 0\n\n"
           "[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
           "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, "
           "MarginL, MarginR, MarginV, Encoding\n"
           "Style: Ana,DejaVu Sans,82,&H00FFFFFF,&H000000FF,&H00000000,&H90000000,-1,0,0,0,100,100,0,0,1,7,3,5,100,100,0,1\n\n"
           "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")
    olaylar = []
    for i, metin in enumerate(satirlar):
        kelimeler = metin.split()
        agirlik = [len(k) + 1 for k in kelimeler]
        toplam = sum(agirlik)
        gecen = 0
        zamanlar = []
        for k in range(len(kelimeler)):
            zamanlar.append(baslar[i] + 0.05 + gecen / toplam * konusma[i] * 0.92)
            gecen += agirlik[k]
        son = baslar[i] + sureler[i]
        for k in range(len(kelimeler)):
            bitis = zamanlar[k + 1] if k + 1 < len(kelimeler) else son
            onceki = " ".join(kelimeler[:k])
            simdi = kelimeler[k]
            kalan = " ".join(kelimeler[k + 1:])
            txt = "{\\an5\\pos(540,1180)}" + (onceki + " " if onceki else "") + "{\\c&H5AD6FF&}" + simdi + "{\\c&HFFFFFF&}"
            if kalan:
                txt += " {\\alpha&HFF&}" + kalan
            olaylar.append(f"Dialogue: 0,{ass_zaman(zamanlar[k])},{ass_zaman(bitis)},Ana,,0,0,0,,{txt}")
    Path(yol).write_text(ust + "\n".join(olaylar) + "\n", encoding="utf-8")


# ---------------- Ana akis ----------------
def main():
    konular = json.load(open("konular.json", encoding="utf-8"))
    bugun = datetime.date.today()
    sira = (bugun - BASLANGIC).days % len(konular)
    if len(sys.argv) > 1:
        sira = int(sys.argv[1]) % len(konular)
    konu = konular[sira]
    print("Konu:", konu["baslik"])
    CIKTI.mkdir(exist_ok=True); GECICI.mkdir(exist_ok=True)

    satirlar = konu["satirlar"]
    sesler, sureler_konusma = [], []
    for i, s in enumerate(satirlar):
        p = GECICI / f"ses{i}.mp3"
        seslendir(s, p)
        sesler.append(p)
        sureler_konusma.append(sure(p))
    sureler = [k + BOSLUK for k in sureler_konusma]
    baslar, t = [], ON
    for s in sureler:
        baslar.append(t); t += s
    toplam = t + SON

    # video parcalari: 2 satir = 1 klip
    gruplar = [(0, 2), (2, 4), (4, 6)]
    parcalar = []
    for gi, (a, b) in enumerate(gruplar):
        klip = GECICI / f"klip{gi}.mp4"
        klip_indir(konu["sorgu"][gi % len(konu["sorgu"])], bugun.toordinal() * 10 + gi, klip)
        bas = 0 if gi > 0 else 0
        bitis = (baslar[b] if b < len(satirlar) else toplam)
        baslangic = 0.0 if gi == 0 else baslar[a]
        uzunluk = bitis - baslangic
        cikis = GECICI / f"parca{gi}.mp4"
        filtre = (f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps=30,"
                  "eq=saturation=0.55:brightness=-0.12:contrast=1.1,colorbalance=bs=0.12:bm=0.06,vignette=PI/4,setsar=1")
        run(["ffmpeg", "-y", "-loglevel", "error", "-stream_loop", "-1", "-i", str(klip), "-t", f"{uzunluk:.3f}",
             "-vf", filtre, "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p", str(cikis)])
        parcalar.append(cikis)
    liste = GECICI / "liste.txt"
    liste.write_text("".join(f"file '{p.name}'\n" for p in parcalar), encoding="utf-8")
    run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(liste), "-c", "copy", str(GECICI / "video.mp4")])

    altyazi_yaz(satirlar, baslar, sureler_konusma, sureler, GECICI / "altyazi.ass")

    T = f"{toplam:.2f}"
    girdiler = ["-i", str(GECICI / "video.mp4"),
                "-f", "lavfi", "-t", T, "-i", "sine=frequency=55",
                "-f", "lavfi", "-t", T, "-i", "sine=frequency=82.5",
                "-f", "lavfi", "-t", T, "-i", "anoisesrc=color=pink:amplitude=0.05"]
    fc = ("[1:a]volume=0.5[a];[2:a]volume=0.22,tremolo=f=0.3:d=0.6[b];[3:a]lowpass=f=500,volume=0.5[c];"
          f"[a][b][c]amix=inputs=3:normalize=0,volume=0.35,afade=t=in:d=1,afade=t=out:st={toplam - 1:.2f}:d=1[amb]")
    etik = []
    for i, p in enumerate(sesler):
        girdiler += ["-i", str(p)]
        ms = int(baslar[i] * 1000)
        fc += f";[{4 + i}:a]adelay={ms}|{ms},volume=1.5[v{i}]"
        etik.append(f"[v{i}]")
    fc += f";{''.join(etik)}amix=inputs={len(sesler)}:normalize=0[ses];[amb][ses]amix=inputs=2:normalize=0:duration=first[son]"
    fc += f";[0:v]ass={GECICI / 'altyazi.ass'}:fontsdir={FONTDIR}[v]"
    run(["ffmpeg", "-y", "-loglevel", "error"] + girdiler + ["-filter_complex", fc, "-map", "[v]", "-map", "[son]",
         "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
         "-t", T, "-movflags", "+faststart", str(CIKTI / "video.mp4")])

    (CIKTI / "aciklama.txt").write_text(konu["aciklama"] + "\n\n" + konu["etiket"] + "\n", encoding="utf-8")
    print("Bitti:", CIKTI / "video.mp4", f"{toplam:.1f} sn")


if __name__ == "__main__":
    main()
