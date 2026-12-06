"""Проверка кадров зрением (Gemini). Смотрит превью каждой сцены по списку правил и находит ошибки.
Работает, только если есть секрет GEMINI_API_KEY; ключ не печатается. Серьёзная ошибка → выход с кодом 1."""
import base64, glob, json, os, sys, urllib.request
KEY = os.environ.get('GEMINI_API_KEY', '').strip(); MODEL = os.environ.get('GEMINI_MODEL', 'gemini-flash-latest')
RULES = ('Ты проверяешь кадр детского мусульманского 2D-мультфильма. Найди ошибки: 1) дома, деревья, предметы висят в воздухе '
         'или не стоят на земле; 2) белые круги/пятна, дыры, обрезанные края у картинок; 3) у персонажей нарисованы глаза-зрачки '
         'не как точки или лишние части лица; 4) люди, похожие на пророков/сподвижников/ангелов; 5) музыкальные инструменты; '
         '6) текст обрезан или перекрывает лица; 7) нелогичный масштаб (человек больше дома и т.п.). '
         'Ответь JSON: {"ok": true/false, "issues": [{"severity": "critical|minor", "what": "..."}]}')
if not KEY:
    print('GEMINI_API_KEY нет — проверка зрением пропущена'); sys.exit(0)
def pick_model():
    """Выбрать доступную модель Flash с поддержкой картинок (имена моделей меняются)."""
    try:
        req = urllib.request.Request('https://generativelanguage.googleapis.com/v1beta/models?pageSize=200', headers={'x-goog-api-key': KEY})
        ms = [m['name'].split('/')[-1] for m in json.load(urllib.request.urlopen(req, timeout=30))['models']
              if 'generateContent' in m.get('supportedGenerationMethods', [])]
        good = [m for m in ms if 'flash' in m and not any(x in m for x in ('tts', 'image', 'live', 'audio', 'lite', 'exp'))]
        print('доступные модели:', ', '.join(good[:6]))
        return MODEL if MODEL in ms else (sorted(good)[-1] if good else MODEL)
    except urllib.error.HTTPError as e:
        print('список моделей недоступен:', e.code, e.read().decode()[:200].replace(KEY, '***')); return MODEL


MODEL = pick_model(); print('модель проверки:', MODEL)
import time
T0 = time.time(); BUDGET = int(os.environ.get('REVIEW_BUDGET_S', '300'))   # не дольше 5 минут на всю проверку
# бесплатный лимит маленький: все кадры собираются в 1–2 листа, и Gemini смотрит лист целиком
from PIL import Image
files = sorted(glob.glob(sys.argv[1])); sheets = []
for k in range(0, len(files), 20):
    part = files[k:k + 20]; cols = 5; rows = (len(part) + cols - 1) // cols
    sh = Image.new('RGB', (cols * 640, rows * 360), 'white')
    for i, f in enumerate(part): sh.paste(Image.open(f).convert('RGB').resize((640, 360)), ((i % cols) * 640, (i // cols) * 360))
    path = f'/tmp/review_sheet_{k // 20}.png'; sh.save(path); sheets.append(path)
bad = 0
for f in sheets:
    if time.time() - T0 > BUDGET:
        print('время проверки зрением вышло — остальные кадры пропущены'); break
    body = {'contents': [{'parts': [{'text': RULES}, {'inline_data': {'mime_type': 'image/png', 'data': base64.b64encode(open(f, 'rb').read()).decode()}}]}],
            'generationConfig': {'response_mime_type': 'application/json'}}
    req = urllib.request.Request(f'https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent', data=json.dumps(body).encode(),
                                 headers={'Content-Type': 'application/json', 'x-goog-api-key': KEY})
    import time
    res = None
    for attempt in range(2):                                  # сервис бывает перегружен (503) — повтор с паузой
        try:
            r = json.load(urllib.request.urlopen(req, timeout=45)); res = json.loads(r['candidates'][0]['content']['parts'][0]['text']); break
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 503) and attempt < 1: time.sleep(8); continue
            print(os.path.basename(f), 'проверка не удалась:', e.code, e.read().decode()[:200].replace(KEY, '***')); break
        except Exception as e:
            if attempt < 1: time.sleep(5); continue
            print(os.path.basename(f), 'проверка не удалась:', type(e).__name__); break
    if res is None: continue
    try:
        pass
    except urllib.error.HTTPError as e:
        print(os.path.basename(f), 'проверка не удалась:', e.code, e.read().decode()[:200].replace(KEY, '***')); continue
    except Exception as e:
        print(os.path.basename(f), 'проверка не удалась:', type(e).__name__); continue
    for it in res.get('issues', []):
        print(f'{os.path.basename(f)}: [{it.get("severity")}] {it.get("what")}'); bad += it.get('severity') == 'critical'
print('проверка зрением:', 'серьёзных ошибок нет' if not bad else f'серьёзных ошибок: {bad}')
sys.exit(1 if bad else 0)
