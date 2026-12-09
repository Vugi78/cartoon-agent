"""Скачивает звуки CC0 с Freesound.org по списку sfx_list.json в agent/assets/sfx/.
Ключ API — в GitHub Secrets (FREESOUND_KEY), его вставляет владелец; здесь он не хранится.
Берётся самый популярный звук CC0 нужной длины; авторы и ссылки — в sfx/credits.json (для отчёта, хотя CC0 этого не требует).
Уже скачанные звуки не скачиваются повторно."""
import json, os, sys, urllib.parse, urllib.request

KEY = os.environ.get('FREESOUND_KEY')
OUT = 'agent/assets/sfx'
L = json.load(open('agent/audio/sfx_list.json'))
CR = f'{OUT}/credits.json'
cred = json.load(open(CR)) if os.path.exists(CR) else {}
if not KEY: sys.exit('нет FREESOUND_KEY в GitHub Secrets')
os.makedirs(OUT, exist_ok=True)
for k, v in L.items():
    if k == '_' or os.path.exists(f'{OUT}/{k}.mp3'): continue
    q, dmin, dmax = v
    url = 'https://freesound.org/apiv2/search/text/?' + urllib.parse.urlencode({
        'query': q, 'filter': f'license:"Creative Commons 0" duration:[{dmin} TO {dmax}]', 'sort': 'rating_desc',
        'fields': 'id,name,username,url,duration,previews', 'page_size': 5, 'token': KEY})
    try:
        r = json.load(urllib.request.urlopen(url, timeout=30))['results']
    except Exception as e:
        print(k, 'ошибка поиска', e); continue
    if not r: print(k, '— не найдено, поменять запрос'); continue
    s = r[0]
    urllib.request.urlretrieve(s['previews']['preview-hq-mp3'], f'{OUT}/{k}.mp3')
    cred[k] = {'name': s['name'], 'author': s['username'], 'url': s['url'], 'license': 'CC0', 'sec': round(s['duration'], 1)}
    print(k, '←', s['name'], round(s['duration'], 1), 'с')
json.dump(cred, open(CR, 'w'), ensure_ascii=False, indent=1)
print('всего звуков:', len([f for f in os.listdir(OUT) if f.endswith('.mp3')]))
