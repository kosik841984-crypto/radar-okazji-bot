# KRIS Market Radar
Harmonogram dotychczasowego run_bot.yml. Uruchomienie lokalne python bot.py tylko odczytuje publiczne źródła. Testy: python -m unittest. Bez zakupów.
Kanały społecznościowe nie gwarantują możliwości dostawy do Polski. OzBargain podaje ceny australijskie. Ogłoszenia syndyka oraz wiadomości Akiba to tropy bez automatycznej licytacji. OLX i Kleinanzeigen nie są pobierane bezpośrednio.

## Wycena
Cennik w parts.py jest roboczym scenariuszem, bez gwarancji odsprzedaży. Składowe bez jednoznacznego dopasowania liczone za 0 zł. Założenia w PLN: transport według waluty, bufor kursowy, rezerwa importowa, 8% obsługi sprzedaży, 8% ryzyka, 90 zł pracy, 20 zł pakowania i wysyłki na część. Weryfikuj każdą kwotę. Wynik automatyczny przed podatkami sprzedawcy. Nie traktuj go jako zysku netto. Nowe alerty PC wymagają co najmniej 150 zł i 20% wyniku na kosztach, powyżej 1000 zł także dodatniego wariantu stresowego. Wyceny są przechowywane w publicznym wyslane.txt wyłącznie dla publicznych wpisów. Dane ręczne pozostają lokalne.

## Import prywatny
python parts.py /ścieżka/poza/repo/oferty.json
Przykład syntetyczny (podstaw rzeczywiste wartości i adres bez parametrów sesji):
[{"url":"https://www.olx.pl/example","title":"Komputer Ryzen 5 5600 RTX 3060 12GB 32 GB DDR4 1TB SSD B550","price":600,"currency":"PLN","rate":1,"costs":{"premium":0,"freight":25,"import_pln":0,"other":0,"tax":0}}]
price w walucie aukcji, rate w PLN na jednostkę, premium jako ułamek. freight, import_pln, other i tax w złotych. Jeśli nie znasz podatku, pomiń tax. W aukcjach podaj opłaty jawnie. Import nie wysyła nic na Telegram.

Wyłączono kanał AliExpress i import CNY. Filtr pomija rozpoznane chińskie platformy i wysyłkę z Chin lub Hongkongu również w kanałach pośrednich. Brak danych o kraju wymaga sprawdzenia przed zakupem.
