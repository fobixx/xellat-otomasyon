"""cikti/video.mp4 dosyasini Instagram'da Reels olarak paylasir."""
import json, os, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

API = "https://graph.instagram.com"


def istek(yol, veri, post=False):
    q = urllib.parse.urlencode(veri)
    r = (urllib.request.Request(f"{API}/{yol}", data=q.encode()) if post
         else urllib.request.Request(f"{API}/{yol}?{q}"))
    r.add_header("Authorization", "Bearer " + os.environ["IG_TOKEN"].strip())
    try:
        with urllib.request.urlopen(r, timeout=60) as cevap:
            return json.load(cevap)
    except urllib.error.HTTPError as e:
        sys.exit(f"Instagram hatasi {e.code}: {e.read().decode()}")


aciklama = Path("cikti/aciklama.txt").read_text(encoding="utf-8")
kutu = istek("me/media", {"media_type": "REELS", "video_url": os.environ["VIDEO_URL"],
                          "caption": aciklama}, post=True)["id"]
for _ in range(60):
    durum = istek(kutu, {"fields": "status_code,status"})
    if durum.get("status_code") == "FINISHED":
        break
    if durum.get("status_code") in ("ERROR", "EXPIRED"):
        sys.exit(f"Video islenemedi: {durum}")
    time.sleep(10)
else:
    sys.exit("Video 10 dakikada islenmedi.")
istek("me/media_publish", {"creation_id": kutu}, post=True)
print("Paylasildi.")
