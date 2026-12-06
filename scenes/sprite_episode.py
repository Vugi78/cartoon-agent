"""Серия из готовых картинок (Gemini): фоны-интерьеры, улицы из домов и деревьев, небо, герои-спрайты.
Движение: камера (медленный наезд и панорама), дыхание героев, говорящий герой покачивается; свет по времени суток;
субтитры; звук без музыки (фон, голоса). python3 scenes/sprite_episode.py <ep>"""
import json, math, os, random, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageChops
from scipy.io import wavfile

EP = sys.argv[1]; D = f'episodes/{EP}'; A = 'agent/assets'
S = json.load(open(f'{D}/script.json', encoding='utf-8'))
DUR = json.load(open(f'{D}/tts/durations.json'))
W, H, FPS = 1920, 1080, 24
BW, BH = int(W * 1.12), int(H * 1.12)
FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
FONT_R = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
ACTOR_OF = {'Марьям': 'maryam', 'Юсуф': 'yusuf', 'Дедушка': 'mahmud', 'Мама': 'amina', 'Халима': 'halima', 'Отец': 'ahmad'}
rnd = random.Random(7)


def font(sz, bold=True):
    return ImageFont.truetype(FONT if bold else FONT_R, sz)


def cover(im, w, h):
    s = max(w / im.width, h / im.height)
    im = im.resize((int(im.width * s) + 1, int(im.height * s) + 1), Image.LANCZOS)
    x, y = (im.width - w) // 2, (im.height - h) // 2
    return im.crop((x, y, x + w, y + h))


def sky_img(name):
    if name == 'night':
        g = np.linspace(0, 1, BH)[:, None]
        top, bot = np.array([14, 20, 48]), np.array([52, 62, 110])
        arr = (top * (1 - g) + bot * g)[:, None, :].repeat(BW, 1).reshape(BH, BW, 3)
        im = Image.fromarray(arr.astype(np.uint8)); d = ImageDraw.Draw(im)
        for _ in range(260):
            x, y, r = rnd.randrange(BW), rnd.randrange(int(BH * 0.6)), rnd.choice([1, 1, 2, 2, 3])
            d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 250, 220))
        mx, my = int(BW * 0.78), int(BH * 0.16)
        d.ellipse([mx - 60, my - 60, mx + 60, my + 60], fill=(250, 240, 200)); d.ellipse([mx - 32, my - 70, mx + 88, my + 50], fill=tuple(int(c) for c in top + 4))
        return im.filter(ImageFilter.GaussianBlur(0.6))
    return cover(Image.open(f'{A}/scenery/sky/{name}.jpg').convert('RGB'), BW, BH).filter(ImageFilter.GaussianBlur(2.2))


def sprite(path, h):
    im = Image.open(path).convert('RGBA'); s = h / im.height
    return im.resize((max(1, int(im.width * s)), int(h)), Image.LANCZOS)


QA_ERR = []


def qa_stand(name, sp, base_y, ground_top, building=True):
    """Проверка: предмет стоит на земле (основание ниже линии земли с запасом) и низ спрайта плотный, без висящих теней."""
    if base_y < ground_top + 0.06 * BH:
        QA_ERR.append(f'{name}: основание {base_y:.0f} выше земли ({ground_top:.0f}) — висит в небе')
    a = np.asarray(sp)[..., 3]; rows = np.where((a > 0).any(1))[0]
    if building and sp.height - foot_row(sp) > 0.12 * sp.height:
        QA_ERR.append(f'{name}: основание далеко от низа картинки — проверить посадку')


def foot_row(sp):
    """Строка основания: самая нижняя строка, где предмет занимает ≥15% ширины (стена, а не столбик навеса)."""
    a = np.asarray(sp)[..., 3] > 0; cols = a.any(0).sum() or 1
    full = np.where(a.sum(1) >= 0.15 * cols)[0]
    return int(full[-1]) if len(full) else sp.height - 1


def contact_shadow(im, cx, base_y, w):
    sh_ = Image.new('RGBA', (int(w), int(w * 0.12) + 2)); ImageDraw.Draw(sh_).ellipse([0, 0, sh_.width - 1, sh_.height - 1], fill=(70, 45, 25, 80))
    sh_ = sh_.filter(ImageFilter.GaussianBlur(6)); im.paste(sh_, (int(cx - w / 2), int(base_y - sh_.height / 2)), sh_)


def exterior(shot):
    im = sky_img(shot.get('sky', 'sunny')); d = ImageDraw.Draw(im)
    hz = int(BH * 0.50)                                       # горизонт
    gy = int(BH * 0.56)                                       # начало ровной земли
    pts = [(x, hz - 30 * math.sin(x / 260) - 14 * math.sin(x / 97)) for x in range(0, BW + 20, 20)]
    d.polygon(pts + [(BW, gy + 5), (0, gy + 5)], fill=(222, 190, 140))
    g = np.linspace(0, 1, BH - gy)[:, None, None]
    sand = (np.array([236, 205, 150]) * (1 - g) + np.array([212, 172, 116]) * g).repeat(BW, 1)
    sand += np.random.default_rng(3).normal(0, 4, sand.shape)
    im.paste(Image.fromarray(np.clip(sand, 0, 255).astype(np.uint8)), (0, gy)); d = ImageDraw.Draw(im)
    for _ in range(160):
        x, y = rnd.randrange(BW), rnd.randrange(gy + 10, BH); r = rnd.choice([2, 3, 4])
        d.ellipse([x - r, y - r * 0.6, x + r, y + r * 0.6], fill=(190, 150, 100))
    for k in range(9):
        y = gy + 70 + k * 48; d.arc([-200, y, BW + 200, y + 60], 190, 350, fill=(220, 186, 132), width=3)
    items = [('houses' if not h.startswith('mosque') else 'mosques', h) for h in shot.get('houses', [])]
    n = len(items); xs = np.linspace(0.12, 0.88, n) if n > 1 else [0.5]
    base_house = BH * 0.76                                    # дома стоят на песке, ниже горизонта
    for (sub, name), xf in zip(items, xs):
        sp = sprite(f'{A}/scenery/{sub}/{name}.png', BH * (0.42 if sub == 'houses' else 0.56))
        cx = xf * BW; qa_stand(name, sp, base_house, gy)
        contact_shadow(im, cx, base_house, sp.width * 1.05)
        im.paste(sp, (int(cx - sp.width / 2), int(base_house - foot_row(sp) - 1)), sp)   # стена ставится на землю
    trees = shot.get('trees', [])
    for k, t in enumerate(trees):
        sp = sprite(f'{A}/scenery/trees/{t}.png', BH * rnd.uniform(0.40, 0.52))
        xf = (k + 0.5) / max(1, len(trees)) + rnd.uniform(-0.06, 0.06); base_t = BH * rnd.uniform(0.80, 0.84)
        qa_stand(t, sp, base_t, gy, building=False); contact_shadow(im, xf * BW, base_t, sp.width * 0.6)
        im.paste(sp, (int(xf * BW - sp.width / 2), int(base_t - sp.height)), sp)   # дерево — по стволу
    return im


def card(shot, kind):
    im = sky_img(shot.get('sky', 'sunset')); d = ImageDraw.Draw(im)
    pad = 110; d.rounded_rectangle([pad, pad, BW - pad, BH - pad], radius=40, outline=(255, 245, 220), width=6)
    for k in range(0, BW - 2 * pad, 60):                       # геометрический бордюр
        x = pad + 30 + k
        d.polygon([(x, pad + 24), (x + 14, pad + 38), (x, pad + 52), (x - 14, pad + 38)], outline=(255, 235, 190), width=2)
        d.polygon([(x, BH - pad - 24), (x + 14, BH - pad - 38), (x, BH - pad - 52), (x - 14, BH - pad - 38)], outline=(255, 235, 190), width=2)
    def ctext(y, txt, f, fill=(255, 255, 255)):
        bb = d.textbbox((0, 0), txt, font=f); w = bb[2] - bb[0]
        d.text(((BW - w) / 2 + 3, y + 3), txt, font=f, fill=(60, 40, 30)); d.text(((BW - w) / 2, y), txt, font=f, fill=fill)
    if kind == 'title':
        ctext(BH * 0.36, S['title'], font(120)); ctext(BH * 0.52, 'История из жизни сподвижников', font(52, False))
        ctext(BH * 0.62, S['source'], font(40, False), (255, 240, 210))
    elif kind == 'ayah':
        ctext(BH * 0.30, 'Сура «аль-Хашр», аят 9 (смысл)', font(46, False), (255, 240, 210))
        ctext(BH * 0.42, '«Они отдают предпочтение другим', font(64)); ctext(BH * 0.52, 'перед собой, даже если сами нуждаются»', font(64))
        try:
            fa = ImageFont.truetype(FONT_R, 40, layout_engine=ImageFont.Layout.RAQM)
            lay = Image.new('RGBA', im.size); dl = ImageDraw.Draw(lay)
            bb = dl.textbbox((0, 0), shot['arabic'], font=fa, direction='rtl', language='ar')
            dl.text(((BW - bb[2] + bb[0]) / 2, BH * 0.66), shot['arabic'], font=fa, fill=(255, 255, 255, 150), direction='rtl', language='ar')
            im.paste(lay, (0, 0), lay)
        except Exception as e:
            print('арабский текст пропущен:', e)
    else:
        ctext(BH * 0.34, 'Чему учит история', font(70)); ctext(BH * 0.47, 'Щедрость — делиться, даже когда трудно.', font(56, False))
        ctext(BH * 0.56, 'Аллах любит щедрых.', font(56, False)); ctext(BH * 0.70, S['source'], font(38, False), (255, 240, 210))
    return im


LIGHT = {'evening': ((255, 196, 140), 0.22, 0.0), 'dusk': ((170, 140, 200), 0.28, 0.15), 'night': ((70, 90, 160), 0.45, 0.45),
         'night_lamp': ((80, 90, 150), 0.42, 0.35), 'lamp': ((255, 170, 90), 0.30, 0.28), 'lamp_out': ((255, 170, 90), 0.30, 0.28),
         'dawn': ((255, 190, 170), 0.18, 0.0), 'day': ((255, 255, 255), 0.0, 0.0)}


def apply_light(fr, kind, k_out=0.0):
    col, tint, dark = LIGHT.get(kind, LIGHT['day'])
    if kind == 'lamp_out':
        dark = dark + 0.5 * k_out; tint = tint * (1 - k_out)
    a = np.asarray(fr).astype(np.float32)
    if tint: a = a * (1 - tint) + a * np.array(col) / 255 * tint
    if dark: a *= (1 - dark)
    if kind in ('lamp', 'night_lamp') or (kind == 'lamp_out' and k_out < 1):
        yy, xx = np.ogrid[:H, :W]; g = np.exp(-(((xx - W * 0.35) / (W * 0.45)) ** 2 + ((yy - H * 0.45) / (H * 0.6)) ** 2))
        a += (g * (1 - k_out) * 70)[..., None] * np.array([1.0, 0.75, 0.4])
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def rig_parts(sp):
    """Голова (над шеей) отдельно от тела, ноги (нижние 22%) — на левую и правую половины."""
    a = np.asarray(sp)[..., 3] > 0; h = sp.height
    widths = a.sum(1); top = int(h * 0.14); bot = int(h * 0.48)
    neck = top + int(np.argmin(widths[top:bot] + (widths[top:bot] == 0) * 10 ** 6)) if bot > top else int(h * 0.33)
    leg = int(h * 0.80); cols = np.where(a[leg:].any(0))[0]; mid = int((cols[0] + cols[-1]) / 2) if len(cols) else sp.width // 2
    head = sp.crop((0, 0, sp.width, neck + 6)); body = sp.crop((0, neck, sp.width, leg + 4))
    legL = sp.crop((0, leg, mid, h)); legR = sp.crop((mid, leg, sp.width, h))
    return dict(head=head, body=body, legL=legL, legR=legR, neck=neck, leg=leg, mid=mid, w=sp.width, h=h)


def draw_actor(canvas, a, lt, talk):
    P = a['parts']; x = a['x']; walking = False
    if a.get('walk'):
        x1, t0, t1 = a['walk']; u = min(1, max(0, (lt - t0) / max(0.1, t1 - t0)))
        walking = 0 < u < 1; x = a['x'] + (x1 * BW - a['x']) * (u * u * (3 - 2 * u))
    ph = lt * 9.0 if walking else 0.0
    bob = math.sin(lt * 2.1 + a['ph']) * P['h'] * 0.004 - (abs(math.sin(ph)) * P['h'] * 0.018 if walking else 0)
    if talk: bob -= abs(math.sin(lt * 7.0)) * P['h'] * 0.010
    fy = a['feet'] + bob; left = int(x - P['w'] / 2); top = int(fy - P['h'])
    sh_ = Image.new('RGBA', (int(P['w'] * 0.8), 34)); ImageDraw.Draw(sh_).ellipse([0, 0, sh_.width - 1, 33], fill=(60, 40, 20, 70))
    canvas.paste(sh_.filter(ImageFilter.GaussianBlur(5)), (int(x - sh_.width / 2), int(a['feet']) - 17), sh_.filter(ImageFilter.GaussianBlur(5)))
    lift = P['h'] * 0.03
    oL = (math.sin(ph) * P['w'] * 0.04, -max(0, math.sin(ph)) * lift) if walking else (0, 0)
    oR = (-math.sin(ph) * P['w'] * 0.04, -max(0, -math.sin(ph)) * lift) if walking else (0, 0)
    canvas.paste(P['legL'], (int(left + oL[0]), int(top + P['leg'] + oL[1])), P['legL'])
    canvas.paste(P['legR'], (int(left + P['mid'] + oR[0]), int(top + P['leg'] + oR[1])), P['legR'])
    canvas.paste(P['body'], (left, top + P['neck']), P['body'])
    ang = (math.sin(lt * 5.5) * 5 if talk else math.sin(lt * 0.9 + a['ph']) * 1.5) + (math.sin(ph) * 2 if walking else 0)
    hd = P['head'].rotate(ang, resample=Image.BICUBIC, center=(P['w'] / 2, P['neck']), expand=False)
    canvas.paste(hd, (left, top), hd)


# ---------- таймлайн ----------
timeline, t = [], 0.0
for sh in S['shots']:
    lines = []; tt = 0.8
    for i, (who, text) in enumerate(sh.get('lines', [])):
        d_ = DUR.get(f'{sh["id"]}_{i}', 3.0); lines.append(dict(who=who, text=text, t0=tt, t1=tt + d_, key=f'{sh["id"]}_{i}')); tt += d_ + 0.55
    dur = max(sh.get('dur', 0), tt + 2.2, 11.0)
    timeline.append(dict(shot=sh, t=t, dur=dur, lines=lines)); t += dur
TOTAL = t; N = int(TOTAL * FPS)
print(f'длительность {TOTAL:.1f} с, кадров {N}', flush=True)

# ---------- подготовка фонов ----------
for k, it in enumerate(timeline):
    sh = it['shot']; typ = sh.get('type', 'interior')
    if typ in ('title', 'ayah', 'lesson'): it['base'] = card(sh, typ)
    elif typ == 'exterior': it['base'] = exterior(sh)
    else: it['base'] = cover(Image.open(f'{A}/scenery/{sh["bg"]}').convert('RGB'), BW, BH)
    acts = []
    for spec_ in sh.get('actors', []):
        name, xf, rel = spec_[0], spec_[1], spec_[2]
        hh = BH * (0.56 if typ != 'exterior' else 0.48) * rel
        sp_ = sprite(f'{A}/characters/{name}.png', hh)
        acts.append(dict(name=name, sp=sp_, parts=rig_parts(sp_), x=xf * BW, feet=BH * 0.94, ph=rnd.random() * 6))
    for a_, spec in zip(acts, sh.get('actors', [])):
        if len(spec) > 4 and isinstance(spec[4], dict) and 'walk' in spec[4]: a_['walk'] = spec[4]['walk']   # [x_цель, t0, t1]
    it['actors'] = acts; it['pan'] = (-1) ** k

if QA_ERR:
    print('ПРОВЕРКА КАДРОВ НЕ ПРОЙДЕНА:'); [print(' -', e) for e in QA_ERR]; sys.exit(1)
print('проверка кадров: предметы стоят на земле')

# ---------- субтитры ----------
def subtitle(fr, who, text):
    d = ImageDraw.Draw(fr); f = font(40); words = (f'{who}: ' + text).split(); rows, cur = [], ''
    for w_ in words:
        if d.textlength(cur + ' ' + w_, font=f) > W * 0.78 and cur: rows.append(cur); cur = w_
        else: cur = (cur + ' ' + w_).strip()
    rows.append(cur); y = H - 70 - 54 * len(rows)
    ov = Image.new('RGBA', fr.size); do = ImageDraw.Draw(ov)
    do.rounded_rectangle([W * 0.08, y - 18, W * 0.92, H - 52], radius=22, fill=(20, 20, 30, 150))
    fr.paste(ov, (0, 0), ov); d = ImageDraw.Draw(fr)
    for r in rows:
        tw = d.textlength(r, font=f); d.text(((W - tw) / 2, y), r, font=f, fill=(255, 255, 255)); y += 54


# ---------- рендер ----------
os.makedirs(f'output/{EP}', exist_ok=True)
PREVIEW = os.environ.get('PREVIEW')
want = {int((it['t'] + it['dur'] * 0.55) * FPS) for it in timeline} if PREVIEW else None
ff = None if PREVIEW else subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                       '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p', f'output/{EP}/clip.mp4'], stdin=subprocess.PIPE)
idx = 0
for f_ in (sorted(want) if PREVIEW else range(N)):
    tg = f_ / FPS
    while idx + 1 < len(timeline) and tg >= timeline[idx + 1]['t']: idx += 1
    it = timeline[idx]; lt = tg - it['t']; u = lt / it['dur']
    canvas = it['base'].copy()
    speaking = next((l for l in it['lines'] if l['t0'] <= lt <= l['t1']), None)
    for a in sorted(it['actors'], key=lambda a: a['feet']):
        talk = bool(speaking and ACTOR_OF.get(speaking['who']) == a['name'])
        draw_actor(canvas, a, lt, talk)
    cw, ch = BW / (1.0 + 0.06 * u) / 1.12 * 1.0 * 1.0, BH / (1.0 + 0.06 * u) / 1.12
    cx0 = (BW - cw) / 2 + it['pan'] * (BW - cw) * 0.45 * (u - 0.5); cy0 = (BH - ch) / 2
    fr = canvas.resize((W, H), Image.BILINEAR, box=(cx0, cy0, cx0 + cw, cy0 + ch))
    fr = apply_light(fr, it['shot'].get('light', 'day'), k_out=min(1, max(0, (u - 0.25) / 0.15)))
    if speaking: subtitle(fr, speaking['who'], speaking['text'])
    fade = min(1, lt / 0.35, (it['dur'] - lt) / 0.35)
    if fade < 1: fr = Image.fromarray((np.asarray(fr) * max(0, fade)).astype(np.uint8))
    if PREVIEW: fr.resize((640, 360)).save(f'output/{EP}/p_{f_:05d}.png'); continue
    ff.stdin.write(fr.tobytes())
    if f_ % 480 == 0: print(f'кадр {f_}/{N}', flush=True)
if PREVIEW: sys.exit(0)
ff.stdin.close(); ff.wait()

# ---------- звук: фон локаций + голоса, без музыки ----------
SR = 24000; NS = int(TOTAL * SR) + SR; mix = np.zeros(NS); rng = np.random.default_rng(1)
def bandnoise(n, lo, hi):
    x = np.fft.rfft(rng.normal(0, 1, n)); fr_ = np.fft.rfftfreq(n, 1 / SR); x[(fr_ < lo) | (fr_ > hi)] = 0
    y = np.fft.irfft(x, n); return y / (np.abs(y).max() + 1e-9)
for it in timeline:
    i0, n = int(it['t'] * SR), int(it['dur'] * SR); amb = it['shot'].get('amb', 'wind'); tt = np.arange(n) / SR
    if amb == 'wind': s = bandnoise(n, 80, 900) * (0.5 + 0.5 * np.sin(tt * 0.6) ** 2) * 0.10
    elif amb == 'room': s = bandnoise(n, 60, 300) * 0.03 + (rng.random(n) > 0.9993) * rng.normal(0, 0.25, n)
    elif amb == 'crickets':
        s = bandnoise(n, 100, 600) * 0.04
        for c in range(int(it['dur'] * 1.8)):
            st = rng.integers(0, max(1, n - SR)); L = int(0.35 * SR); e = np.arange(L) / SR
            s[st:st + L] += np.sin(2 * np.pi * 4200 * e) * (np.sin(2 * np.pi * 28 * e) > 0) * np.hanning(L) * 0.05
    else:  # birds
        s = bandnoise(n, 100, 1500) * 0.04
        for c in range(int(it['dur'] * 1.2)):
            st = rng.integers(0, max(1, n - SR)); L = int(rng.uniform(0.08, 0.2) * SR); e = np.arange(L) / SR
            f0 = rng.uniform(2500, 4200); s[st:st + L] += np.sin(2 * np.pi * (f0 + 900 * np.sin(2 * np.pi * 9 * e)) * e) * np.hanning(L) * 0.07
    fade = np.minimum(1, np.minimum(tt / 0.4, (it['dur'] - tt) / 0.4)); mix[i0:i0 + n] += s[:len(mix) - i0] * fade[:len(mix) - i0]
speech = np.zeros(NS)
for it in timeline:
    for l in it['lines']:
        sr, w = wavfile.read(f'{D}/tts/{l["key"]}.wav'); w = w.astype(float); w /= (np.abs(w).max() + 1e-9)
        i0 = int((it['t'] + l['t0']) * SR); speech[i0:i0 + len(w)] += w[:NS - i0] * 0.85
duck = np.convolve((np.abs(speech) > 0.02).astype(float), np.ones(int(0.3 * SR)) / int(0.3 * SR), 'same')
out = mix * (1 - 0.55 * np.clip(duck, 0, 1)) + speech; out /= max(1.0, np.abs(out).max() / 0.95)
wavfile.write(f'output/{EP}/audio.wav', SR, (out * 32767).astype(np.int16))
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', f'output/{EP}/clip.mp4', '-i', f'output/{EP}/audio.wav', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k',
                '-shortest', f'output/{EP}/final.mp4'], check=True)
json.dump([dict(id=i['shot']['id'], t=round(i['t'], 2), dur=round(i['dur'], 2)) for i in timeline], open(f'output/{EP}/timeline.json', 'w'))
print('готово', f'output/{EP}/final.mp4')
