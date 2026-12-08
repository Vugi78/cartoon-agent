"""Поиск и скачивание картинок только с разрешённых сайтов + учёт лицензий в реестре.
Работает на сервере (GitHub Actions), где есть интернет. Ключ Pixabay — в секрете PIXABAY_KEY."""
import hashlib
import json
import os
import time
import urllib.parse
import urllib.request
import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
RULES = yaml.safe_load(open(os.path.join(HERE, '..', 'rules', 'sources.yaml'), encoding='utf-8'))
LIB = os.path.join(HERE, '..', '..', 'assets_library')
LEDGER = os.path.join(LIB, 'ledger.json')
UA = {'User-Agent': 'cartoon-agent/1.0 (asset sourcing; respects licenses)'}


class LicenseError(Exception):
    pass


def _get_json(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode('utf-8'))


def _download(url, dest):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r, open(dest, 'wb') as f:
        f.write(r.read())


def load_ledger():
    if os.path.exists(LEDGER):
        return json.load(open(LEDGER, encoding='utf-8'))
    return {}


def save_ledger(led):
    os.makedirs(LIB, exist_ok=True)
    json.dump(led, open(LEDGER, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


# ---------- проверка лицензии ----------
def check_license(source, license_code=None):
    if source in RULES['forbidden_sources']:
        raise LicenseError(f'Источник «{source}» запрещён: картинки там платные или без права на изменение')
    if source not in RULES['allowed']:
        raise LicenseError(f'Источник «{source}» не в списке разрешённых')
    if license_code:
        lc = license_code.lower()
        if lc in RULES['forbidden_licenses']:
            raise LicenseError(f'Лицензия {license_code} запрещает монетизацию или изменение')
        acc = RULES['allowed'][source].get('accept_licenses')
        if acc and lc not in acc:
            raise LicenseError(f'Лицензия {license_code} не входит в разрешённые для {source}: {acc}')


def needs_attribution(rec):
    if rec['source'] == 'openverse':
        return rec['license'] in ('by', 'by-sa')
    return bool(RULES['allowed'][rec['source']].get('attribution'))


def attribution_lines(asset_ids):
    """Строки для описания на YouTube — только для картинок, которым это требуется."""
    led = load_ledger(); lines = []
    for a in asset_ids:
        r = led[a]
        if not needs_attribution(r):
            continue
        if r['source'] == 'freepik':
            lines.append('Designed by Freepik — https://www.freepik.com')
        elif r['source'] == 'vecteezy':
            lines.append(f'Vecteezy.com — {r["page_url"]}')
        else:
            lines.append(f'«{r.get("title", "")}» — {r.get("author", "")}, {r["license"].upper()} — {r["page_url"]}')
    return sorted(set(lines))


def _register(source, page_url, file_url, author, license_code, tags, title=''):
    check_license(source, license_code)
    led = load_ledger()
    aid = source + '_' + hashlib.sha1(page_url.encode()).hexdigest()[:10]
    if aid in led:
        return aid
    ext = os.path.splitext(urllib.parse.urlparse(file_url).path)[1] or '.png'
    dest_dir = os.path.join(LIB, 'raw'); os.makedirs(dest_dir, exist_ok=True)
    dest = os.path.join(dest_dir, aid + ext)
    _download(file_url, dest)
    led[aid] = dict(source=source, page_url=page_url, file=os.path.relpath(dest, LIB), author=author,
                    license=license_code, tags=tags, title=title, downloaded=time.strftime('%Y-%m-%d'),
                    status='raw', review=None)
    save_ledger(led)
    return aid


# ---------- источники ----------
def search_pixabay(query, n=20, kind='illustration'):
    key = os.environ.get('PIXABAY_KEY')
    if not key:
        raise RuntimeError('Нет ключа PIXABAY_KEY (бесплатный, выдаётся на pixabay.com/api/docs)')
    q = urllib.parse.urlencode(dict(key=key, q=query, image_type=kind, safesearch='true', per_page=min(n, 200), lang='en'))
    hits = _get_json('https://pixabay.com/api/?' + q).get('hits', [])
    out = []
    for h in hits:
        out.append(_register('pixabay', h['pageURL'], h['largeImageURL'], h.get('user', ''), 'pixabay', h.get('tags', '')))
        time.sleep(0.3)
    return out


def search_openverse(query, n=20, licenses='cc0,pdm,by,by-sa'):
    q = urllib.parse.urlencode(dict(q=query, license=licenses, license_type='commercial,modification', page_size=min(n, 20)))
    res = _get_json('https://api.openverse.org/v1/images/?' + q).get('results', [])
    out = []
    for r in res:
        try:
            out.append(_register('openverse', r['foreign_landing_url'], r['url'], r.get('creator') or '',
                                 r['license'], ','.join(t['name'] for t in r.get('tags') or []), r.get('title') or ''))
        except LicenseError:
            continue
        time.sleep(0.5)
    return out


def add_manual(source, file_path, page_url, author='', title=''):
    """Картинка, которую человек скачал сам (Freepik, Vecteezy и т. п.)."""
    check_license(source)
    led = load_ledger()
    aid = source + '_' + hashlib.sha1(page_url.encode()).hexdigest()[:10]
    dest_dir = os.path.join(LIB, 'raw'); os.makedirs(dest_dir, exist_ok=True)
    dest = os.path.join(dest_dir, aid + os.path.splitext(file_path)[1])
    with open(file_path, 'rb') as s, open(dest, 'wb') as d:
        d.write(s.read())
    led[aid] = dict(source=source, page_url=page_url, file=os.path.relpath(dest, LIB), author=author,
                    license=RULES['allowed'][source]['license'], tags='', title=title,
                    downloaded=time.strftime('%Y-%m-%d'), status='raw', review=None)
    save_ledger(led)
    return aid
