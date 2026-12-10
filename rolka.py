
import asyncio
import html
import os
import re
import subprocess
import tempfile
import edge_tts
import feedparser
from PIL import Image, ImageDraw, ImageFont
import requests

TOKEN = os.environ["BOT_TOKEN"].strip()
# Najlepiej podać swój prywatny chat_id (np. przez sekret REEL_CHAT_ID), żeby gotowe wideo wpadało do Ciebie, a nie na publiczny kanał
surowy_chat_id = os.environ.get("REEL_CHAT_ID", "").strip()
TARGET_CHAT_ID = surowy_chat_id or "-1005833104580"
CHANNEL_HANDLE = "@radar_okazji_pl"
RSS_URL = "https://www.pepper.pl/rss/hot"
VOICE = "pl-PL-MarekNeural"

WIDTH = 1080
HEIGHT = 1920


def wyciagnij_cene(tytul: str) -> str:
    dopasowania = re.findall(
        r"(\d+(?:[.,]\d{1,2})?\s?(?:zł|pln|eur|€|\$)|-\s?\d{1,2}%|za darmo|0\s?zł)",
        tytul,
        flags=re.IGNORECASE,
    )
    if not dopasowania:
        return "GORĄCA PROMOCJA"
    unikalne = list(dict.fromkeys(d.strip().upper() for d in dopasowania))
    return " • ".join(unikalne[:2])


def wyczysc_do_mowy(tekst: str) -> str:
    tekst = tekst.replace("@radar_okazji_pl", "Radar Okazji PL")
    tekst = tekst.replace("radar_okazji_pl", "Radar Okazji PL")
    tekst = tekst.replace("@", " ")
    tekst = tekst.replace("_", " ")
    tekst = re.sub(r"\s+", " ", tekst).strip()
    return tekst


def zbuduj_tekst_lektora(tytul: str, cena: str) -> str:
    czysty_tytul = re.sub(r"\s+", " ", tytul).strip()
    if cena != "GORĄCA PROMOCJA":
        tekst_lektora = (
            f"Uwaga, ciekawa okazja! {czysty_tytul}. "
            f"Widać tu {cena}. Szczegóły i link wrzuciłem na kanał Radar Okazji PL."
        )
    else:
        tekst_lektora = (
            f"Uwaga, ciekawa okazja! {czysty_tytul}. "
            f"Szczegóły i link wrzuciłem na kanał Radar Okazji PL."
        )
    return wyczysc_do_mowy(tekst_lektora)


async def wygeneruj_glos(tekst: str, sciezka_mp3: str) -> None:
    komunikat = edge_tts.Communicate(tekst, VOICE)
    await komunikat.save(sciezka_mp3)


def pobierz_czcionke(rozmiar: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    sciezki = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        if bold
        else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
        if bold
        else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    for sciezka in sciezki:
        if os.path.exists(sciezka):
            return ImageFont.truetype(sciezka, rozmiar)
    return ImageFont.load_default()


def zawin_tekst(draw: ImageDraw.ImageDraw, tekst: str, font, max_szerokosc: int) -> list[str]:
    slowa = tekst.split()
    linie: list[str] = []
    biezaca = ""

    for slowo in slowa:
        proba = f"{biezaca} {slowo}".strip()
        bbox = draw.textbbox((0, 0), proba, font=font)
        szerokosc = bbox[2] - bbox[0]
        if szerokosc <= max_szerokosc:
            biezaca = proba
        else:
            if biezaca:
                linie.append(biezaca)
            biezaca = slowo

    if biezaca:
        linie.append(biezaca)
    return linie


def wygeneruj_plansze(tytul: str, cena: str, sciezka_png: str) -> None:
    img = Image.new("RGB", (WIDTH, HEIGHT), color=(15, 18, 28))
    draw = ImageDraw.Draw(img)

    # Górny pasek marki
    draw.rectangle([0, 0, WIDTH, 170], fill=(255, 87, 34))
    font_top = pobierz_czcionke(54, bold=True)
    draw.text((60, 52), "RADAR OKAZJI PL", fill=(255, 255, 255), font=font_top)

    # Badge z ceną / rabatem
    font_badge = pobierz_czcionke(68, bold=True)
    draw.rounded_rectangle([60, 270, WIDTH - 60, 410], radius=28, fill=(255, 193, 7))
    draw.text((100, 302), cena[:36], fill=(15, 18, 28), font=font_badge)

    # Główny tytuł okazji
    font_tytul = pobierz_czcionke(62, bold=True)
    linie_tytulu = zawin_tekst(draw, tytul, font_tytul, WIDTH - 120)[:7]
    y = 500
    for linia in linie_tytulu:
        draw.text((60, y), linia, fill=(245, 247, 250), font=font_tytul)
        y += 86

    # Dolne wezwanie do działania
    font_cta_title = pobierz_czcionke(50, bold=True)
    font_cta_sub = pobierz_czcionke(44, bold=False)
    draw.rounded_rectangle([60, HEIGHT - 420, WIDTH - 60, HEIGHT - 140], radius=32, fill=(28, 35, 52))
    draw.text((100, HEIGHT - 375), "Pełny link i szczegóły na Telegramie:", fill=(144, 202, 249), font=font_cta_title)
    draw.text((100, HEIGHT - 280), CHANNEL_HANDLE, fill=(255, 255, 255), font=font_cta_title)
    draw.text((100, HEIGHT - 210), "TikTok • Reels • Shorts", fill=(180, 190, 210), font=font_cta_sub)

    img.save(sciezka_png)


def dlugosc_audio_sekundy(sciezka_mp3: str) -> float:
    wynik = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            sciezka_mp3,
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return max(4.0, float(wynik.stdout.strip()) + 0.8)


def zloz_wideo(sciezka_png: str, sciezka_mp3: str, sciezka_mp4: str) -> None:
    czas = dlugosc_audio_sekundy(sciezka_mp3)
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-loop",
            "1",
            "-i",
            sciezka_png,
            "-i",
            sciezka_mp3,
            "-t",
            f"{czas:.2f}",
            "-c:v",
            "libx264",
            "-tune",
            "stillimage",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-shortest",
            sciezka_mp4,
        ],
        check=True,
    )


def wyslij_wideo_telegram(sciezka_mp4: str, podpis: str) -> None:
    with open(sciezka_mp4, "rb") as plik_wideo:
        resp = requests.post(
            f"https://api.telegram.org/bot{TOKEN}/sendVideo",
            data={
                "chat_id": TARGET_CHAT_ID,
                "caption": podpis,
                "parse_mode": "HTML",
            },
            files={"video": ("rolka.mp4", plik_wideo, "video/mp4")},
            timeout=60,
        )
    if not resp.ok:
        raise RuntimeError(f"Błąd wysyłania wideo ({resp.status_code}): {resp.text}")


def main() -> None:
    feed = feedparser.parse(RSS_URL)
    if not feed.entries:
        print("Brak wpisów w RSS.")
        return

    pierwszy = feed.entries[0]
    tytul = getattr(pierwszy, "title", "Ciekawa okazja dnia").strip()
    link = getattr(pierwszy, "link", "").strip()
    cena = wyciagnij_cene(tytul)
    tekst_lektora = zbuduj_tekst_lektora(tytul, cena)

    with tempfile.TemporaryDirectory() as tmpdir:
        sciezka_mp3 = os.path.join(tmpdir, "lektor.mp3")
        sciezka_png = os.path.join(tmpdir, "plansza.png")
        sciezka_mp4 = os.path.join(tmpdir, "rolka.mp4")

        asyncio.run(wygeneruj_glos(tekst_lektora, sciezka_mp3))
        wygeneruj_plansze(tytul, cena, sciezka_png)
        zloz_wideo(sciezka_png, sciezka_mp3, sciezka_mp4)

        podpis = (
            f"🎬 <b>Gotowa rolka: {html.escape(tytul)}</b>\n"
            f"🔗 Oryginał: {html.escape(link)}\n"
            f"📢 Kanał: {CHANNEL_HANDLE}"
        )
        wyslij_wideo_telegram(sciezka_mp4, podpis)
        print("Rolka wygenerowana i wysłana na Telegram.")


if __name__ == "__main__":
    main()
