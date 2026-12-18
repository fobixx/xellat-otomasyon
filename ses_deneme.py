"""ornek_ses.mp3 sesiyle Turkce okuma denemesi: 3 secenek uretir (cikti_ses/)."""
import os, re, subprocess
from pathlib import Path

os.environ["COQUI_TOS_AGREED"] = "1"
from TTS.api import TTS

METIN = ("Uyurken kafanın içinde bir patlama sesi duydun mu? "
         "Buna patlayan kafa sendromu deniyor. "
         "Ses gerçek değil. Beynin uykuya geçerken yanlış alarm veriyor.")
CIKTI = Path("cikti_ses"); CIKTI.mkdir(exist_ok=True)
tts = TTS("tts_models/multilingual/multi-dataset/xtts_v2", gpu=False)
parcalar = []
for i, cumle in enumerate(re.split(r"(?<=[.?!])\s+", METIN)):
    p = CIKTI / f"p{i}.wav"
    tts.tts_to_file(text=cumle, speaker_wav="ornek_ses.mp3", language="tr", file_path=str(p),
                    temperature=0.55, top_k=30, top_p=0.8, repetition_penalty=5.0, speed=1.0)
    parcalar.append(p)
liste = CIKTI / "liste.txt"
liste.write_text("".join(f"file '{p.name}'\n" for p in parcalar))
subprocess.check_call(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-i", str(liste),
                       "-ar", "24000", str(CIKTI / "temel.wav")])
for ad, oran in (("1_aynen", 1.0), ("2_biraz_kalin", 0.97), ("3_biraz_ince", 1.03)):
    # perde degistir, hizi koru
    perde = "anull" if oran == 1.0 else f"asetrate=24000*{oran},aresample=24000,atempo={1/oran:.4f}"
    # cila: dusuk gurultu kes, sertligi al, dengele, ses seviyesini sabitle
    cila = ("highpass=f=70,lowpass=f=11000,equalizer=f=3500:t=q:w=1.2:g=-2,"
            "acompressor=threshold=-20dB:ratio=3:attack=15:release=200,loudnorm=I=-16:TP=-1.5")
    filtre = perde + "," + cila
    subprocess.check_call(["ffmpeg", "-y", "-loglevel", "error", "-i", str(CIKTI / "temel.wav"),
                           "-af", filtre, str(CIKTI / f"{ad}.mp3")])
print("Bitti")
