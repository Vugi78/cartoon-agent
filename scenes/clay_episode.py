"""Пластилиновый мультфильм из библиотеки поз (agent/assets/clay/libg) и фонов.
Живое движение: ходьба по кадрам, смена поз, рот при речи, дыхание, ветер (подол/одежда колышется),
облака, птицы, пылинки, лёгкая камера. Позы берутся только из листов (тянуть/толкать/брать — лист P).
python3 scenes/clay_episode.py <EP>  → output/<EP>/<EP>.mp4
script.json: {"shots":[{"bg":"путь.jpg","dur":6,"wind":1,"birds":2,"actors":[{"hero":"halima","x":0.2,
  "acts":[["walk",0,3,0.2,0.55],["pose",3,4.5,"D",2],["talk",4.5,6,"T"]]}],"lines":[["Халима","текст"]]}]}"""
import sys, os, json, math, subprocess, numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)) + '/../agent/art')
from cut_sheet import panels, cut

W, H, FPS = 1920, 1080, 24
LIB = 'agent/assets/clay/libg'
HEIGHT = {'yusuf': .44, 'maryam': .41, 'timur': .44, 'amina': .56, 'ahmad': .60, 'mahmud': .58, 'halima': .54}
STAND = {'W': range(1, 10), 'T': range(1, 11), 'X': range(1, 6), 'D': [1, 2, 3, 4, 5, 10], 'P': [2, 7, 8, 10], 'E': range(1, 11), 'S': [1, 2], 'R': [7, 10], 'SB': [1, 2], 'RB': [7, 10], 'Q': [1, 2, 3, 4, 5], 'K': [], 'P2': [1, 2, 4],
         'M': [1], 'SIT': [1], 'PP': [1], 'WU': [1], 'G': [1], 'PL': [1]}   # новые листы 08.12: панель 1 — стоит прямо (масштаб)
WALK = {'W': list(range(1, 9))}
# кадры ходьбы по листам W (шаг/проход чередуются) и поза «стоит боком»; лист проверен глазами 08.12
WALKMAP = {'yusuf': ([4, 8, 5, 9], 3), 'ahmad': ([3, 6, 4, 7], 6), 'mahmud': ([2, 4, 3, 5, 7, 4], 4), 'timur': ([2, 3, 5, 4, 7, 9], 9),
           'halima': ([5, 8, 6, 9, 7, 8], 9), 'maryam': ([1, 2, 3, 4, 5, 6, 7, 8], 9), 'amina': ([1, 2, 3, 5, 6, 7], 9)}
_cache, _scale = {}, {}
SCALE_FROM = {'K2': 'SB', 'Q2': 'SB', 'Q': 'SB', 'K': 'SB'}
# жест во время речи: поза → поза-жест того же листа
GESTURE = {('T', 1): ('T', 7), ('T', 3): ('T', 7), ('T', 5): ('T', 7), ('S', 6): ('S', 7), ('R', 2): ('R', 5), ('R', 4): ('R', 5)}
ACTMAP = json.load(open('agent/assets/clay/actmap.json')) if os.path.exists('agent/assets/clay/actmap.json') else {'default': {}}
def amap(hero, k, d=None):
    v = ACTMAP.get(hero, {}).get(k, ACTMAP['default'].get(k, d)) if k in ACTMAP.get(hero, {}) else ACTMAP['default'].get(k, d)
    return v
PROPS = json.load(open('agent/assets/clay/props.json')) if os.path.exists('agent/assets/clay/props.json') else {}

FLOOR = json.load(open('agent/assets/clay/bg/floor.json')) if os.path.exists('agent/assets/clay/bg/floor.json') else {}

def floor_from_notes(path, n=480):
    """Разметка пола (floor.json) → граница пола по столбцам; блоки — предметы ближе к камере."""
    k = os.path.basename(path)[3:-4]
    if k not in FLOOR: return None
    top = np.full(n, FLOOR[k]['y'])
    for x0, x1, y in FLOOR[k].get('block', []): top[int(x0 * n):int(x1 * n)] = np.maximum(top[int(x0 * n):int(x1 * n)], y)
    return top

def floor_model(bg):
    """Где на фоне пол: снизу вверх по каждому столбцу, пока поверхность гладкая. Стены, дома, мебель и деревья
    дают много вертикальных краёв — там пол кончается. Возвращает (верхняя граница пола 0..1 по столбцам, None)."""
    import cv2
    from scipy.ndimage import median_filter, minimum_filter1d
    g = cv2.GaussianBlur(cv2.cvtColor(np.asarray(bg.resize((480, 270))), cv2.COLOR_RGB2GRAY), (5, 5), 0)
    gx = np.abs(cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3))
    v = cv2.blur((gx > 18).astype(np.float32), (15, 9)); h, w = g.shape
    top = np.empty(w)
    for c in range(w):
        y = h - 1
        while y > h * .35 and v[y, c] < .22: y -= 1
        top[c] = y
    top = minimum_filter1d(median_filter(top, 21), 25)       # трещины на полу не считаются стеной
    return top / h, None

def ground_ok(top, x, gy, margin=.006, half=0.0):
    """Ноги в точке x (0..1) на высоте gy стоят на полу. half — полуширина фигуры (0..1): если фигура перекрывает
    предмет фона (скамья, колодец, стена), её ноги должны быть НИЖЕ основания этого предмета, иначе кажется,
    что герой парит перед ним в воздухе (глубина не сходится)."""
    n = len(top); c = int(min(n - 1, max(0, x * n)))
    near = top[max(0, c - 2):c + 3]
    if not (gy >= near.max() + margin and gy <= .985): return False
    if half:
        span = top[max(0, int((x - half) * n)):min(n, int((x + half) * n) + 1)]
        base = np.percentile(span, 85)                     # основание предметов позади фигуры (без единичных выбросов)
        if base < .97 and gy < base + .04: return False   # стоит/сидит «вровень» с предметом позади — парит
    return True

def actor_xs(a):
    xs = [a.get('x', .5)]
    for act in a['acts']:
        if act[0] in ('walk', 'carry'): xs += [act[3] + (act[4] - act[3]) * q for q in (0, .25, .5, .75, 1)]
    return xs

def shift_actor(a, dx):
    if 'x' in a: a['x'] = round(a['x'] + dx, 3)
    for act in a['acts']:
        if act[0] in ('walk', 'carry'): act[3] = round(act[3] + dx, 3); act[4] = round(act[4] + dx, 3)

def fix_ground(S):
    """Заранее: у каждого кадра находит, где пол. Если ноги героя или предмет оказались бы в воздухе / на стене —
    сначала сдвигает героя вбок (до 0.3 кадра), если не помогло — опускает линию ног (не ниже 0.88). Иначе ОШИБКА."""
    notes = []
    for sh in S['shots']:
        top = floor_from_notes(sh['bg'])                 # разметка надёжнее; автоопределение — запасной путь
        if top is None: top, _ = floor_model(Image.open(sh['bg']).convert('RGB'))
        g = sh.get('ground', .84)
        k = os.path.basename(sh['bg'])[3:-4]; car = FLOOR.get(k, {}).get('carpet')
        pray = [a for a in sh.get('actors', []) if any(act[0] == 'pose' and act[3] in ('S', 'SB', 'R', 'RB') for act in a['acts'])]
        if car and pray:
            # намаз на ковре: все молящиеся целиком на ковре, между соседями место для земного поклона (≥0.22 кадра),
            # имам — справа впереди (кибла справа), остальные — позади него
            pray.sort(key=lambda a: a.get('x', .5)); n = len(pray); hw = max(HEIGHT[a['hero']] for a in pray) * .3 * H / W
            lo, hi = car[0] + hw, car[1] - hw; gap = min(.26, (hi - lo) / max(1, n - 1)) if n > 1 else 0
            if n > 1 and gap < .22: notes.append(f"кадр {sh.get('id')}: ОШИБКА — на ковре не помещаются {n} молящихся")
            xs = [hi - gap * (n - 1 - i) for i in range(n)]
            for a, nx in zip(pray, xs):
                if abs(a.get('x', .5) - nx) > .005: notes.append(f"кадр {sh.get('id')}: {a['hero']} поставлен на ковёр ({a.get('x', .5):.2f}→{nx:.2f})")
                a['x'] = round(nx, 3)
            continue
        acts = sh.get('actors', []); allx = [x for a in acts for x in actor_xs(a)]
        HW = {id(a): HEIGHT[a['hero']] * (.32 if any(act[0] == 'pose' and act[3] in 'XD' for act in a['acts']) else .22) * H / W for a in acts}
        pts = [(x, HW[id(a)]) for a in acts for x in actor_xs(a)]
        if acts and not all(ground_ok(top, x, g, half=hw) for x, hw in pts):
            # все герои кадра двигаются вместе (чтобы не разорвать разговор): ищем самый маленький сдвиг вбок
            # и самую высокую линию ног (как можно меньше опускать), при которых все стоят на полу перед предметами
            best = None
            for gg in np.arange(g, .905, .01):
                for dx in sorted(np.arange(-.25, .251, .02), key=abs):
                    if all(0.03 < x + dx < .97 and ground_ok(top, x + dx, gg, half=hw) for x, hw in pts): best = (gg, dx); break
                if best: break
            if best:
                gg, dx = best
                for a in acts: shift_actor(a, dx)
                for p in sh.get('props', []): p['x'] = round(p['x'] + dx, 3)
                if abs(dx) > 1e-6: notes.append(f"кадр {sh.get('id')}: герои стояли бы не на полу → сдвинуты вместе на {dx:+.2f}")
                if gg > g + 1e-6: sh['ground'] = g = round(float(gg), 3); notes.append(f"кадр {sh.get('id')}: линия ног опущена до {g:.2f}")
            else:
                notes.append(f"кадр {sh.get('id')}: ОШИБКА — нет пола под героями, нужен другой фон или место")
        for p in sh.get('props', []):
            if not ground_ok(top, p['x'], g):
                for dx in sorted(np.arange(-.2, .201, .02), key=abs):
                    if ground_ok(top, p['x'] + dx, g): p['x'] = round(p['x'] + dx, 3); notes.append(f"кадр {sh.get('id')}: предмет сдвинут на {dx:+.2f}"); break
    return notes

def jitter_check(J):
    """Проверка после рендера: когда герой стоит (не идёт), ноги не должны сдвигаться больше 1 px за кадр
    и не должны уходить от земли больше 3 px (дрожь / «взлетает» во время разговора)."""
    bad, last = [], {}
    for sid, hero, t, fy, moving in J:
        k = (sid, hero)
        if k in last and not moving and not last[k][2]:
            if abs(fy - last[k][1]) > 1.01: bad.append(f'кадр {sid}: {hero} дрожит в {t:.2f} с ({fy - last[k][1]:+.1f} px)')
            if abs(fy - last[k][3]) > 3: bad.append(f'кадр {sid}: {hero} отрывается от земли в {t:.2f} с')
        base = last[k][3] if (k in last and not moving and not last[k][2]) else fy
        last[k] = (t, fy, moving, base)
    return bad

SALAH = json.load(open('agent/assets/clay/salah_map.json')) if os.path.exists('agent/assets/clay/salah_map.json') else {}
RAKAAT = {'fajr': 2, 'dhuhr': 4, 'asr': 4, 'maghrib': 3, 'isha': 4}

def expand_salah(S):
    """["salah", t0, "fajr", задержка] → правильная последовательность поз по числу ракаатов (agent/rules/salah.yaml).
    В мечети/на ковре — босые позы; салям сначала направо (с учётом, куда смотрит герой). Возвращает ошибки."""
    errs = []
    for sh in S['shots']:
        k = os.path.basename(sh['bg'])[3:-4]; indoor = 'carpet' in FLOOR.get(k, {}) or 'mosque_inside' in k or 'prayer' in k
        for a in sh.get('actors', []):
            out = []
            for act in a['acts']:
                if act[0] != 'salah': out.append(act); continue
                t0, prayer, delay = act[1], act[2], (act[3] if len(act) > 3 else 0)
                n = RAKAAT.get(prayer); hero = a['hero']
                mp = (SALAH.get('map_barefoot', {}) if indoor else {}).get(hero) or SALAH.get('map', {}).get(hero)
                if not n: errs.append(f"кадр {sh.get('id')}: неизвестный намаз «{prayer}»"); continue
                if not mp: errs.append(f"кадр {sh.get('id')}: нет поз намаза для {hero}"); continue
                if indoor and hero not in SALAH.get('map_barefoot', {}): errs.append(f"кадр {sh.get('id')}: {hero} в мечети/на ковре в обуви — нужны босые позы (SB/RB)")
                right_away = not a.get('flip', False)                 # смотрит вправо → правое плечо дальше от зрителя
                salR, salL = (mp['salam_away'], mp['salam_toward']) if right_away else (mp['salam_toward'], mp['salam_away'])
                seq = [('takbir', 1.2)]
                for r in range(1, n + 1):
                    seq += [('qiyam', 3.0 if r <= 2 else 2.0), ('ruku', 2.0), ('stand', 1.2), ('sujud', 2.0), ('jalsa', 1.2), ('sujud', 2.0)]
                    if r == 2 and n > 2: seq += [('tash', 2.5), ('stand', 1.0)]
                seq += [('tash', 3.0), ('salR', 1.2), ('salL', 1.2), ('dua', 2.2)]
                t = t0 + delay
                for i, (nm, d) in enumerate(seq):
                    ent = salR if nm == 'salR' else salL if nm == 'salL' else mp[nm]
                    sht, ix = ent[0], ent[1]; mir = len(ent) > 2 and ent[2] == 'flip'
                    last = i == len(seq) - 1
                    out.append(['pose', round(t, 2), 999 if last else round(t + d, 2), sht, ix] + (['hold'] if last else ['-']) + (['mirror'] if mir else [])); t += d
                a['_salah_end'] = t
            a['acts'] = out
        # последователи после имама; 2+ последователя — позади имама
        ims = [a for a in sh.get('actors', []) if a.get('imam')]
        if ims:
            im = ims[0]; fol = [a for a in sh['actors'] if a is not im and '_salah_end' in a]
            ahead = (lambda a: a.get('x', .5) < im.get('x', .5)) if not im.get('flip') else (lambda a: a.get('x', .5) > im.get('x', .5))
            if len(fol) >= 2 and not all(ahead(a) for a in fol): errs.append(f"кадр {sh.get('id')}: последователи должны стоять позади имама")
    return errs

TAGS = json.load(open('agent/assets/clay/bg/tags.json'))['bg'] if os.path.exists('agent/assets/clay/bg/tags.json') else {}
USAGE_F = 'agent/assets/clay/bg/usage.json'

def choose_bg(S, EP):
    """Фон по сценарию, а не один и тот же: кадр задаёт place/time (и по желанию ground) вместо bg.
    Одна сцена (shot.scene) — один фон (непрерывность); разные сцены одного места — разные фоны;
    между сериями берётся тот, что использовался реже (usage.json)."""
    use = json.load(open(USAGE_F)) if os.path.exists(USAGE_F) else {}
    scene_bg, in_ep, notes = {}, {}, []
    for k, sh in enumerate(S['shots']):
        if sh.get('bg'): continue
        key = sh.get('scene', f"_{k}")
        if key in scene_bg: sh['bg'] = scene_bg[key]; continue
        cand = [n for n, g in TAGS.items() if g['place'] == sh.get('place') and (not sh.get('time') or g['time'] == sh['time'])
                and (not sh.get('surface') or g['ground'] == sh['surface']) and os.path.exists(f'agent/assets/clay/bg/bg_{n}.jpg')]
        if not cand:
            cand = [n for n, g in TAGS.items() if g['place'] == sh.get('place') and (not sh.get('time') or g['time'] == sh['time']) and os.path.exists(f'agent/assets/clay/bg/bg_{n}.jpg')]
        if not cand:                                  # нужного времени суток нет — любое время, но сообщить
            cand = [n for n, g in TAGS.items() if g['place'] == sh.get('place') and os.path.exists(f'agent/assets/clay/bg/bg_{n}.jpg')]
        if not cand: notes.append(f"кадр {sh.get('id')}: ОШИБКА — нет фона для места «{sh.get('place')}» (нужно заказать)"); continue
        cand.sort(key=lambda n: (in_ep.get(n, 0), (not sh.get('time') and TAGS[n]['time'] != 'day'), use.get(n, 0), (hash(EP + n) % 97)))    # не повторяться в серии, затем реже всего
        n = cand[0]; in_ep[n] = in_ep.get(n, 0) + 1; scene_bg[key] = sh['bg'] = f'agent/assets/clay/bg/bg_{n}.jpg'
        notes.append(f"кадр {sh.get('id')}: фон «{n}» ({sh.get('place')}, {sh.get('time', 'любое время')})")
    return notes, use

# предметы-украшения: лист, номер, высота (доля кадра), можно ли снаружи/внутри
ITEMS = {'street': [('props_street', 1, .12), ('props_street', 3, .40), ('props_street', 5, .14), ('props_street', 6, .25), ('props_street', 4, .20),
                    ('props_nature', 4, .16), ('props_town', 9, .08), ('props_town', 10, .08), ('props_town', 4, .10), ('nature_trees', 9, .14)],
         'nature': [('props_nature', 1, .55), ('props_nature', 2, .45), ('props_nature', 3, .55), ('props_nature', 4, .16), ('props_nature', 5, .10),
                    ('props_nature', 9, .25), ('props_nature', 10, .40), ('props_street', 7, .12), ('props_street', 8, .18), ('nature_trees', 4, .18)],
         'home': [('props_home', 1, .10), ('props_home', 2, .06), ('props_home', 5, .12), ('props_home', 8, .08), ('props_town', 4, .10), ('props_town', 3, .12), ('props_town', 9, .08), ('nature_trees', 9, .14)]}
OUTER = {'street': 'street', 'square': 'street', 'market': 'street', 'house_front': 'street', 'shop': 'street', 'courtyard': 'street', 'mosque': 'street',
         'nature': 'nature', 'garden': 'nature', 'farm': 'nature', 'school': 'street', 'rooftop': 'street', 'home': 'home', 'kitchen': 'home', 'library': 'home', 'sick_room': 'home'}

def auto_decor(S, EP):
    """Каждый кадр немного разный: 1–2 предмета (дерево, скамья, фонарь, горшки, кошка…) по краям кадра,
    подходящие к месту, на полу, не перекрывая героев; набор меняется от кадра к кадру и от серии к серии."""
    notes = []
    for k, sh in enumerate(S['shots']):
        if sh.get('decor') == 0 or sh.get('props'): continue
        nm = os.path.basename(sh['bg'])[3:-4]; g = TAGS.get(nm, {}); kind = OUTER.get(g.get('place'))
        if not kind or g.get('place') in ('mosque_inside',): continue
        top = floor_from_notes(sh['bg'])
        if top is None: continue
        busy = [x for a in sh.get('actors', []) for x in actor_xs(a)]
        pool = ITEMS[kind]; rng = np.random.default_rng(abs(hash(EP + str(sh.get('scene', k)))) % (2 ** 32))
        chosen = []
        for side in ((.04, .14), (.86, .96)):
            if len(chosen) >= sh.get('decor', 2): break
            x = float(rng.uniform(*side))
            if any(abs(x - b) < .16 for b in busy): continue
            sheet, i, h = pool[int(rng.integers(len(pool)))]
            gy = sh.get('ground', .84) + .03                  # чуть ближе к камере, чем герои — стоит на полу перед фоном
            if not os.path.exists(f'agent/assets/clay/bg/bg_{sheet}.jpg') or not ground_ok(top, x, min(gy, .97)): continue
            chosen.append({'sheet': sheet, 'i': i, 'x': round(x, 3), 'h': h, 'front': True})
        if chosen:
            sh['props'] = chosen; notes.append(f"кадр {sh.get('id')}: украшения {[c['sheet'] + str(c['i']) for c in chosen]}")
    return notes

def qa(S):
    """Проверка до рендера: поза с впечатанной дверью/стеной/ступенькой — только у такого же предмета на фоне
    (shot.anchors: [{"kind":"door","x":0.5}]), иначе ошибка. Крупные планы B/E — только в shot.closeup."""
    errs = []
    for sh in S['shots']:
        anchors = sh.get('anchors', [])
        for a in sh.get('actors', []):
            for act in a['acts']:
                poses = []
                if act[0] in ('pose', 'carry'): poses = [(act[3] if act[0] == 'pose' else act[5], act[4] if act[0] == 'pose' else act[6])]
                if act[0] == 'seq': poses = [(act[3], i) for i in act[4]]
                for sht, i in poses:
                    k = PROPS.get(f"{a['hero']}_{sht}_{i:02d}")
                    if k:
                        x = a.get('x', .5) if act[0] != 'carry' else act[4]
                        if not any(an['kind'] == k and abs(an['x'] - x) < .08 for an in anchors):
                            errs.append(f"кадр {sh.get('id')}: {a['hero']} поза {sht}{i} содержит «{k}», а на фоне в x={x:.2f} такого нет")
                    if sht in 'BE' and not sh.get('closeup'):
                        errs.append(f"кадр {sh.get('id')}: {a['hero']} {sht}{i} — крупный план в общем кадре")
    return errs

def sprite(hero, sheet, i):
    k = (hero, sheet, i)
    if k not in _cache:
        img = np.asarray(Image.open(f'{LIB}/{hero}_{sheet}.jpg').convert('RGB'))
        for j, (x0, y0, x1, y1) in enumerate(panels(img)):
            s = cut(img[y0 + 14:y1 - 14, x0 + 14:x1 - 14])
            if s: _cache[(hero, sheet, j + 1)] = s
        if sheet in SCALE_FROM and (hero, sheet) not in _scale:   # в листе нет стоящих поз — масштаб как у соседнего листа
            sprite(hero, SCALE_FROM[sheet], 1); _scale[(hero, sheet)] = _scale[(hero, SCALE_FROM[sheet])]
        if (hero, sheet) not in _scale:              # масштаб листа: по стоящим позам
            hs = [_cache[(hero, sheet, j)].height for j in STAND.get(sheet, []) if (hero, sheet, j) in _cache]
            _scale[(hero, sheet)] = (HEIGHT[hero] * H) / (np.median(hs) if hs else max(c.height for kk, c in _cache.items() if kk[:2] == (hero, sheet)))
    return _cache.get(k) or _cache[(hero, sheet, 1)]

def place(hero, sheet, i, flip=False):
    s = sprite(hero, sheet, i); sc = _scale[(hero, sheet)]
    s = s.resize((max(1, int(s.width * sc)), max(1, int(s.height * sc))), Image.LANCZOS)
    return s.transpose(Image.FLIP_LEFT_RIGHT) if flip else s

# ---------- лицо: моргание, взгляд, рот при речи (рисуется поверх пластилинового лица) ----------
_face = {}
def find_face(key, s):
    """Глаза (тёмные круглые точки внутри лица) и рот (тёмно-красное место под носом). None — лица не видно."""
    if key in _face: return _face[key]
    import cv2
    a = np.asarray(s); rgb = a[..., :3]; al = a[..., 3] > 128; h, w = al.shape
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV); res = None
    skin = al & (hsv[..., 0] < 22) & (hsv[..., 1] > 45) & (hsv[..., 1] < 200) & (hsv[..., 2] > 140); skin[int(h * .5):] = False
    n, cc, st, _ = cv2.connectedComponentsWithStats(skin.astype(np.uint8), 8)
    if n > 1:
        f = max(range(1, n), key=lambda i: st[i, 4]); fx, fy, fw, fh, fa = st[f]
        if fa > 200:
            face = (cc == f).astype(np.uint8)
            filled = face.copy(); cnts, _ = cv2.findContours(face, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            cv2.drawContours(filled, cnts, -1, 1, -1)
            holes = (filled > 0) & (face == 0) & (hsv[..., 2] < 110)      # тёмное внутри лица
            m, cc2, st2, cen = cv2.connectedComponentsWithStats(holes.astype(np.uint8), 8)
            eyes = []
            for i in range(1, m):
                x, y, ww, hh, ar = st2[i]
                if 3 < ar < fa * .03 and max(ww, hh) / max(1, min(ww, hh)) < 1.8 and fy + fh * .15 < cen[i][1] < fy + fh * .7:
                    eyes.append((cen[i][0], cen[i][1], max(ww, hh) / 2, ar))
            eyes.sort(key=lambda e: -e[3]); eyes = eyes[:2]
            if len(eyes) == 2 and not (abs(eyes[0][1] - eyes[1][1]) < fh * .12 and abs(eyes[0][0] - eyes[1][0]) > fw * .15): eyes = eyes[:1]
            if len(eyes) == 1:                                   # профиль: один глаз, рот — впереди-внизу лица
                (x, y, r, _), right = eyes[0], eyes[0][0] > fx + fw / 2
                res = dict(eyes=[(x, y, r)], skin=tuple(np.median(rgb[face > 0], 0).astype(int)), profile=True,
                           mx=x + (fw * .16 if right else -fw * .16), my=y + fh * .33, d=max(fw * .3, 6), fw=fw)
            elif len(eyes) == 2:
                skin_c = np.median(rgb[face > 0], 0).astype(int)
                ex = np.mean([e[0] for e in eyes]); ey = np.mean([e[1] for e in eyes])
                dist = abs(eyes[0][0] - eyes[1][0]) if len(eyes) == 2 else fw * .3
                # рот: тёмно-красные пиксели под глазами
                ys, xs = np.mgrid[0:h, 0:w]
                zone = (filled > 0) & (ys > ey + dist * .45) & (ys < fy + fh) & (abs(xs - ex) < dist * .9)
                mouth = zone & (hsv[..., 2] < np.median(hsv[..., 2][face > 0]) * .8) & ((hsv[..., 0] < 12) | (hsv[..., 0] > 165))
                if mouth.sum() >= 3: mx, my = xs[mouth].mean(), ys[mouth].mean()
                else: mx, my = ex, min(fy + fh * .85, ey + dist * .8)
                res = dict(eyes=[e[:3] for e in eyes], skin=tuple(skin_c), mx=mx, my=my, d=max(dist, 6), fw=fw)
    _face[key] = res; return res

def animate_face(s, f, t, open_amt, seed):
    """Моргает раз в 3–5 с, иногда переводит взгляд, рот открывается по громкости речи."""
    if not f: return s
    s = s.copy(); d = ImageDraw.Draw(s); sk = f['skin'] + (255,)
    ph = (t + seed * 1.37) % (3.2 + (seed % 3) * .7)
    blink = ph < .13
    look = int(round(1.5 * math.sin(t * .6 + seed))) if (int(t / 2.5 + seed) % 3 == 0) else 0
    for (x, y, r) in f['eyes']:
        r = max(2, r * 1.05)
        if blink:
            d.ellipse([x - r - 1, y - r - 1, x + r + 1, y + r + 1], fill=sk)
            d.line([(x - r, y), (x + r, y)], fill=(60, 35, 30, 255), width=max(1, int(r * .5)))
        elif look:
            d.ellipse([x - r - 1, y - r - 1, x + r + 1, y + r + 1], fill=sk)
            d.ellipse([x - r + look, y - r, x + r + look, y + r], fill=(35, 25, 25, 255))
    if open_amt is not None and f.get('profile'):            # профиль: маленький рот открывается по громкости
        if open_amt > .15:
            mw, mh = f['d'] * .32, max(2, f['d'] * .3 * open_amt)
            d.ellipse([f['mx'] - mw / 2, f['my'] - mh / 2, f['mx'] + mw / 2, f['my'] + mh / 2], fill=(110, 35, 40, 255))
    elif open_amt is not None:
        mw = f['d'] * .55; mh = max(1.5, f['d'] * .45 * open_amt)
        x, y = f['mx'], f['my']
        d.ellipse([x - mw * .6, y - f['d'] * .16, x + mw * .6, y + f['d'] * .2], fill=sk)      # стереть старый рот
        if open_amt < .12: d.arc([x - mw / 2, y - mw * .3, x + mw / 2, y + mw * .3], 20, 160, fill=(120, 40, 40, 255), width=2)
        else: d.ellipse([x - mw / 2, y - mh / 2, x + mw / 2, y + mh / 2], fill=(110, 35, 40, 255))
    return s

_env = {}
def envelope(wav):
    """Громкость реплики 24 раза в секунду (0..1) — для движения рта."""
    if wav not in _env:
        try:
            import soundfile as sf
            a, sr = sf.read(wav); a = a if a.ndim == 1 else a.mean(1); hop = sr // FPS
            e = np.array([np.sqrt((a[i:i + hop] ** 2).mean()) for i in range(0, len(a) - hop, hop)])
            _env[wav] = np.clip(e / (np.percentile(e, 95) + 1e-6), 0, 1)
        except Exception: _env[wav] = None
    return _env[wav]

_pc = {}
def prop_sprite(sheet, i, h):
    if (sheet, i) not in _pc:
        img = np.asarray(Image.open(f'agent/assets/clay/bg/bg_{sheet}.jpg').convert('RGB'))
        if sheet in ('props_street', 'props_nature', 'props_home'):         # зелёные листы предметов: каждый предмет отдельно
            from cut_sheet import best_items
            for j, s in enumerate(best_items(img)): _pc[(sheet, j + 1)] = s
        for j, (x0, y0, x1, y1) in enumerate(panels(img) if sheet not in ('props_street', 'props_nature', 'props_home') else []):
            s = cut(img[y0 + 14:y1 - 14, x0 + 14:x1 - 14])
            if s: _pc[(sheet, j + 1)] = s
    s = _pc[(sheet, i)]; k = h * H / s.height
    return s.resize((int(s.width * k), int(s.height * k)), Image.LANCZOS)

def wind_warp(s, t, amp):
    """Ветер: нижняя часть (подол, одежда) колышется синусом; верх неподвижен."""
    if amp <= 0: return s
    a = np.asarray(s); h = a.shape[0]; out = np.zeros_like(a)
    for y in range(h):
        k = max(0.0, (y / h - .6) / .4) ** 2
        dx = int(round(amp * k * math.sin(t * 1.6 + y * .02)))
        out[y] = np.roll(a[y], dx, axis=0)
    return Image.fromarray(out, 'RGBA')

def breathe(s, t, ph):
    """Дыхание: растягивается только верх фигуры на 0–3 px, ноги и низ неподвижны (без дрожи)."""
    k = (1 + math.sin(t * 2.0 + ph)) / 2; dy = int(round(k * 3))
    if dy == 0: return s
    top = s.crop((0, 0, s.width, s.height // 2)); bot = s.crop((0, s.height // 2, s.width, s.height))
    out = Image.new('RGBA', (s.width, s.height + dy)); out.paste(top.resize((s.width, top.height + dy), Image.LANCZOS), (0, 0)); out.paste(bot, (0, top.height + dy))
    return out

def actor_frame(a, t):
    """Поза актёра в момент t: (картинка, x 0..1)."""
    hero, x, flip, img = a['hero'], a.get('x', .5), a.get('flip', False), None
    a['_moving'] = False; a['_bob'] = 0                                   # каждый кадр заново — смещения не накапливаются (иначе «взлетает»)
    for act in a['acts']:
        kind, t0, t1 = act[0], act[1], act[2]
        if t < t0: break
        q = min(1, (t - t0) / max(1e-3, t1 - t0))
        if kind == 'walk':                         # ["walk",t0,t1,x_from,x_to]
            x0, x1 = act[3], act[4]; flip = x1 < x0
            if t <= t1:
                cyc, st = WALKMAP.get(hero, (WALK['W'], 9))
                ac = .12; vm = 1 / (1 - ac)              # ровный шаг: плавный разгон и остановка, середина — постоянная скорость
                e = vm * q * q / (2 * ac) if q < ac else (1 - vm * (1 - q) ** 2 / (2 * ac) if q > 1 - ac else vm * (q - ac / 2))
                x = x0 + (x1 - x0) * e
                dist = abs(x1 - x0) * e * W; stride = HEIGHT[hero] * H * .22   # кадр шага — по пройденному пути, ноги не скользят
                ph = dist / stride; img = ('W', cyc[int(ph) % len(cyc)]); a['_bob'] = .006 * abs(math.sin(ph * math.pi)); a['_moving'] = True
            else: x = x1; img = ('W', WALKMAP.get(hero, (0, 9))[1]); a['_bob'] = 0
        elif kind == 'pose':                       # ["pose",t0,t1,"D",2,("hold"|"-"),("mirror")] — держит позу
            if t <= t1 or (len(act) > 5 and act[5] == 'hold'): img = (act[3], act[4]); a['_mir'] = 'mirror' in act[5:]
        elif kind == 'seq':                        # ["seq",t0,t1,"D",[6,7]] — поза за позой
            fr = act[4]; img = (act[3], fr[min(len(fr) - 1, int(q * len(fr)))])
        elif kind == 'talk':                       # ["talk",t0,t1,"T"] — рот открыт/закрыт
            base = act[4] if len(act) > 4 else 1
            img = ('T', base + (1 if (int(t * 7) % 2 and t <= t1) else 0))
        elif kind == 'carry':                      # ["carry",t0,t1,x_from,x_to,"P",2] — несёт: поза листа + шаг-покачивание
            x0, x1 = act[3], act[4]; flip = x1 < x0; x = x0 + (x1 - x0) * q if t <= t1 else x1
            img = (act[5], act[6]); a['_bob'] = abs(math.sin((t - t0) * 6)) * .006 if t <= t1 else 0; a['_moving'] = t <= t1
        elif kind in ('run', 'push', 'pull', 'tow'):   # ["run"|"push"|"pull"|"tow",t0,t1,x_from,x_to] — цикл шагов по пройденному пути (лист M / PP; панели — actmap.json)
            x0, x1 = act[3], act[4]
            stride, bob = {'run': (.34, .010), 'push': (.14, .004), 'pull': (.12, .003), 'tow': (.12, .003)}[kind]
            cyc = amap(hero, kind); sheet = 'M' if kind == 'run' else 'PP'
            if not cyc and kind == 'push': cyc, sheet = [4], 'P'           # нет цикла — поза «толкает тележку» из листа P
            if not cyc: cyc = amap(hero, 'pull') or [1]
            backward = kind == 'pull' and amap(hero, 'pull_faces', 'load') == 'load'
            flip = (x1 > x0) if backward else (x1 < x0)          # тянет лицом к грузу — идёт спиной вперёд
            if t <= t1:
                x = x0 + (x1 - x0) * q; ph = abs(x1 - x0) * q * W / (HEIGHT[hero] * H * stride)
                img = (sheet, cyc[int(ph) % len(cyc)]); a['_bob'] = bob * abs(math.sin(ph * math.pi)); a['_moving'] = True
            else: x = x1; img = (sheet, 1) if sheet != 'P' else ('P', 4)
        elif kind in ('sit_down', 'stand_up'):     # ["sit_down",t0,t1,"floor"|"knees"|"stool"] / ["stand_up",t0,t1] — переход по фазам, потом держит позу
            end = amap(hero, 'sit_' + (act[3] if len(act) > 3 else 'floor'), 4)
            fr = [1, 2, 3, end] if kind == 'sit_down' else [a.get('_seat', 4), 7, 2, 1]
            if kind == 'sit_down': a['_seat'] = end
            img = ('SIT', fr[min(len(fr) - 1, int(q * len(fr)))])
        elif kind == 'wudu':                       # ["wudu",t0,t1] — омовение по порядку: руки, рот, нос, лицо, правая, левая рука, голова, уши, ноги
            fr = amap(hero, 'wudu', [2, 3, 4, 5, 6, 7, 8, 9, 10])
            img = ('WU', fr[min(len(fr) - 1, int(q * len(fr)))]) if t <= t1 else ('WU', 1)
        elif kind == 'greet':                      # ["greet",t0,t1,("hand"|"heart"|"wave")] — приветствие
            img = ('G', {'heart': 2, 'hand': 3, 'wave': 4}.get(act[3] if len(act) > 3 else 'heart', 2)) if t <= t1 else ('G', 1)
        elif kind in ('walk_in', 'walk_out'):      # ["walk_in"|"walk_out",t0,t1] — идёт к камере / уходит вглубь (лист M 8–9 / 10)
            if t <= t1:
                img = ('M', (8, 9)[int((t - t0) * 3) % 2]) if kind == 'walk_in' else ('M', 10)
                a['_bob'] = .005 * abs(math.sin((t - t0) * 6)); a['_moving'] = True
        elif kind == 'face':                       # ["face",t0,t1,"left"/"right"]
            flip = act[3] == 'left'
    if img is None: img = ('T', 1)
    # длинная речь без движения выглядит мёртво: во время речи раз в ~3 с герой жестикулирует (поза того же листа)
    if a.get('_open') is not None and img in GESTURE and 1.4 < (t + sum(map(ord, hero)) % 3) % 3.4 < 2.6: img = GESTURE[img]
    if a.get('_mir') and img and img[0] in ('Q', 'K', 'SB', 'RB', 'S', 'R', 'WU', 'SIT', 'G'): flip = not flip   # поза нарисована зеркально
    a['_mir'] = False
    s = place(hero, img[0], img[1], flip)
    key = (img, flip)
    if a.get('_key') not in (None, key) and not a['_moving']: a['_from'], a['_tchg'] = a.get('_last'), t   # смена позы
    a['_key'] = key
    if a.get('_from') is not None and t - a['_tchg'] < .15 and .8 < a['_from'].height / s.height < 1.25 and .7 < a['_from'].width / s.width < 1.4:   # плавный переход похожих поз; сильно разные — сразу
        q = (t - a['_tchg']) / .15; A = a['_from']; Wd, Hd = max(A.width, s.width), max(A.height, s.height)
        c1 = Image.new('RGBA', (Wd, Hd)); c1.alpha_composite(A, ((Wd - A.width) // 2, Hd - A.height))
        c2 = Image.new('RGBA', (Wd, Hd)); c2.alpha_composite(s, ((Wd - s.width) // 2, Hd - s.height))
        s = Image.blend(c1, c2, q)
    a['_last'] = place(hero, img[0], img[1], flip)
    f = find_face((hero, img[0], img[1], flip, s.size), s)
    s = animate_face(s, f, t, a.get('_open'), sum(map(ord, hero)) % 7)
    # лицо не видно (профиль/спиной) — тело НЕ двигаем: ноги стоят на месте, говорит только голос
    return s, x

def clouds(fr, t, seed=1):
    rng = np.random.default_rng(seed); ov = Image.new('RGBA', (W, H)); d = ImageDraw.Draw(ov)
    for i in range(5):
        cx = (rng.uniform(0, W) + t * rng.uniform(8, 18)) % (W + 400) - 200; cy = rng.uniform(40, H * .22)
        for j in range(4): d.ellipse([cx + j * 50 - 80, cy - 25 - (j % 2) * 15, cx + j * 50 + 40, cy + 35], fill=(255, 250, 240, 60))
    fr.alpha_composite(ov.filter(ImageFilter.GaussianBlur(14)))

def birds(fr, t, n, seed=2):
    if not n: return
    rng = np.random.default_rng(seed); d = ImageDraw.Draw(fr)
    for i in range(n):
        x = (rng.uniform(0, W) + t * rng.uniform(70, 120)) % (W + 200) - 100; y = rng.uniform(H * .08, H * .3) + 10 * math.sin(t * 1.5 + i)
        wing = 12 * math.sin(t * 10 + i * 2)
        d.line([(x - 16, y - wing), (x, y), (x + 16, y - wing)], fill=(70, 55, 45, 255), width=4)

def dust(fr, t, seed=3):
    rng = np.random.default_rng(seed); d = ImageDraw.Draw(fr)
    for i in range(40):
        x = (rng.uniform(0, W) + t * rng.uniform(5, 25)) % W; y = (rng.uniform(H * .3, H) - t * rng.uniform(3, 9)) % H
        r = rng.uniform(1.5, 3.5); d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 240, 210, int(60 + 40 * math.sin(t * 2 + i))))

FONT = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 46)
def subtitle(fr, who, text, avoid=()):
    d = ImageDraw.Draw(fr); words = (text if who == 'Рассказчик' else who + ': ' + text).split(); rows, cur = [], ''
    for w in words:
        if d.textlength(cur + ' ' + w, font=FONT) > W * .78 and cur: rows.append(cur); cur = w
        else: cur = (cur + ' ' + w).strip()
    rows.append(cur); rows = rows[-2:]; y = H - 50 - 62 * len(rows); y2 = H - 32
    # субтитры не закрывают героев: если внизу герой — плашка уходит наверх
    if any(ry1 > y - 18 and rx1 > W * .08 and rx0 < W * .92 for (rx0, ry0, rx1, ry1) in avoid): y, y2 = 40 + 18, 40 + 18 + 62 * len(rows) + 14
    ov = Image.new('RGBA', fr.size); ImageDraw.Draw(ov).rounded_rectangle([W * .08, y - 18, W * .92, y2], 26, fill=(20, 20, 30, 150))
    fr.alpha_composite(ov); d = ImageDraw.Draw(fr)
    for r in rows: d.text(((W - d.textlength(r, font=FONT)) / 2, y), r, font=FONT, fill='white'); y += 62

def render(EP):
    global DUR, AUD, JIT
    JIT = []
    D = f'episodes/{EP}'; S = json.load(open(f'{D}/script.json'))
    BN, USE = choose_bg(S, EP)
    for n in BN: print('фон:', n)
    SE = expand_salah(S) + [n for n in BN if 'ОШИБКА' in n]
    GN = fix_ground(S)
    for n in GN: print('земля:', n)
    for n in auto_decor(S, EP): print('детали:', n)
    E = SE + qa(S) + [n for n in GN if 'ОШИБКА' in n]
    if E: print('ОШИБКИ ПРОВЕРКИ (рендер остановлен):\n' + '\n'.join(E)); sys.exit(1)
    DUR = json.load(open(f'{D}/tts/durations.json')) if os.path.exists(f'{D}/tts/durations.json') else {}; AUD = []
    os.makedirs(f'output/{EP}', exist_ok=True)
    ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                           '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p', f'output/{EP}/clip.mp4'], stdin=subprocess.PIPE)
    T0 = 0
    for sh in S['shots']:
        if sh.get('lines'):                         # реплики: длительность по озвучке, субтитры по времени
                lt, subs = sh.get('start', .4), []
                for i, (who, text) in enumerate(sh['lines']):
                    dd = DUR.get(f"{sh['id']}_{i}", max(1.5, len(text) / 14)); subs.append((lt, dd, who, text)); AUD.append((T0 + lt, f"{D}/tts/{sh['id']}_{i}.wav")); lt += dd + .35
                sh['subs'] = subs; sh['_wavs'] = [f"{D}/tts/{sh['id']}_{i}.wav" for i in range(len(sh['lines']))]
                sh['dur'] = lt + .5 if not sh.get('actors') else max(sh.get('dur', 0), lt + .3)   # пустой кадр не затягиваем
        ends = [a['_salah_end'] for a in sh.get('actors', []) if '_salah_end' in a]
        if ends: sh['dur'] = max(sh.get('dur', 0), max(ends) + .6)       # намаз не обрывается
        T0 += sh['dur']
    TOTAL = T0
    # непрерывность: тот же фон в соседних кадрах → герой начинает там, где закончил (без скачков и «раздвоения»)
    for k in range(1, len(S['shots'])):
        pv, sh = S['shots'][k - 1], S['shots'][k]
        if pv['bg'] != sh['bg']: continue
        ends = {}
        for a in pv.get('actors', []):
            _, xe = actor_frame(dict(a), pv['dur'] - .01); ends[a['hero']] = xe
        for a in sh.get('actors', []):
            if a['hero'] in ends and a['acts'] and a['acts'][0][0] != 'walk' and abs(a.get('x', .5) - ends[a['hero']]) > .01:
                print(f"непрерывность: кадр {sh.get('id')}: {a['hero']} {a.get('x', .5):.2f}→{ends[a['hero']]:.2f}"); a['x'] = round(ends[a['hero']], 3)
    # герои не стоят друг в друге: идущий останавливается рядом, а не внутри другого героя
    for sh in S['shots']:
        acts = sh.get('actors', [])
        for a in acts:
            for act in a['acts']:
                if act[0] != 'walk': continue
                for b in acts:
                    if b is a: continue
                    _, xb = actor_frame(dict(b), act[2]); need = (HEIGHT[a['hero']] + HEIGHT[b['hero']]) * .2 * H / W
                    if abs(act[4] - xb) < need:
                        new = xb + need * (1 if act[3] > xb else -1)
                        print(f"расстановка: кадр {sh.get('id')}: {a['hero']} останавливается в {new:.2f} (был бы в {b['hero']})"); act[4] = round(new, 3)
    T0 = 0; LAST = None
    for k, sh in enumerate(S['shots']):
        bg = Image.open(sh['bg']).convert('RGB'); s_ = max(W * 1.06 / bg.width, H * 1.06 / bg.height)
        bg = bg.resize((int(bg.width * s_), int(bg.height * s_)), Image.LANCZOS)
        tint = np.asarray(bg.resize((32, 18))).reshape(-1, 3).mean(0); tint = (tint / tint.mean()) ** .35 * (tint.mean() / 150) ** .25
        ground = sh.get('ground', .93) * H
        dur = sh['dur']; n = int(dur * FPS)
        for f in range(n):
            t = f / FPS; e = t / dur
            ox = (bg.width - W) * (.3 + .4 * e) if sh.get('pan', 1) else (bg.width - W) / 2
            fr = bg.crop((int(ox), int((bg.height - H) * .5), int(ox) + W, int((bg.height - H) * .5) + H)).convert('RGBA')
            if sh.get('clouds', 1): clouds(fr, t + T0, k)
            birds(fr, t + T0, sh.get('birds', 2))
            for pr in sh.get('props', []):          # предметы из листов (корзина, кувшин…) — стоят на земле
                ps = prop_sprite(pr['sheet'], pr['i'], pr.get('h', .12))
                gy = ground + (.03 * H if pr.get('front') else 0)
                fr.alpha_composite(ps, (int(pr['x'] * W - ps.width / 2), int(gy - ps.height)))
            rects = []
            for i, a in enumerate(sorted(sh.get('actors', []), key=lambda a: a.get('z', 0))):
                a['_open'] = None
                for (lt, ld, who, _), wav in zip(sh.get('subs', []), sh.get('_wavs', [])):
                    if who == a.get('who') and lt <= t <= lt + ld:
                        env = envelope(wav); j = int((t - lt) * FPS)
                        a['_open'] = float(env[j]) if env is not None and j < len(env) else .5 * (1 + math.sin(t * 22)) * .8
                s, x = actor_frame(a, t)
                s = breathe(s, t, i * 1.7)
                arr = np.asarray(s).astype(np.float32); arr[..., :3] = np.clip(arr[..., :3] * tint, 0, 255); s = Image.fromarray(arr.astype(np.uint8), 'RGBA')
                s = wind_warp(s, t + i, sh.get('wind', 1) * 2.0)
                JIT.append((sh.get('id'), a['hero'], round(t, 3), round(ground - (a.get('dy', 0) - a.get('_bob', 0)) * H, 2), a.get('_moving', False)))
                px, py = int(x * W - s.width / 2), int(ground - s.height + (a.get('dy', 0) - a.get('_bob', 0)) * H)
                fr.alpha_composite(s, (px, py)); rects.append((px, py, px + s.width, py + s.height))
            dust(fr, t + T0, k + 7)
            for (lt, ld, who, text) in sh.get('subs', []):
                if lt <= t <= lt + ld: subtitle(fr, who, text, rects)
            if t < .4 and k == 0: fr = Image.blend(Image.new('RGBA', fr.size, 'black'), fr, t / .4)
            same = k > 0 and S['shots'][k - 1]['bg'] == sh['bg']   # тот же фон → прямая склейка (иначе герои «раздваиваются»)
            if k > 0 and t < .4 and LAST is not None and not same: fr = Image.blend(LAST, fr, t / .4)   # мягкая смена кадра
            if T0 + t > TOTAL - .6: fr = Image.blend(fr, Image.new('RGBA', fr.size, 'black'), min(1, (T0 + t - TOTAL + .6) / .6))
            ff.stdin.write(fr.convert('RGB').tobytes())
            if f == n - 1: LAST = fr
        T0 += dur
    ff.stdin.close(); ff.wait()
    bad = jitter_check(JIT)
    if bad: print('ОШИБКИ ДВИЖЕНИЯ (видео не выпускается):\n' + '\n'.join(bad[:20])); sys.exit(1)
    out = f'output/{EP}/{EP}.mp4'; parts = [(lt, w) for lt, w in AUD if os.path.exists(w)]
    if parts:
        cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-i', f'output/{EP}/clip.mp4'] + sum([['-i', w] for _, w in parts], [])
        fl = ''.join(f'[{i+1}:a]adelay={int(lt*1000)}|{int(lt*1000)}[a{i}];' for i, (lt, _) in enumerate(parts))
        fl += ''.join(f'[a{i}]' for i in range(len(parts))) + f'amix=inputs={len(parts)}:normalize=0,apad[a]'
        subprocess.run(cmd + ['-filter_complex', fl, '-map', '0:v', '-map', '[a]', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-shortest', out], check=True)
    else: os.replace(f'output/{EP}/clip.mp4', out)
    for sh in S['shots']:                              # учёт: какие фоны уже были — в следующих сериях берутся другие
        n = os.path.basename(sh['bg'])[3:-4]; USE[n] = USE.get(n, 0) + 1
    json.dump(USE, open(USAGE_F, 'w'), ensure_ascii=False, indent=1)
    print(out, round(T0, 1), 's')

if __name__ == '__main__':
    render(sys.argv[1])
