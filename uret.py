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
BOSLUK, ON, SON = 0.15, 0.3, 1.0


def run(cmd):
    subprocess.check_call(cmd)


def sure(path):
    o = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)])
    return float(o.decode().strip())


# ---------------- Seslendirme ----------------
async def _edge(text, path):
    import edge_tts
    c = edge_tts.Communicate(text, SES, rate="+12%", pitch="-4Hz")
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


# ---------------- Klon ses (XTTS) ----------------
KLON_PERDE = 1.03   # 1.0 = ayni, >1 biraz ince
KLON_HIZ = 1.15     # 1.0 = ayni hiz, >1 daha hizli
CILA = ("highpass=f=70,lowpass=f=11000,equalizer=f=3500:t=q:w=1.2:g=-2,"
        "acompressor=threshold=-20dB:ratio=3:attack=15:release=200")


def klon_dene(satirlar, yollar):
    """Hepsi klonla okunur ya da hic biri: basarisizsa False doner (Ahmet sesine geri dusulur)."""
    if MOCK or os.environ.get("KLON") != "1" or not Path("ornek_ses.wav").exists():
        return False
    try:
        os.environ["COQUI_TOS_AGREED"] = "1"
        from TTS.api import TTS
        tts = TTS("tts_models/multilingual/multi-dataset/xtts_v2", gpu=False)
        for s, p in zip(satirlar, yollar):
            ham = GECICI / (p.stem + "_ham.wav")
            tts.tts_to_file(text=s, speaker_wav="ornek_ses.wav", language="tr", file_path=str(ham),
                            temperature=0.55, top_k=30, top_p=0.8, repetition_penalty=5.0, speed=1.0)
            perde = f"asetrate=24000*{KLON_PERDE},aresample=24000,atempo={KLON_HIZ / KLON_PERDE:.4f},"
            run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(ham), "-af", perde + CILA,
                 "-ar", "44100", "-c:a", "libmp3lame", "-b:a", "160k", str(p)])
        print("Klon ses kullanildi")
        return True
    except Exception as e:
        print("Klon ses olmadi, Ahmet sesine donuluyor:", type(e).__name__, e)
        return False


# ---------------- Video klipleri ----------------
GECIS = 0.4          # klipler arasi yumusak gecis (saniye)
KLIP_HEDEF = 5.0     # her klip yaklasik kac saniye gorunsun
UYKU_SORGU = ["sleeping person night", "bedroom night dark", "moon clouds night", "dark hallway",
              "window curtain night", "alarm clock night", "person lying in bed", "city night window"]
GENEL_SORGU = ["moon clouds night", "fog forest night", "rain window night", "dark hallway",
               "candle flame dark", "night sky stars", "city night lights", "dark clouds storm"]
YASAK = ["astronaut", "spaceship", "space station", "cartoon", "animation", "christmas",
         "green screen", "subscribe", "logo", "party", "beach", "wedding"]


def pixabay_ara(q):
    import requests
    r = requests.get("https://pixabay.com/api/videos/",
                     params={"key": PIXABAY, "q": q, "per_page": 30, "safesearch": "true"}, timeout=30)
    r.raise_for_status()
    sonuc = []
    for v in r.json().get("hits", []):
        if v.get("duration", 0) < 4:
            continue
        etiket = v.get("tags", "").lower()
        for boyut in ("large", "medium"):
            f = v.get("videos", {}).get(boyut)
            if f and f.get("url") and f.get("height", 0) >= 720:
                sonuc.append((v["id"], f["url"], etiket))
                break
    return sonuc


def pexels_ara(q):
    import requests
    r = requests.get("https://api.pexels.com/videos/search", headers={"Authorization": KEY},
                     params={"query": q, "orientation": "portrait", "size": "medium", "per_page": 15}, timeout=30)
    r.raise_for_status()
    sonuc = []
    for v in r.json().get("videos", []):
        if v.get("duration", 0) < 4:
            continue
        dosyalar = [f for f in v["video_files"] if f.get("file_type") == "video/mp4" and f.get("width")
                    and f.get("height") and f["height"] > f["width"] and f["height"] >= 1280]
        if dosyalar:
            f = min(dosyalar, key=lambda f: abs(f["height"] - 1920))
            sonuc.append((v["id"], f["link"], v.get("url", "").lower().replace("-", " ")))
    return sonuc


def indir(url, hedef):
    import requests
    with requests.get(url, stream=True, timeout=120) as d:
        d.raise_for_status()
        with open(hedef, "wb") as fh:
            for parca in d.iter_content(1 << 20):
                fh.write(parca)


def klipleri_indir(konu, adet, tohum):
    if MOCK:
        yollar = []
        for i in range(adet):
            p = GECICI / f"klip{i}.mp4"
            run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                 f"testsrc2=size={W}x{H}:rate=30:duration=5", "-pix_fmt", "yuv420p", str(p)])
            yollar.append(p)
        return yollar
    ara = pexels_ara if KEY else pixabay_ara
    baslik = konu["baslik"].lower()
    uyku = any(k in baslik for k in ("uyku", "uyur", "r\u00fcya", "kabus", "k\u00e2bus"))
    sorgular = list(dict.fromkeys(list(konu["sorgu"]) + (UYKU_SORGU if uyku else GENEL_SORGU)))
    rng = random.Random(tohum)
    havuz = []
    for q in sorgular:
        try:
            bulunan = ara(q)
        except Exception as e:
            print("arama hatasi:", q, type(e).__name__)
            continue
        # alakasiz sonuclari ele; arama kelimesiyle etiketi uyusanlar one gecsin
        bulunan = [x for x in bulunan if not any(y in x[2] and y not in q.lower() for y in YASAK)]
        rng.shuffle(bulunan)
        bulunan.sort(key=lambda x: -sum(k in x[2] for k in q.lower().split()))
        havuz.append((q, bulunan))
    yollar, kullanilan = [], set()
    while len(yollar) < adet and any(liste for _, liste in havuz):
        for q, liste in havuz:          # her turda her aramadan bir klip
            while liste and len(yollar) < adet:
                kimlik, url, _ = liste.pop(0)
                if kimlik in kullanilan:
                    continue
                kullanilan.add(kimlik)
                p = GECICI / f"klip{len(yollar)}.mp4"
                try:
                    indir(url, p)
                except Exception as e:
                    print("indirme hatasi:", type(e).__name__)
                    continue
                yollar.append(p)
                print("klip", len(yollar), "->", q)
                break
    if not yollar:
        raise RuntimeError("Uygun video bulunamadi")
    return yollar


def goruntu_yap(klipler, adet, toplam, cikis):
    uzunluk = (toplam + (adet - 1) * GECIS) / adet
    filtre = (f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps=30,"
              "scale=1620:2880,eq=saturation=0.55:brightness=-0.08:contrast=1.1,colorbalance=bs=0.12:bm=0.06,vignette=PI/4")
    parcalar = []
    for i in range(adet):
        p = GECICI / f"parca{i}.mp4"
        # kamera hareketi: yaklas, uzaklas, saga kay, sola kay
        o = f"min(on/{max(1, round((uzunluk + 0.1) * 30))},1)"
        z, x = [(f"1+0.18*{o}", "(iw-iw/zoom)/2"), (f"1.18-0.18*{o}", "(iw-iw/zoom)/2"),
                ("1.18", f"(iw-iw/zoom)*{o}"), ("1.18", f"(iw-iw/zoom)*(1-{o})")][i % 4]
        hareket = f",zoompan=z='{z}':x='{x}':y='(ih-ih/zoom)/2':d=1:s={W}x{H}:fps=30,setsar=1"
        run(["ffmpeg", "-y", "-loglevel", "error", "-stream_loop", "-1", "-i", str(klipler[i % len(klipler)]),
             "-t", f"{uzunluk + 0.1:.3f}", "-vf", filtre + hareket, "-an", "-c:v", "libx264", "-preset", "veryfast",
             "-crf", "21", "-pix_fmt", "yuv420p", str(p)])
        parcalar.append(p)
    girdiler, fc, onceki = [], [], "[0:v]"
    for p in parcalar:
        girdiler += ["-i", str(p)]
    for i in range(1, adet):
        fc.append(f"{onceki}[{i}:v]xfade=transition=fade:duration={GECIS}:offset={i * (uzunluk - GECIS):.3f}[x{i}]")
        onceki = f"[x{i}]"
    run(["ffmpeg", "-y", "-loglevel", "error"] + girdiler + ["-filter_complex", ";".join(fc), "-map", onceki,
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p", str(cikis)])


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
    sesler = [GECICI / f"ses{i}.mp3" for i in range(len(satirlar))]
    if not klon_dene(satirlar, sesler):
        for s, p in zip(satirlar, sesler):
            seslendir(s, p)
    sureler_konusma = [sure(p) for p in sesler]
    sureler = [k + BOSLUK for k in sureler_konusma]
    baslar, t = [], ON
    for s in sureler:
        baslar.append(t); t += s
    toplam = t + SON

    # goruntu: yaklasik 5 saniyede bir yeni klip
    adet = max(2, round(toplam / KLIP_HEDEF))
    klipler = klipleri_indir(konu, adet, bugun.toordinal())
    goruntu_yap(klipler, adet, toplam, GECICI / "video.mp4")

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