import unittest
import parts
import bot

PC='Gaming PC Ryzen 5 5600 RTX 3060 12GB 32 GB DDR4 1TB SSD B550'
class Sell(unittest.TestCase):
    def test_no_cn(self):
        for text in ['AliExpress', 'Wysyłka z Chin', 'Versand aus China', 'Hong Kong', '中国', 'CN', 'Temu', 'https://x.cn/', 'Alibaba']:
            self.assertTrue(parts.excluded(text),text)
        self.assertFalse(parts.excluded('Allegro 3 dni temu', 'Amazon Japonia'))
        self.assertFalse(any('aliexpress' in p for h,p in bot.FEEDS))
        with self.assertRaises(ValueError):
            parts.imported(dict(url='https://allegro.pl/test',title=PC,price=600,currency='PLN',rate=1,origin='China'))
    def test_block_indirect(self):
        for tag in ['<merchant name="AliExpress"/>','<description>Ships from China</description>','<link>https://x.org/%61liexpress.com</link>']:
            self.assertTrue(parts.blocked_item(bot.ET.fromstring('<item><title>RTX 3060</title>'+tag+'</item>')))
    def test_components(self):
        self.assertEqual(parts.parts(PC),{'3060':740,'5600':210,'DDR4 32GB':448,'SSD 1TB':110,'b550':140})
        for bad in ['Uszkodzony '+PC, PC+' RTX 5070',PC.replace('12GB','8GB'),'Laptop '+PC]:
            self.assertFalse(parts.parts(bad))
    def test_cost(self):
        x=parts.estimate({'gpu':1000},400,'PLN',1,freight=40,premium=.1,import_pln=30,other=10,fee=.08,returns=.08,labor=50,tax=20)
        self.assertAlmostEqual(x['profit'],230)
        self.assertAlmostEqual(x['downside'],62)
    def test_import(self):
        row=dict(url='https://syndykaukcje.pl/ogloszenia/test/',title=PC,price=600,currency='PLN',rate=1)
        with self.assertRaises(ValueError):parts.imported(row)
        for host in ['www.olx.pl','allegro.pl','www.kleinanzeigen.de','auctions.yahoo.co.jp']:
            row['url']='https://'+host+'/example'
            self.assertIn('wynik',parts.imported(row))
        row['price']=5001
        with self.assertRaises(ValueError):parts.imported(row)
    def test_alert(self):
        i=bot.ET.fromstring('<item xmlns:p="http://www.pepper.com/rss"><title>'+PC+'</title><link>https://www.pepper.pl/test</link><p:merchant name="Allegro" price="600zł"/><pubDate>Sat, 19 Dec 2026 10:00:00 +0100</pubDate></item>')
        now=int(bot.parsedate_to_datetime(i.findtext('pubDate')).timestamp())
        result=bot.candidate('pepper.pl',i,{'PLN':1},now)
        self.assertIn('Allegro',result['source'])
        self.assertAlmostEqual(result['calc']['profit'],1648*.84-625-190)
    def test_delivery(self):
        from unittest.mock import patch
        from tempfile import TemporaryDirectory
        import datetime as dt
        i=bot.ET.fromstring('<item xmlns:p="http://www.pepper.com/rss"><title>'+PC+'</title><link>https://www.pepper.pl/test</link><p:merchant name="Allegro" price="600zł"/><pubDate>Sat, 19 Dec 2026 10:00:00 +0100</pubDate></item>')
        from email.utils import format_datetime
        i.find('pubDate').text=format_datetime(dt.datetime.now(dt.timezone.utc))
        with TemporaryDirectory() as d,patch.object(bot,'STATE',bot.Path(d)/'state'), patch.object(bot,'send') as send,patch.object(bot,'get',return_value=b'<rss/>'),patch.object(bot,'read',return_value=[('pepper.pl',i)]):
            bot.STATE.write_text('{"history":{},"sent":{},"launch":true}')
            bot.run(True)
            bot.run(True)
            self.assertEqual(send.call_count,1)
            self.assertIn('wynik +569',send.call_args.args[0])
            self.assertIn('20% taniej',send.call_args.args[0])
