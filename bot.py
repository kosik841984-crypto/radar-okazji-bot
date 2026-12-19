"""KRIS Market Radar. Public feeds only. No purchases."""
import datetime as dt
import json
import os
import re
import statistics
import parts
import urllib.parse as url
import urllib.request as web
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

CHAT_ID = "-1005833104580"
STATE = Path("wyslane.txt")
SOURCES = {
    "pepper.pl": ("PLN", "/rss/new"),
    "mydealz.de": ("EUR", "/rss/new"),
    "dealabs.com": ("EUR", "/rss/new"),
    "chollometro.com": ("EUR", "/rss/new"),
    "hotukdeals.com": ("GBP", "/rss/new"),
    "ozbargain.com.au": ("AUD", "/deals/feed"),
    "slickdeals.net": ("USD", "/newsearch.php?mode=frontpage&searcharea=deals&searchin=first&rss=1")
}
# Conservative screening ceilings, not sale quotes.
RULES = [
    (r"RTX\s*3060(?!\s*Ti).*?12\s*G", "RTX 3060 12 GB", 700),
    (r"RTX\s*4060\s*Ti.*?16\s*G", "RTX 4060 Ti 16 GB", 1450),
    (r"RTX\s*3090(?!\s*Ti).*?24\s*G", "RTX 3090 24 GB", 2300),
    (r"RX\s*6600(?!\s*XT)", "RX 6600", 440),
    (r"RX\s*6700\s*XT", "RX 6700 XT", 650),
    (r"Ryzen\s*7\s*5700X3D", "Ryzen 5700X3D", 700),
    (r"Ryzen\s*7\s*5800X3D", "Ryzen 5800X3D", 900),
    (r"Ryzen\s*5\s*5600\b", "Ryzen 5600", 200),
    (r"Ryzen\s*5\s*7600\b", "Ryzen 7600", 400),
    (r"i5-?12400F\b", "i5-12400F", 240),
    (r"\bB550M?\b", "B550", 180),
]
for tech, limits in [('DDR4',(265,475,850)),('DDR5',(390,740,1350)),('NVMe',(220,400))]:
    for size, limit in zip((1,2) if tech=='NVMe' else (16,32,64), limits):
        unit = 'T' if tech=='NVMe' else 'G'
        RULES.append((rf"(?=.*\b{tech})(?=.*\b{size}\s*{unit}[BO]\b)", f"{tech} {size} {unit}B", limit))

def get(address):
    req=web.Request(address,headers={"User-Agent":"MarketRadar/1.0 RSS"})
    with web.urlopen(req,timeout=10) as r:
        data=r.read(2000001)
        if len(data)>2000000 or b'<!ENTITY' in data:
            raise ValueError()
        return data

def price(raw,cur):
    sign=dict(PLN='zł',EUR='€',GBP='£',AUD='$',USD='$')[cur]
    s=raw.replace('\xa0','').replace(' ','')
    if sign not in s or s.count(sign)!=1:
        return
    s=s.replace(sign,'')
    if re.fullmatch(r'\d{1,3}([.,]\d{3})+[.,]\d{2}',s):
        s=s[:-3].replace(',','').replace('.','')+s[-3:]
    if re.fullmatch(r'\d{1,6}([.,]\d{1,2})?',s):
        return float(s.replace(',','.'))

def match(title):
    if re.search(r'portable|portátil|notebook|mini pc|gaming pc|pc gamer|damaged|defekt|broken|uszkodz|niesprawn|laptop|notebook|refurb|sodimm|so-dimm|ECC|waterblock|cooler|heatsink|obudow|radiator|chłodzen|adapter|enclosure|kühl|case\b|cable|atrap|replica|monthly|/mo\b',title,re.I):
        return
    hits=[(name,limit) for pat,name,limit in RULES if re.search(pat,title,re.I)]
    if len(hits)==1:
        return hits[0]

FEEDS=[(h,v[1]) for h,v in SOURCES.items()]+[
    ('pepper.pl','/rss/grupa/'+p) for p in ('podzespoly-komputerowe','karty-graficzne','procesory')
]+[('mydealz.de','/rss/gruppe/'+p) for p in ('grafikkarten','ssd','arbeitsspeicher','prozessoren')]+[
    ('dealabs.com','/rss/groupe/cartes-graphiques'),('hotukdeals.com','/rss/tag/graphics-card'),
    ('chollometro.com','/rss/categorias/tarjetas-graficas')]

FEEDS += [('mydealz.de','/rss/gruppe/'+x) for x in ('desktop-pc','gaming-pc')]
FEEDS += [('ozbargain.com.au','/deals/'+x+'/feed') for x in ('amazon.co.jp',)]

def read(source):
    host,path=source
    try:
        feed=ET.fromstring(get("https://"+('' if host=='slickdeals.net' else 'www.')+host+path))
        items=feed.findall('.//item')
        print(host,path,len(items))
        for i in items:
            if path.startswith('/deals/') and path.count('/')==3:i.set('radar',path.split('/')[2])
        return [(host,i) for i in items]
    except Exception as exc:
        print(host,path,type(exc).__name__)
        return []

def candidate(host,item,rates,now):
    if parts.blocked_item(item):return
    title=item.findtext('title') or ''
    values=parts.parts(title)
    if not values and re.search(r'gaming[ -]?pc|komputer|desktop|mini[ -]?pc|\bpc\b|portable|barebone|notebook',title,re.I):return
    hit=("PC",5000) if values else match(title)
    if not hit:return
    name,limit=hit
    link=(item.findtext('link') or '').strip()
    u=url.urlsplit(link)
    if u.scheme!='https' or u.netloc not in (host,'www.'+host) or re.search(r'[\s\\]',link):return
    stamp=parsedate_to_datetime(item.findtext('pubDate') or '').timestamp()
    if not 0<=now-stamp<=21*86400:return
    cur=SOURCES[host][0]
    merchant=item.find('{*}merchant')
    raw=merchant.get('price','') if merchant is not None else ''
    if cur in ('USD','AUD'):
        found=re.findall(r'\$[\d,.]+',title)
        if len(found)==1:raw=found[0]
    amount=price(raw,cur)
    if not amount or not re.fullmatch(r"[0-9., €$£zł\xa0]+",raw):return
    pln=amount*rates[cur]
    shop=item.get('radar') or parts.brand(item)
    label=host+(' / '+shop if shop else '')
    if values:
        if now-stamp>7*86400 or pln<300:return
        x=parts.estimate(values,amount,cur,rates[cur])
        return dict(stamp=stamp,name='PC '+next(iter(values)),source=label,link=link,calc=x,total=x['landed'],limit=x['gross'])
    if not limit*.30<=pln<=limit*4:return
    # Screening allowances only. Excludes unknown customs charges.
    total=round(pln*dict(PLN=1,EUR=1.03,GBP=1.28,USD=1.28,AUD=1.28)[cur]+
                dict(PLN=20,EUR=60,GBP=110,USD=150,AUD=200)[cur]+35,2)
    return dict(stamp=stamp,name=name,link=link,source=label,raw=raw,pln=round(pln,2),limit=limit,total=total)

def trend(samples,today):
    old=[v for d,v in samples.items() if 7<=today-int(d)<21]
    new=[v for d,v in samples.items() if 0<=today-int(d)<7]
    if len(old)>=5 and len(new)>=3:
        return round(100*(statistics.median(new)/statistics.median(old)-1))

def message(c,delta):
    change='Za mało danych o trendzie' if delta is None else f'Zmiana mediany minimów w promocjach {delta:+d}% (7 dni vs poprzednie 14)'
    return (f"🔎 KRIS MARKET RADAR • {c['name']}\n{c['source']} • {c['raw']} ≈ {c['pln']:.2f} zł\n"
            f"Z buforem na koszty ≈ {c['total']:.2f} zł • próg filtra {c['limit']} zł\n{change}\n"
            "Do weryfikacji przed zakupem. Sprawdź model, stan, dostawę do Polski, podatki i realną cenę odsprzedaży. Wzrost ceny nie jest pewny.\n"+c['link'])

class NoRedirect(web.HTTPRedirectHandler):
    def redirect_request(self,*args):return None

def send(text):
    try:
        req=web.Request('https://api.telegram.org/bot'+os.environ['BOT_TOKEN']+'/sendMessage',
            data=url.urlencode(dict(chat_id=CHAT_ID,text=text,disable_web_page_preview='true')).encode())
        with web.build_opener(NoRedirect()).open(req,timeout=12) as res:
            if json.load(res)['ok']:return
    except Exception:pass
    raise SystemExit("Telegram failed")

def run(live=False):
    now=int(dt.datetime.now(dt.timezone.utc).timestamp())
    day=now//86400
    raw=STATE.read_text(encoding='utf-8').strip()
    data=json.loads(raw) if raw.startswith('{') else dict(sent={},history={},launch=False)
    rates={'PLN':1}
    try:
        table=json.loads(get('https://api.nbp.pl/api/exchangerates/tables/a/?format=json'))[0]
        if 0<=(dt.datetime.now(dt.timezone.utc).date()-dt.date.fromisoformat(table['effectiveDate'])).days<=5:
            rates.update({r['code']:r['mid'] for r in table['rates']})
    except Exception:pass
    with ThreadPoolExecutor(4) as pool:
        items=sum(pool.map(read,FEEDS),[])
    leads=[]
    if items and isinstance(items[0][1],ET.Element):
        for reader in (parts.scan,parts.japan):
            try:
                rows=list(reader(get))
                print(reader.__name__,len(rows))
                for label,title,link,stamp in rows:
                    if parts.excluded(title,link):continue
                    if re.search(r'laptop|notebook|タブレット|ノート|モニター|wierzytelno|nieruchomo',title,re.I):continue
                    if 0<=now-stamp<86400 and re.search(r'komputer|serwer|karty graficzne|RTX|Ryzen|DDR[45]|NVMe',title,re.I) and re.search(r'komputer|serwer|graficzne|特価|セール|中古',title,re.I):
                        leads.append((label,link))
            except Exception as exc:print(reader.__name__,type(exc).__name__)
    if not items:raise SystemExit('No feeds')
    hist=data['history']
    sent=data['sent']={k:t for k,t in data['sent'].items() if now-t<30*86400}
    offers=[]
    pcs={}
    merchants={}
    blocked=0
    for host,item in items:
        if isinstance(item,ET.Element):
            if parts.blocked_item(item):
                blocked+=1
                continue
            shop=item.get('radar') or parts.brand(item)
            if shop:merchants[shop]=merchants.get(shop,0)+1
        try:c=candidate(host,item,rates,now)
        except (ValueError,TypeError,KeyError,OverflowError):continue
        if not c:continue
        if 'calc' in c:
            x=c['calc']
            pcs[c['link']]=round(x['profit'])
            if (now-c['stamp']<=86400 and x['landed']<=5000 and x['profit']>=150 and x['profit']>=.20*x['cost']
                and (x['landed']<=1000 or x['downside']>0) and c['link'] not in sent and now-sent.get(c['name'],0)>86400):
                offers.append((c,None))
            continue
        series=hist.setdefault(c['source']+' '+c['name'],{})
        key=str(int(c['stamp']//86400))
        series[key]=min(series.get(key,float('inf')),c['pln'])
        if now-c['stamp']>86400:continue
        delta=trend(series,day)
        if c['total']<=c['limit'] and c['total']<=5000 and (c['total']<=1000 or c['total']<=.75*c['limit']) and c['link'] not in sent and now-sent.get(c['name'],0)>86400:
            offers.append((c,delta))
    for series in hist.values():
        for d in list(series):
            if day-int(d)>21:del series[d]
    print('items',len(items),'currencies',len(rates),'series',len(hist),'qualified',len(offers))
    print('excluded',blocked,'merchants',merchants,'PC scenarios',len(pcs),'signals',len(leads))
    data['last_pc']=[{'url':k,'scenario_pln':v} for k,v in sorted(pcs.items(),key=lambda z:-z[1])[:10]]
    if not live:
        print('scenario results',list(pcs.values())[:6],leads[:2])
        return
    if not data['launch'] and len(rates)>1 and hist:
        send('🔎 KRIS MARKET RADAR • Start monitoringu podzespołów PC. Zamiast ogólnych promocji pojawią się tu wybrane oferty do sprawdzenia. Ceny z buforem są szacunkowe.')
        data['launch']=True
    if not offers:
        for label,link in leads:
            if link not in sent and now-sent.get(label,0)>86400:
                offers.append((dict(name=label,link=link,total=1,limit=1,notice=True),None))
    if data['launch'] and offers and sum(t//86400==day and k.startswith('https://') for k,t in sent.items())<3:
        c,delta=min(offers,key=lambda x:x[0]['total']/x[0]['limit']-(.08 if (x[1] or 0)>=10 else 0))
        if 'calc' in c:send(parts.report(c['calc'])+'\n'+c['source']+'\n'+c['link'])
        elif c.get('notice'):send('🔎 '+c['name']+' • trop sprzętowy do weryfikacji. Brak pełnego kosztu i potwierdzenia dostępności. Bez wyceny zysku.\n'+c['link'])
        else:send(message(c,delta))
        sent[c['link']]=sent[c['name']]=now
    out=json.dumps(data,ensure_ascii=False,sort_keys=True,indent=2)+'\n'
    if raw!=out.strip():STATE.write_text(out,encoding='utf-8')

if __name__=='__main__':
    run(os.getenv('GITHUB_ACTIONS')=='true' and os.getenv('GITHUB_REF')=='refs/heads/main' and os.getenv('GITHUB_EVENT_NAME') in ('schedule','workflow_dispatch'))
