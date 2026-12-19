import unittest
from unittest.mock import patch
from tempfile import TemporaryDirectory
import bot

class Radar(unittest.TestCase):
    def test_prices(self):
        for raw,cur,n in [('1 000,50zł','PLN',1000.5),('1.234,00€','EUR',1234),('$299.99','USD',299.99),('£34','GBP',34),('123€ 40€','EUR',None)]:
            self.assertEqual(bot.price(raw,cur),n)
    def test_filters(self):
        for t in ['RTX 3060 Ti 12GB','uszkodzona RTX 3060 12GB','Laptop DDR5 32GB','Ryzen 5 5600X','DDR4 ECC 32GB','perfume']:
            self.assertIsNone(bot.match(t))
        self.assertEqual(bot.match('ASUS RTX 3060 12GB')[1],700)
    def test_trend(self):
        self.assertIsNone(bot.trend({},20))
        self.assertEqual(bot.trend({str(d):100 if d<14 else 130 for d in range(21)},20),30)
    def test_pipeline(self):
        i=bot.ET.fromstring('<item xmlns:p="http://www.pepper.com/rss"><title>RTX 3060 12GB</title><link>https://www.pepper.pl/test</link><p:merchant price="590zł"/><pubDate>Sat, 19 Dec 2026 10:00:00 +0100</pubDate></item>')
        now=int(bot.parsedate_to_datetime(i.findtext('pubDate')).timestamp())
        self.assertEqual(bot.candidate('pepper.pl',i,{'PLN':1},now)['total'],645)
        i.find('link').text='https://www.pepper.pl.example.org/'
        self.assertIsNone(bot.candidate('pepper.pl',i,{'PLN':1},now))
    def test_persistence(self):
        with TemporaryDirectory() as d,patch.object(bot,'STATE',bot.Path(d)/'state'), patch.object(bot,'send') as send,patch.object(bot,'get',return_value=b'[]'),patch.object(bot,'read',return_value=[('pepper.pl',None)]),patch.object(bot,'candidate') as match:
            bot.STATE.write_text('{"history":{},"sent":{},"launch":true}')
            match.return_value=dict(stamp=bot.dt.datetime.now().timestamp(),link='https://www.pepper.pl/item',name='GPU',source='pepper.pl',raw='500zł',pln=500,total=555,limit=700)
            bot.run(True)
            bot.run(True)
            self.assertEqual(send.call_count,1)
if __name__=='__main__':unittest.main()
