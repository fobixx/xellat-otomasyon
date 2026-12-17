"""cikti/video.mp4 dosyasini Instagram'da Reels olarak paylasir."""
import json, os, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

API = "https://graph.facebook.com"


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


def hesap_bul():
    """Anahtarin gorebildigi Facebook Sayfasina bagli Instagram hesabi."""
    sayfalar = istek("me/accounts", {"fields": "instagram_business_account"}).get("data", [])
    hesaplar = [s["instagram_business_account"]["id"] for s in sayfalar if s.get("instagram_business_account")]
    if len(hesaplar) != 1:
        sys.exit(f"Tek bir Instagram hesabi bulunmali, bulunan: {len(hesaplar)}")
    return hesaplar[0]


IG = hesap_bul()
aciklama = Path("cikti/aciklama.txt").read_text(encoding="utf-8")
kutu = istek(f"{IG}/media", {"media_type": "REELS", "video_url": os.environ["VIDEO_URL"],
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
istek(f"{IG}/media_publish", {"creation_id": kutu}, post=True)
print("Paylasildi.")
