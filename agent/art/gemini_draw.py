"""Рисование листов через Gemini API (на сервере GitHub). Ключ — GEMINI_API_KEY в Secrets, в код и логи не попадает.
Задание — JSON: [{"name": "yusuf_A", "prompt": "...", "refs": ["agent/assets/gemini3d/refs_v1.jpg"]}, ...]
Каждый пункт = 1 запрос = 1 лист из 10 кадров (правило style.yaml → gemini_batching). Не больше 2 попыток на лист.
Запуск: python3 agent/art/gemini_draw.py <задание.json> <папка_результата>"""
import base64, json, os, sys, time, urllib.request, urllib.error

MODEL = os.environ.get('GEMINI_IMAGE_MODEL', 'gemini-2.5-flash-image')
KEY = os.environ.get('GEMINI_API_KEY', '').strip()
RULES = open('agent/rules/gemini_art.yaml', encoding='utf-8').read()
if not KEY: sys.exit('Нет секрета GEMINI_API_KEY')
jobs = json.load(open(sys.argv[1], encoding='utf-8')); out = sys.argv[2]; os.makedirs(out, exist_ok=True)
URL = f'https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent'


def call(job):
    parts = [{'text': 'Правила студии (соблюдать строго):\n' + RULES + '\n\nЗадание:\n' + job['prompt']}]
    for r in job.get('refs', []):
        mime = 'image/png' if r.endswith('.png') else 'image/jpeg'
        parts.append({'inline_data': {'mime_type': mime, 'data': base64.b64encode(open(r, 'rb').read()).decode()}})
    body = json.dumps({'contents': [{'parts': parts}], 'generationConfig': {'responseModalities': ['IMAGE', 'TEXT'],
                       'imageConfig': {'aspectRatio': '16:9'}}}).encode()
    req = urllib.request.Request(URL, data=body, headers={'x-goog-api-key': KEY, 'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.loads(r.read())


report = []
for job in jobs:
    ok = False
    for attempt in (1, 2):
        try:
            res = call(job)
            for c in res.get('candidates', []):
                for p in c.get('content', {}).get('parts', []):
                    d = p.get('inline_data') or p.get('inlineData')
                    if d:
                        ext = 'png' if 'png' in d.get('mime_type', d.get('mimeType', '')) else 'jpg'
                        open(f"{out}/{job['name']}.{ext}", 'wb').write(base64.b64decode(d['data'])); ok = True
            if ok: break
            report.append(f"{job['name']}: попытка {attempt} — картинки нет ({json.dumps(res)[:200]})")
        except urllib.error.HTTPError as e:
            msg = e.read().decode(errors='ignore')[:300]
            report.append(f"{job['name']}: попытка {attempt} — ошибка {e.code}: {msg}")
            if e.code == 429: time.sleep(30)
        time.sleep(3)
    print(job['name'], 'готов' if ok else 'НЕ получился', flush=True)
open(f'{out}/report.txt', 'w').write('\n'.join(report))
print('\n'.join(report))
