name: Generator rolki wideo

on:
  schedule:
    - cron: "0 16 * * *"
  workflow_dispatch:

jobs:
  build-reel:
    runs-on: ubuntu-latest
    steps:
      - name: Pobierz repozytorium
        uses: actions/checkout@v4

      - name: Zainstaluj Pythona i FFmpeg
        uses: actions/setup-python@v5
        with:
          python-version: "3.11"

      - name: Zainstaluj ffmpeg na runnerze
        run: sudo apt-get update && sudo apt-get install -y ffmpeg

      - name: Zainstaluj zależności Pythona
        run: pip install -r requirements.txt

      - name: Wygeneruj i wyślij rolkę
        env:
          BOT_TOKEN: ${{ secrets.BOT_TOKEN }}
          REEL_CHAT_ID: ${{ secrets.REEL_CHAT_ID }}
        run: python rolka.py
