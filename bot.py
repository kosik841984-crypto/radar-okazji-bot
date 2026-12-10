import os
import feedparser
import requests

TOKEN = os.environ["BOT_TOKEN"].strip()
CHAT_ID = "-1005833104580"
RSS_URL = "https://www.pepper.pl/rss/hot"
SENT_FILE = "wyslane.txt"

if os.path.exists(SENT_FILE):
    with open(SENT_FILE, "r", encoding="utf-8") as f:
        wyslane = set(f.read().splitlines())
else:
    wyslane = set()

feed = feedparser.parse(RSS_URL)
nowe_wpisy = 0

for entry in feed.entries[:3]:
    link = entry.link
    tytul = entry.title

    if link in wyslane:
        continue

    wiadomosc = (
        f"🔥 <b>{tytul}</b>\n\n"
        f"👉 <a href='{link}'>Zobacz okazję tutaj</a>"
    )

    resp = requests.post(
        f"https://api.telegram.org/bot{TOKEN}/sendMessage",
        json={
            "chat_id": CHAT_ID,
            "text": wiadomosc,
            "parse_mode": "HTML",
        },
        timeout=15,
    )

    if resp.ok:
        wyslane.add(link)
        nowe_wpisy += 1

with open(SENT_FILE, "w", encoding="utf-8") as f:
    f.write("\n".join(wyslane))

print(f"Gotowe. Opublikowano nowych okazji: {nowe_wpisy}")
