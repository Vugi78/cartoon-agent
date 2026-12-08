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
STAND = {'W': range(1, 10), 'T': range(1, 11), 'X': range(1, 6), 'D': [1, 2, 3, 4, 5, 10], 'P': [2, 7, 8, 10], 'E': range(1, 11)}
WALK = {'W': list(range(1, 9))}
# кадры ходьбы по листам W (шаг/проход чередуются) и поза «стоит боком»; лист проверен глазами 08.12
WALKMAP = {'yusuf': ([4, 8, 5, 9], 3), 'ahmad': ([3, 6, 4, 7], 6), 'mahmud': ([2, 4, 3, 5, 7, 4], 4), 'timur': ([2, 3, 5, 4, 7, 9], 9),
           'halima': ([5, 8, 6, 9, 7, 8], 9), 'maryam': ([1, 2, 3, 4, 5, 6, 7, 8], 9), 'amina': ([1, 2, 3, 5, 6, 7], 9)}
_cache, _scale = {}, {}
PROPS = json.load(open('agent/assets/clay/props.json')) if os.path.exists('agent/assets/clay/props.json') else {}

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
        if (hero, sheet) not in _scale:              # масштаб листа: по стоящим позам
            hs = [_cache[(hero, sheet, j)].height for j in STAND.get(sheet, []) if (hero, sheet, j) in _cache]
            _scale[(hero, sheet)] = (HEIGHT[hero] * H) / (np.median(hs) if hs else max(c.height for kk, c in _cache.items() if kk[:2] == (hero, sheet)))
    return _cache.get(k) or _cache[(hero, sheet, 1)]

def place(hero, sheet, i, flip=False):
    s = sprite(hero, sheet, i); sc = _scale[(hero, sheet)]
    s = s.resize((max(1, int(s.width * sc)), max(1, int(s.height * sc))), Image.LANCZOS)
    return s.transpose(Image.FLIP_LEFT_RIGHT) if flip else s

_pc = {}
def prop_sprite(sheet, i, h):
    if (sheet, i) not in _pc:
        img = np.asarray(Image.open(f'agent/assets/clay/bg/bg_{sheet}.jpg').convert('RGB'))
        for j, (x0, y0, x1, y1) in enumerate(panels(img)):
            s = cut(img[y0 + 14:y1 - 14, x0 + 14:x1 - 14])
            if s: _pc[(sheet, j + 1)] = s
    s = _pc[(sheet, i)]; k = h * H / s.height
    return s.resize((int(s.width * k), int(s.height * k)), Image.LANCZOS)

def wind_warp(s, t, amp):
    """Ветер: нижняя часть (подол, одежда) колышется синусом; верх неподвижен."""
    if amp <= 0: return s
    a = np.asarray(s); h = a.shape[0]; out = np.zeros_like(a)
    for y in range(h):
        k = max(0.0, (y / h - .45) / .55) ** 1.6
        dx = int(round(amp * k * math.sin(t * 3.1 + y * .045)))
        out[y] = np.roll(a[y], dx, axis=0)
    return Image.fromarray(out, 'RGBA')

def breathe(s, t, ph):
    k = 1 + .012 * math.sin(t * 2.2 + ph)
    return s.resize((s.width, max(1, int(s.height * k))), Image.BILINEAR)

def actor_frame(a, t):
    """Поза актёра в момент t: (картинка, x 0..1)."""
    hero, x, flip, img = a['hero'], a.get('x', .5), a.get('flip', False), None
    for act in a['acts']:
        kind, t0, t1 = act[0], act[1], act[2]
        if t < t0: break
        q = min(1, (t - t0) / max(1e-3, t1 - t0))
        if kind == 'walk':                         # ["walk",t0,t1,x_from,x_to]
            x0, x1 = act[3], act[4]; flip = x1 < x0
            if t <= t1:
                cyc, st = WALKMAP.get(hero, (WALK['W'], 9)); x = x0 + (x1 - x0) * q; img = ('W', cyc[int((t - t0) * 7) % len(cyc)])
            else: x = x1; img = ('W', WALKMAP.get(hero, (0, 9))[1])
        elif kind == 'pose':                       # ["pose",t0,t1,"D",2] — держит позу
            img = (act[3], act[4]) if t <= t1 or len(act) < 6 else img
            if t > t1 and len(act) > 5 and act[5] == 'hold': img = (act[3], act[4])
        elif kind == 'seq':                        # ["seq",t0,t1,"D",[6,7]] — поза за позой
            fr = act[4]; img = (act[3], fr[min(len(fr) - 1, int(q * len(fr)))])
        elif kind == 'talk':                       # ["talk",t0,t1,"T"] — рот открыт/закрыт
            base = act[4] if len(act) > 4 else 1
            img = ('T', base + (1 if (int(t * 7) % 2 and t <= t1) else 0))
        elif kind == 'carry':                      # ["carry",t0,t1,x_from,x_to,"P",2] — несёт: поза листа + шаг-покачивание
            x0, x1 = act[3], act[4]; flip = x1 < x0; x = x0 + (x1 - x0) * q if t <= t1 else x1
            img = (act[5], act[6]); a['_bob'] = abs(math.sin((t - t0) * 6)) * .006 if t <= t1 else 0
        elif kind == 'face':                       # ["face",t0,t1,"left"/"right"]
            flip = act[3] == 'left'
    if img is None: img = ('T', 1)
    if a.get('_talk') and img[0] == 'T':           # говорит: рот открыт/закрыт по слогам
        base = img[1] if img[1] % 2 else img[1] - 1
        img = ('T', base + (int(t * 7.5) % 2))
    s = place(hero, img[0], img[1], flip)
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
def subtitle(fr, who, text):
    d = ImageDraw.Draw(fr); words = (text if who == 'Рассказчик' else who + ': ' + text).split(); rows, cur = [], ''
    for w in words:
        if d.textlength(cur + ' ' + w, font=FONT) > W * .78 and cur: rows.append(cur); cur = w
        else: cur = (cur + ' ' + w).strip()
    rows.append(cur); rows = rows[-2:]; y = H - 50 - 62 * len(rows)
    ov = Image.new('RGBA', fr.size); ImageDraw.Draw(ov).rounded_rectangle([W * .08, y - 18, W * .92, H - 32], 26, fill=(20, 20, 30, 150))
    fr.alpha_composite(ov); d = ImageDraw.Draw(fr)
    for r in rows: d.text(((W - d.textlength(r, font=FONT)) / 2, y), r, font=FONT, fill='white'); y += 62

def render(EP):
    global DUR, AUD
    D = f'episodes/{EP}'; S = json.load(open(f'{D}/script.json'))
    E = qa(S)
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
                sh['subs'] = subs; sh['dur'] = max(sh.get('dur', 0), lt + .3)
        T0 += sh['dur']
    TOTAL = T0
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
                fr.alpha_composite(ps, (int(pr['x'] * W - ps.width / 2), int(ground - ps.height)))
            for i, a in enumerate(sorted(sh.get('actors', []), key=lambda a: a.get('z', 0))):
                a['_talk'] = any(lt <= t <= lt + ld for (lt, ld, who, _) in sh.get('subs', []) if who == a.get('who'))
                s, x = actor_frame(a, t)
                s = breathe(s, t, i * 1.7)
                arr = np.asarray(s).astype(np.float32); arr[..., :3] = np.clip(arr[..., :3] * tint, 0, 255); s = Image.fromarray(arr.astype(np.uint8), 'RGBA')
                s = wind_warp(s, t + i, sh.get('wind', 1) * 3.0)
                fr.alpha_composite(s, (int(x * W - s.width / 2), int(ground - s.height + (a.get('dy', 0) - a.get('_bob', 0)) * H)))
            dust(fr, t + T0, k + 7)
            for (lt, ld, who, text) in sh.get('subs', []):
                if lt <= t <= lt + ld: subtitle(fr, who, text)
            if t < .4 and k == 0: fr = Image.blend(Image.new('RGBA', fr.size, 'black'), fr, t / .4)
            if k > 0 and t < .4 and LAST is not None: fr = Image.blend(LAST, fr, t / .4)   # мягкая смена кадра
            if T0 + t > TOTAL - .6: fr = Image.blend(fr, Image.new('RGBA', fr.size, 'black'), min(1, (T0 + t - TOTAL + .6) / .6))
            ff.stdin.write(fr.convert('RGB').tobytes())
            if f == n - 1: LAST = fr
        T0 += dur
    ff.stdin.close(); ff.wait()
    out = f'output/{EP}/{EP}.mp4'; parts = [(lt, w) for lt, w in AUD if os.path.exists(w)]
    if parts:
        cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-i', f'output/{EP}/clip.mp4'] + sum([['-i', w] for _, w in parts], [])
        fl = ''.join(f'[{i+1}:a]adelay={int(lt*1000)}|{int(lt*1000)}[a{i}];' for i, (lt, _) in enumerate(parts))
        fl += ''.join(f'[a{i}]' for i in range(len(parts))) + f'amix=inputs={len(parts)}:normalize=0,apad[a]'
        subprocess.run(cmd + ['-filter_complex', fl, '-map', '0:v', '-map', '[a]', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-shortest', out], check=True)
    else: os.replace(f'output/{EP}/clip.mp4', out)
    print(out, round(T0, 1), 's')

if __name__ == '__main__':
    render(sys.argv[1])
