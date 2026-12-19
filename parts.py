"""Scenariusz odsprzedaży w PLN. Cennik roboczy, nie dane transakcyjne."""
import re
import math
import datetime as dt
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET
from email.utils import parsedate_to_datetime

GPU={'3060':740,'3060ti':790,'3070':880,'3080':1200,'3090':2400,
     '4060':890,'4070':1450,'5060':1000,'5070':2000,'5070ti':2750,'5080':3600,
     '6600':470,'6700xt':680,'7800xt':1250,'9070xt':2200}
CPU={'5600':210,'5600x':240,'5700x3d':730,'5800x3d':930,'7600':430,'7500f':370,
     '8700f':390,'7800x3d':940,'9800x3d':1290,'12400f':240,'13400f':350,'14400f':430}
REGIONS={'PLN':(25,0,0),'EUR':(115,.03,0),'GBP':(190,.04,.30),
         'USD':(280,.04,.30),'AUD':(400,.04,.30),'JPY':(340,.05,.30)}
MARKETS={'olx.pl':'OLX','allegro.pl':'Allegro','allegrolokalnie.pl':'Allegro Lokalnie',
         'kleinanzeigen.de':'Kleinanzeigen',
         'amazon.co.jp':'Amazon JP','auctions.yahoo.co.jp':'Yahoo JP',
         'syndykaukcje.pl':'Syndyk','troostwijkauctions.com':'Troostwijk'}

import html
import unicodedata
from urllib.parse import unquote

BLOCKED=re.compile(
    r'ali[\s.-]*express|alibaba|taobao|tmall|banggood|geekbuying|dhgate|'
    r'lightinthebox|pinduoduo|made-in-china|joybuy|jd\.com|1688\.com|'
    r'\b(?:temu\.com|shein|cny|rmb|cn|chine|china|chiny|chin|chinach|'
    r'chinski\w*|chines\w*|chino\w*|chinois\w*|hong[\s-]*kong\w*|shenzhen|guangzhou)\b|'
    r'\.cn\b|中国|中國|香港|淘宝|京东|全球速卖通|🇨🇳|(?:^|[\[/@])temu\b',re.I)

def excluded(*fields):
    for field in fields:
        text=unicodedata.normalize('NFKD',html.unescape(unquote(str(field)))).casefold()
        text=''.join(c for c in text if not unicodedata.combining(c))
        if BLOCKED.search(text) or re.search(r'\b(?:via|shop|from|na) temu\b',text):
            return True
    return False

def blocked_item(item):
    return any(excluded(node.text or '',*node.attrib.values()) for node in item.iter())

def brand(item):
    tag=item.find('{*}merchant')
    shop=(tag.get('name') or '') if tag is not None else ''
    label=(shop+' '+(item.findtext('title') or '')).lower()
    for name in MARKETS.values():
        if name.lower() in label:return name
    return ''

def parts(title):
    t=title.lower().replace('‑','-')
    if re.search(r'laptop|notebook|portable|barebone|defekt|broken|uszkodz|niesprawn|untested|ungetestet|na części|brak |bez |ohne |monthly|raty|abonnement|lease|ジャンク|故障|/mo\b',t):return {}
    g=re.findall(r'\b(?:rtx|rx)\s*-?\s*(\d{4}(?:\s*(?:ti|xtx?))?)\b(?!\s*super)',t)
    c=re.findall(r'\b(?:ryzen(?:\s*[3579](?=[\s-]))?|r[3579]|i[3579])[\s-]*(\d{4,5}(?:x3d|x|f)?)\b',t)
    if len(c)!=1 or len(g)!=1:return {}
    gpu=g[0].replace(' ','')
    if gpu not in GPU or c[0] not in CPU:return {}
    if gpu=='3060' and not re.search(r'3060.{0,12}12\s*g',t):return {}
    if gpu.startswith('30') and gpu=='3060' and re.search(r'3060.{0,8}8\s*g',t):return {}
    if not re.search(r'\bpc\b|desktop|komputer|rechner|gaming|ordinateur|パソコン|主机',t):return {}
    out={gpu:GPU[gpu],c[0]:CPU[c[0]]}
    for size in (64,32,16):
        ram=re.search(rf'\b{size}\s*g[bo]\s*ddr([45])\b|\bddr([45])\s*{size}\s*g[bo]\b',t)
        if ram:
            d=ram.group(1) or ram.group(2)
            out[f'DDR{d} {size}GB']=size*(14 if d=='4' else 21)
            break
    disk=re.search(r'\b([12])\s*t[bo]\s*(?:m\.2\s*)?(?:nvme|ssd)\b',t)
    if disk:out['SSD '+disk[1]+'TB']=110*int(disk[1])
    board=re.search(r'\b(b550|b650|a620|b760)m?\b',t)
    if board:out[board[1]]=140
    return out

def estimate(values,price,cur,rate,*,freight=None,premium=0,import_pln=None,other=0,
             fee=.08,returns=.08,labor=90,tax=None):
    ship,fx,extra=REGIONS[cur]
    if freight is not None:ship=freight
    for v in [price,rate,ship,premium,other,fee,returns,labor,*values.values(),import_pln or 0,tax or 0]:
        if not math.isfinite(v) or v<0:raise ValueError('Koszty')
    if not values or price<=0 or rate<=0 or max(fee,returns,premium)>1:raise ValueError('Parametry')
    gross=sum(values.values())
    purchase=price*rate
    base=purchase*(1+premium)+ship
    duty=base*extra if import_pln is None else import_pln
    landed=base+duty+purchase*fx+other
    fixed=landed+labor+len(values)*20+(tax or 0)
    net=gross*(1-fee-returns)-fixed
    return dict(gross=gross,purchase=purchase,landed=landed,cost=gross-net,profit=net,
                downside=net-.20*gross*(1-fee-returns),tax=tax,values=values,
                shipping=ship,imports=duty,fees=gross*fee,risk=gross*returns,
                work=labor+len(values)*20,extras=purchase*(fx+premium)+other+(tax or 0))

def report(x):
    labels=', '.join(f'{k} {v} zł' for k,v in x['values'].items())
    return (f"🖥 KRIS • rozbiórka PC • symulacja\n{labels}\n"
            f"Odsprzedaż wg założeń {x['gross']:.0f} zł • zakup {x['purchase']:.0f} zł\n"
            f"Dostawa {x['shipping']:.0f}, import {x['imports']:.0f}, prowizje sprzedaży {x['fees']:.0f}, "
            f"praca i pakowanie {x['work']:.0f}, ryzyko {x['risk']:.0f}, pozostałe {x['extras']:.0f} zł\n"
            f"Koszty razem {x['cost']:.0f} zł • wynik {x['profit']:+.0f} zł "
            +('przed rozliczeniem podatków' if x['tax'] is None else 'po wpisanych podatkach')+
            f"\nPrzy sprzedaży 20% taniej {x['downside']:+.0f} zł. Cennik szacunkowy. Sprawdź stan, dostępność, transport i opłaty.")

def imported(row):
    if excluded(*row.values()):raise ValueError('Wykluczony rynek')
    u=urlsplit(row['url'])
    if u.scheme!='https' or u.netloc.removeprefix('www.') not in MARKETS:raise ValueError('Źródło')
    opts=row.get('costs',{})
    if 'aukcje' in u.netloc or 'troostwijk' in u.netloc:
        if not all(k in opts and opts[k] is not None for k in ('premium','freight','import_pln')):
            raise ValueError('Uzupełnij prowizję aukcji, transport i opłaty')
    result=estimate(parts(row['title']),row['price'],row['currency'],row['rate'],**opts)
    if result['landed']>5000:raise ValueError('Poza budżetem')
    return report(result)

def scan(get):
    domain='syndykaukcje.pl'
    root=ET.fromstring(get('https://'+domain+'/feed/?post_type=listivo_listing'))
    for i in root.findall('.//item'):
        link=i.findtext('link') or ''
        if link.startswith('https://syndykaukcje.pl/ogloszenia/'):
            yield 'Syndyk',i.findtext('title') or '',link,parsedate_to_datetime(i.findtext('pubDate')).timestamp()

def japan(get):
    root=ET.fromstring(get('https://akiba-pc.watch.impress.co.jp/data/rss/1.0/ah/feed.rdf'))
    for i in root.findall('.//{*}item'):
        link=i.findtext('{*}link') or ''
        date=i.findtext('{*}date')
        if date and link.startswith('https://akiba-pc.watch.impress.co.jp/docs/'):
            yield 'Akiba JP',i.findtext('{*}title') or '',link,dt.datetime.fromisoformat(date).timestamp()

if __name__=='__main__':
    import sys,json
    for row in json.load(open(sys.argv[1],encoding='utf-8-sig')):
        try:print(imported(row))
        except (ValueError,TypeError,KeyError):print('Pominięto. Sprawdź model, koszty, walutę i limit.')
