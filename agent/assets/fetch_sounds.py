"""Настоящие звуки природы только с лицензией CC0 (Openverse → Freesound). Скачиваются на сервере один раз,
кладутся в agent/assets/sounds/<тема>_N.<ext>, лицензии — в sounds/ledger.json."""
import json, os, urllib.request, urllib.parse
OUT = os.path.join(os.path.dirname(__file__), 'sounds'); os.makedirs(OUT, exist_ok=True)
TOPICS = {'birds': 'birds chirping morning', 'crickets': 'crickets night', 'wind': 'desert wind', 'fire': 'oil lamp fire crackle',
          'stone': 'stone drag scrape', 'steps': 'footsteps sand'}
ledger = {}
for topic, q in TOPICS.items():
    url = 'https://api.openverse.org/v1/audio/?' + urllib.parse.urlencode({'q': q, 'license': 'cc0', 'page_size': 12})
    try:
        res = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'cartoon-agent'}), timeout=40))['results']
    except Exception as e:
        print(topic, 'поиск не удался', e); continue
    n = 0
    for r in res:
        dur = (r.get('duration') or 0) / 1000
        if r.get('license') != 'cc0' or not r.get('url') or not (2 <= dur <= 90): continue
        ext = os.path.splitext(urllib.parse.urlparse(r['url']).path)[1] or '.mp3'
        fn = f'{topic}_{n}{ext}'
        try:
            urllib.request.urlretrieve(r['url'], os.path.join(OUT, fn))
        except Exception:
            continue
        ledger[fn] = dict(title=r.get('title'), creator=r.get('creator'), license='CC0', source=r.get('foreign_landing_url'))
        n += 1
        if n >= 3: break
    print(topic, 'скачано', n)
json.dump(ledger, open(os.path.join(OUT, 'ledger.json'), 'w'), ensure_ascii=False, indent=1)
