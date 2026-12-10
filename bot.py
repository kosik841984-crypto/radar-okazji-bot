import html
import os
import re
from urllib.parse import quote
import feedparser
import requests

TOKEN = os.environ["BOT_TOKEN"].strip()
CHAT_ID = "-1005833104580"
CHANNEL_HANDLE = "@radar_okazji_pl"
RSS_URL = "https://www.pepper.pl/rss/hot"
SENT_FILE = "wyslane.txt"
MAX_POSTS_PER_RUN = 3
MAX_HISTORY = 500


def wczytaj_wyslane(sciezka: str) -> list[str]:
    if not os.path.exists(sciezka):
        return []
    with open(sciezka, "r", encoding="utf-8") as f:
        return [linia.strip() for linia in f if linia.strip()]


def zapisz_wyslane(sciezka: str, linki: list[str]) -> None:
    przyciete = linki[-MAX_HISTORY:]
    with open(sciezka, "w", encoding="utf-8") as f:
        f.write("\n".join(przyciete) + ("\n" if przyciete else ""))


def wykryj_kategorie(tekst: str) -> tuple[str, str]:
    t = tekst.lower()
    kategorie = [
        ("💻", "#Elektronika", ["laptop", "smartfon", "iphone", "samsung", "ssd", "rtx", "ryzen", "monitor", "słuchawki", "tv", "telewizor", "ładowarka", "powerbank", "router"]),
        ("🎮", "#Gaming", ["ps5", "xbox", "nintendo", "switch", "steam", "gra ", "gry ", "pad ", "kontroler", "klawiatura", "mysz"]),
        ("🛠️", "#DomINarzedzia", ["wiertarka", "wkrętarka", "szlifierka", "bosch", "makita", "dewalt", "parkside", "narzędzia", "odkurzacz", "ekspres", "air fryer", "karcher"]),
        ("🚗", "#Motoryzacja", ["olej", "wycieraczki", "akumulator", "opony", "samochod", "auto", "interfejs", "obd", "kompresor"]),
        ("🛒", "#ZakupyIDom", ["kawa", "kapsułki", "proszek", "żel", "biedronka", "lidl", "allegro", "amazon", "zestaw"]),
    ]
    for ikona, tag, slowa in kategorie:
        if any(s in t for s in slowa):
            return ikona, tag
    return "🔥", "#OkazjaDnia"


def wyciagnij_cene(tytul: str) -> str | None:
    dopasowania = re.findall(
        r"(\d+(?:[.,]\d{1,2})?\s?(?:zł|pln|eur|€|\$)|-\s?\d{1,2}%|za darmo|0\s?zł)",
        tytul,
        flags=re.IGNORECASE,
    )
    if not dopasowania:
        return None
    unikalne = list(dict.fromkeys(d.strip() for d in dopasowania))
    return " | ".join(unikalne[:2])


def wyczysc_opis(surowy_opis: str, limit: int = 160) -> str:
    bez_tagow = re.sub(r"<[^>]+>", " ", surowy_opis or "")
    bez_tagow = html.unescape(bez_tagow)
    bez_tagow = re.sub(r"\s+", " ", bez_tagow).strip()
    if len(bez_tagow) <= limit:
        return bez_tagow
    return bez_tagow[: limit - 1].rsplit(" ", 1)[0] + "…"


def zbuduj_link_docelowy(link: str) -> str:
    # Miejsce na przyszłą podmianę na link afiliacyjny (np. przez sieć partnerską)
    return link


def main() -> None:
    wyslane_lista = wczytaj_wyslane(SENT_FILE)
    wyslane_set = set(wyslane_lista)

    feed = feedparser.parse(RSS_URL)
    nowe_wpisy = 0

    for entry in feed.entries[:10]:
        if nowe_wpisy >= MAX_POSTS_PER_RUN:
            break

        link = getattr(entry, "link", "").strip()
        tytul_raw = getattr(entry, "title", "").strip()
        opis_raw = getattr(entry, "summary", "") or getattr(entry, "description", "")

        if not link or not tytul_raw or link in wyslane_set:
            continue

        link_docelowy = zbuduj_link_docelowy(link)
        ikona, hashtag = wykryj_kategorie(f"{tytul_raw} {opis_raw}")
        cena_info = wyciagnij_cene(tytul_raw)
        zajawka = wyczysc_opis(opis_raw)

        tytul_bezpieczny = html.escape(tytul_raw)
        zajawka_bezpieczna = html.escape(zajawka)

        linie = [f"{ikona} <b>{tytul_bezpieczny}</b>"]
        if cena_info:
            linie.append(f"💰 <b>Cena / rabat:</b> {html.escape(cena_info)}")
        if zajawka_bezpieczna and zajawka_bezpieczna.lower() != tytul_bezpieczny.lower():
            linie.append(f"📝 {zajawka_bezpieczna}")
        linie.append(f"\n{hashtag} • {CHANNEL_HANDLE}")

        wiadomosc = "\n".join(linie)

        share_url = (
            f"https://t.me/share/url?url={quote(link_docelowy, safe='')}"
            f"&text={quote(f'{ikona} {tytul_raw}', safe='')}"
        )

        reply_markup = {
            "inline_keyboard": [
                [
                    {
                        "text": "🛒 Otwórz okazję",
                        "url": link_docelowy,
                    },
                    {
                        "text": "📤 Wyślij znajomemu",
                        "url": share_url,
                    },
                ]
            ]
        }

        resp = requests.post(
            f"https://api.telegram.org/bot{TOKEN}/sendMessage",
            json={
                "chat_id": CHAT_ID,
                "text": wiadomosc,
                "parse_mode": "HTML",
                "disable_web_page_preview": False,
                "reply_markup": reply_markup,
            },
            timeout=15,
        )

        if resp.ok:
            wyslane_set.add(link)
            wyslane_lista.append(link)
            nowe_wpisy += 1
        else:
            print(f"Błąd Telegrama ({resp.status_code}): {resp.text}")

    zapisz_wyslane(SENT_FILE, wyslane_lista)
    print(f"Gotowe. Opublikowano nowych okazji: {nowe_wpisy}")


if __name__ == "__main__":
    main()
