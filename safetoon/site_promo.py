"""Put the QHSE Expert promo film into the hero of the EN/RU/AZ homepages (site/). Re-run with new ids to replace."""
import io
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGES = {'index.html': ('_B1khCP23jQ', 'QHSE Expert in two minutes: everything we offer'),
         'ru/index.html': ('jkVTZqnJovU', 'QHSE Expert за две минуты: всё, что мы предлагаем'),
         'az/index.html': ('F9XFLV-4wJQ', 'QHSE Expert iki dəqiqədə: təklif etdiyimiz hər şey')}
CSS = ('.hpromo{max-width:860px;margin:8px auto 34px;position:relative;z-index:1}'
       '.hpromo .media img{width:100%;height:100%;object-fit:cover;display:block}'
       '.hpromo p{max-width:none;width:100%;margin:12px 0 0;text-align:center;font-weight:700;color:#fff;opacity:.92}\n')


def block(vid, cap):
    return ('<div class="hpromo"><div class="screen media" data-yt="{v}"><img src="https://i.ytimg.com/vi/{v}/maxresdefault.jpg" '
            'alt="{c}" loading="lazy" onerror="this.onerror=null;this.src=\'https://i.ytimg.com/vi/{v}/hqdefault.jpg\'">'
            '<button class="play" aria-label="Play"></button></div><p>{c}</p></div>\n  ').format(v=vid, c=cap)


for rel, (vid, cap) in PAGES.items():
    f = os.path.join(ROOT, 'site', rel)
    h = io.open(f, encoding='utf-8', newline='').read()
    if 'class="hpromo"' in h:
        h = re.sub(r'<div class="hpromo">.*?</p></div>\n  ', lambda m: block(vid, cap), h, count=1, flags=re.S)
    else:
        anchor = '<div class="hgrid">'
        if h.count(anchor) != 1:
            sys.exit('%s: hero layout changed, check by hand' % rel)
        h = h.replace(anchor, block(vid, cap) + anchor, 1)
        h = h.replace('</style>', CSS + '</style>', 1)
    io.open(f, 'w', encoding='utf-8', newline='').write(h)
    print(rel, 'ok')
