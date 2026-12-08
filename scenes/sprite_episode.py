"""Серия из готовых картинок (Gemini): фоны-интерьеры, улицы из домов и деревьев, небо, герои-спрайты.
Движение: камера (медленный наезд и панорама), дыхание героев, говорящий герой покачивается; свет по времени суток;
субтитры; звук без музыки (фон, голоса). python3 scenes/sprite_episode.py <ep>"""
import json, math, os, random, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageChops
from scipy.io import wavfile

EP = sys.argv[1]; D = f'episodes/{EP}'; A = 'agent/assets'
S = json.load(open(f'{D}/script.json', encoding='utf-8'))
TTS = S.get('voice_dir', f'{D}/tts')                    # озвучка может лежать в другой папке (части одной серии)
if os.path.exists(f'{TTS}/durations.json'): DUR = json.load(open(f'{TTS}/durations.json'))
else:                                                   # озвучки ещё нет (кадры на одобрение): длительность по длине текста
    _S = json.load(open(f'{D}/script.json'))
    DUR = {f"{sh['id']}_{i}": max(1.5, len(t) / 14.0) for sh in _S['shots'] for i, (_, t) in enumerate(sh.get('lines', []))}
W, H, FPS = 1920, 1080, 30          # 30 кадров/с — плавнее
BW, BH = int(W * 1.12), int(H * 1.12)
FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
FONT_R = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
ACTOR_OF = {'Марьям': 'maryam', 'Юсуф': 'yusuf', 'Дедушка': 'mahmud', 'Мама': 'amina', 'Халима': 'halima', 'Отец': 'ahmad', 'Тимур': 'timur', 'Хасан': 'hasan'}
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
    im = defringe(Image.open(path).convert('RGBA')); s = h / im.height
    return im.resize((max(1, int(im.width * s)), int(h)), Image.LANCZOS)


def defringe(im):
    """Убирает белую кайму и белые «карманы» между листьями: светлые бесцветные области, касающиеся прозрачного фона, становятся прозрачными
    (белые цветы внутри кроны фона не касаются и остаются)."""
    from scipy import ndimage
    a = np.asarray(im).copy(); rgb = a[..., :3].astype(int)
    light = (rgb.min(2) > 200) & (rgb.max(2) - rgb.min(2) < 30) & (a[..., 3] > 0)
    lab, n = ndimage.label(light)
    if n:
        touch = np.unique(lab[ndimage.binary_dilation(a[..., 3] == 0) & light])
        a[np.isin(lab, touch[touch > 0]), 3] = 0
    return Image.fromarray(a, 'RGBA')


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
    pd = 24; eh = int(w * 0.12) + 2                     # запас вокруг эллипса, чтобы размытие не обрезалось прямоугольником
    sh_ = Image.new('RGBA', (int(w) + 2 * pd, eh + 2 * pd)); ImageDraw.Draw(sh_).ellipse([pd, pd, pd + int(w), pd + eh], fill=(70, 45, 25, 80))
    sh_ = sh_.filter(ImageFilter.GaussianBlur(6)); im.paste(sh_, (int(cx - w / 2 - pd), int(base_y - eh / 2 - pd)), sh_)


def ease(u):                                                  # плавный старт и остановка
    u = min(1.0, max(0.0, u)); return u * u * (3 - 2 * u)


def ease_back(u, k=1.1):                                      # с лёгким «доводом» в конце
    u = min(1.0, max(0.0, u)); return 1 + (k + 1) * (u - 1) ** 3 + k * (u - 1) ** 2


def exterior(shot):
    """Слои улицы: небо (плывёт), ближний слой (дюны, земля, дома), живые деревья/трава/цветы рисуются каждый кадр."""
    sky = sky_img(shot.get('sky', 'sunny'))
    sky = sky.resize((int(BW * 1.25), BH), Image.LANCZOS)     # запас ширины, чтобы небо плыло
    near = Image.new('RGBA', (BW, BH)); d = ImageDraw.Draw(near)
    hz = int(BH * 0.50); gy = int(BH * 0.56)
    pts = [(x, hz - 30 * math.sin(x / 260) - 14 * math.sin(x / 97)) for x in range(0, BW + 20, 20)]
    d.polygon(pts + [(BW, gy + 5), (0, gy + 5)], fill=(226, 198, 152, 255))     # дальние дюны светлее (воздушная перспектива)
    g = np.linspace(0, 1, BH - gy)[:, None, None]
    sand = (np.array([236, 205, 150]) * (1 - g) + np.array([212, 172, 116]) * g).repeat(BW, 1)
    sand += np.random.default_rng(3).normal(0, 4, sand.shape)
    near.paste(Image.fromarray(np.clip(sand, 0, 255).astype(np.uint8)), (0, gy)); d = ImageDraw.Draw(near)
    for _ in range(160):
        x, y = rnd.randrange(BW), rnd.randrange(gy + 10, BH); r = rnd.choice([2, 3, 4])
        d.ellipse([x - r, y - r * 0.6, x + r, y + r * 0.6], fill=(190, 150, 100, 255))
    for k in range(9):
        y = gy + 70 + k * 48; d.arc([-200, y, BW + 200, y + 60], 190, 350, fill=(220, 186, 132, 255), width=3)
    items = [('houses' if not h.startswith('mosque') else 'mosques', h) for h in shot.get('houses', [])]
    n = len(items); xs = np.linspace(0.12, 0.88, n) if n > 1 else [0.5]
    base_house = BH * 0.76
    for (sub, name), xf in zip(items, xs):
        sp = sprite(f'{A}/scenery/{sub}/{name}.png', BH * (0.58 if sub == 'houses' else 0.72))   # масштаб: дом выше человека
        cx = xf * BW; qa_stand(name, sp, base_house, gy)
        contact_shadow(near, cx, base_house, sp.width * 1.05)
        near.paste(sp, (int(cx - sp.width / 2), int(base_house - foot_row(sp) - 1)), sp)
    live = []
    for k, t in enumerate(shot.get('trees', [])):              # деревья — живые: крона качается
        sp = sprite(f'{A}/scenery/trees/{t}.png', BH * rnd.uniform(0.50, 0.62))
        xf = (k + 0.5) / max(1, len(shot.get('trees', []))) + rnd.uniform(-0.06, 0.06); base_t = BH * rnd.uniform(0.80, 0.84)
        qa_stand(t, sp, base_t, gy, building=False); contact_shadow(near, xf * BW, base_t, sp.width * 0.6)
        live.append(dict(kind='tree', sp=sp, x=xf * BW, base=base_t, ph=rnd.random() * 6, split=int(sp.height * 0.55)))
    flowers = ['flower_%02d' % i for i in range(1, 11)]
    for _ in range(7):                                         # цветы на переднем плане
        sp = sprite(f'{A}/scenery/flowers/{rnd.choice(flowers)}.png', BH * rnd.uniform(0.06, 0.09))
        live.append(dict(kind='flower', sp=sp, x=rnd.uniform(0.03, 0.97) * BW, base=BH * rnd.uniform(0.95, 1.0), ph=rnd.random() * 6))
    for _ in range(22):                                        # кустики травы
        live.append(dict(kind='grass', x=rnd.uniform(0, 1) * BW, base=BH * rnd.uniform(0.86, 1.0), h=rnd.uniform(18, 40), ph=rnd.random() * 6,
                         col=rnd.choice([(150, 160, 70), (120, 140, 60), (170, 165, 90)])))
    live.sort(key=lambda o: o['base'])
    return dict(sky=sky, near=near, live=live)


def draw_live(canvas, live, lt, wind):
    for o in live:
        sway = math.sin(lt * (1.3 if o['kind'] == 'tree' else 2.4) + o['ph']) * wind
        if o['kind'] == 'tree':
            sp, sl = o['sp'], o['split']; left, top = int(o['x'] - sp.width / 2), int(o['base'] - sp.height)
            trunk = sp.crop((0, sl, sp.width, sp.height)); crown = sp.crop((0, 0, sp.width, sl + 8))
            canvas.paste(trunk, (left, top + sl), trunk)
            cr = crown.rotate(sway * 1.6, resample=Image.BICUBIC, center=(sp.width / 2, sl + 8))
            canvas.paste(cr, (left, top), cr)
        elif o['kind'] == 'flower':
            sp = o['sp']; cs = sp.transform(sp.size, Image.AFFINE, (1, sway * 0.12, -sway * 0.12 * sp.height, 0, 1, 0), Image.BICUBIC)
            canvas.paste(cs, (int(o['x'] - sp.width / 2), int(o['base'] - sp.height)), cs)
        else:
            d = ImageDraw.Draw(canvas); x, y, hh = o['x'], o['base'], o['h']
            for k in range(-2, 3):
                tip = (x + k * 5 + sway * hh * 0.35 + k * hh * 0.12, y - hh * (1 - abs(k) * 0.15))
                d.line([(x + k * 3, y), tip], fill=o['col'], width=3)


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
        ctext(BH * 0.36, S['title'], font(120)); ctext(BH * 0.52, S.get('subtitle', 'История из жизни сподвижников'), font(52, False))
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
    elif kind == 'quote':
        n = len(shot.get('text', [])); step = 0.085 if n > 3 else 0.095      # текст карточки всегда выше полосы субтитров
        y = BH * (0.38 - max(0, n - 3) * 0.05); ctext(y - BH * 0.11, shot.get('head', ''), font(54, False), (255, 240, 210))
        for ln in shot.get('text', []): ctext(y, ln, font(64 if n <= 3 else 58)); y += BH * step
        if S['source'] not in shot.get('head', ''): ctext(min(y + BH * 0.02, BH * 0.70), S['source'], font(38, False), (255, 240, 210))
    else:
        ctext(BH * 0.34, 'Чему учит история', font(70)); ctext(BH * 0.47, 'Щедрость — делиться, даже когда трудно.', font(56, False))
        ctext(BH * 0.56, 'Аллах любит щедрых.', font(56, False)); ctext(BH * 0.70, S['source'], font(38, False), (255, 240, 210))
    return im


LIGHT = {'evening': ((255, 196, 140), 0.22, 0.0), 'dusk': ((170, 140, 200), 0.28, 0.15), 'night': ((70, 90, 160), 0.45, 0.45),
         'night_lamp': ((80, 90, 150), 0.42, 0.35), 'lamp': ((255, 170, 90), 0.30, 0.28), 'lamp_out': ((255, 170, 90), 0.30, 0.28),
         'dawn': ((255, 190, 170), 0.18, 0.0), 'day': ((255, 255, 255), 0.0, 0.0)}


def apply_light(fr, kind, k_out=0.0, flick=0.0):
    col, tint, dark = LIGHT.get(kind, LIGHT['day'])
    if kind == 'lamp_out':
        dark = dark + 0.5 * k_out; tint = tint * (1 - k_out)
    a = np.asarray(fr).astype(np.float32)
    if tint: a = a * (1 - tint) + a * np.array(col) / 255 * tint
    if dark: a *= (1 - dark)
    if kind in ('lamp', 'night_lamp') or (kind == 'lamp_out' and k_out < 1):
        yy, xx = np.ogrid[:H, :W]; g = np.exp(-(((xx - W * 0.35) / (W * 0.45)) ** 2 + ((yy - H * 0.45) / (H * 0.6)) ** 2))
        a += (g * (1 - k_out) * 70 * (1 + flick))[..., None] * np.array([1.0, 0.75, 0.4])   # пламя мерцает
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def rig_parts(sp, tint=None):
    """Части героя: голова (над шеей), тело, руки (боковые полосы от плеча до кисти), ноги (левая/правая).
    tint — средний цвет сцены: герой чуть подстраивается под освещение фона, чтобы не выглядеть вклеенным."""
    if tint is not None:
        arr = np.asarray(sp).astype(np.float32); arr[..., :3] = arr[..., :3] * 0.92 + np.array(tint) * 0.08
        sp = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), 'RGBA')
    a = np.asarray(sp)[..., 3] > 0; h, w = sp.height, sp.width
    widths = a.sum(1); top = int(h * 0.14); bot = int(h * 0.48)
    neck = top + int(np.argmin(widths[top:bot] + (widths[top:bot] == 0) * 10 ** 6)) if bot > top else int(h * 0.33)
    leg = int(h * 0.80); cols = np.where(a[leg:].any(0))[0]; mid = int((cols[0] + cols[-1]) / 2) if len(cols) else w // 2
    sh_y = neck + int(h * 0.05); hand_y = int(h * 0.62)
    rows = a[sh_y:hand_y]; xs = np.where(rows.any(0))[0]
    x0, x1 = (xs[0], xs[-1]) if len(xs) else (0, w)
    arm_w = int((x1 - x0) * 0.17)
    body = sp.crop((0, neck, w, leg + 4))
    armL = body.crop((x0, sh_y - neck, x0 + arm_w, hand_y - neck)); armR = body.crop((x1 - arm_w, sh_y - neck, x1, hand_y - neck))
    core = np.asarray(body).copy()                            # тело без рук: место руки закрашивается цветом соседней ткани
    r0, r1 = sh_y - neck, hand_y - neck
    inner_l, inner_r = min(w - 1, x0 + arm_w + 2), max(0, x1 - arm_w - 3)
    for rr in range(max(0, r0), min(core.shape[0], r1)):
        core[rr, x0:x0 + arm_w, :3] = core[rr, inner_l, :3]; core[rr, x1 - arm_w:x1, :3] = core[rr, inner_r, :3]
        core[rr, x0:x0 + int(arm_w * 0.35), 3] = 0; core[rr, x1 - int(arm_w * 0.35):x1, 3] = 0   # силуэт тела чуть уже — рукав рисуется сверху
    # длинная одежда (платье, кафтан) — ноги не разделяются, подол цельный
    rowa = np.asarray(sp)[..., 3][min(h - 1, leg + 4)] > 0; runs = np.diff(np.r_[0, rowa.astype(int), 0]); lens = np.where(runs == -1)[0] - np.where(runs == 1)[0]
    robe = len(lens) > 0 and lens.max() > 0.45 * w
    return dict(head=sp.crop((0, 0, w, neck + 6)), body=body, armL=armL, armR=armR, ax0=x0, ax1=x1 - arm_w, arm_w=arm_w,
                sh_y=sh_y, legL=sp.crop((0, leg, mid, h)), legR=sp.crop((mid, leg, w, h)), neck=neck, leg=leg, mid=mid, w=w, h=h, robe=robe)


def wave_hem(img, amp, phase, start_frac=0.62):
    """Ветер: нижняя часть одежды колышется волной, сильнее к подолу."""
    if amp < 0.3: return img
    a = np.asarray(img).copy(); h = a.shape[0]; y0 = int(h * start_frac)
    for y in range(y0, h):
        k = (y - y0) / max(1, h - y0); sh = int(round(amp * k * k * math.sin(phase + y * 0.045)))
        if sh: a[y] = np.roll(a[y], sh, axis=0)
    return Image.fromarray(a, 'RGBA')


def draw_actor(canvas, a, lt, talk, wind=0.0, push=None):
    """push=(направление ±1, сила 0..1, x) — герой толкает предмет: подходит вплотную, наклоняется всем телом к предмету,
    чуть приседает и шагает вместе с ним. Руки на плоских картинках не выворачиваются (иначе артефакты)."""
    P = a['parts']; x = a['x']; walking = False
    if a.get('walk'):
        x1, t0, t1 = a['walk']; u = (lt - t0) / max(0.1, t1 - t0)
        walking = 0 < u < 1; x = a['x'] + (x1 * BW - a['x']) * (ease(u) if u < 1 else 1.0)
    pdir, pk = (push[0], push[1]) if push else (0, 0.0)
    if push:                                                  # толкающий привязан к камню: не телепортируется ни до, ни после толчка
        x = push[2]; walking = walking or pk > 0.6
    ph = lt * 6.5 if walking else 0.0; s_ = math.sin(ph)
    bob = 0.0     # правило style.yaml → no_jitter: ступни всегда на земле, герой не подпрыгивает (ни в покое, ни в речи, ни при ходьбе)
    # собираем героя на отдельном слое, затем наклоняем целиком у ступней
    pw, phh = int(P['w'] * 1.8), int(P['h'] * 1.25); lay = Image.new('RGBA', (pw, phh)); ox, oy = (pw - P['w']) // 2, phh - P['h'] - 4
    lift = P['h'] * 0.03; k_leg = 0.35 if P.get('robe') else 1.0
    oL = (s_ * P['w'] * 0.04 * k_leg, -max(0, s_) * lift * k_leg) if walking else (0, 0)
    oR = (-s_ * P['w'] * 0.04 * k_leg, -max(0, -s_) * lift * k_leg) if walking else (0, 0)
    lay.paste(P['legL'], (int(ox + oL[0]), int(oy + P['leg'] + oL[1])), P['legL'])
    lay.paste(P['legR'], (int(ox + P['mid'] + oR[0]), int(oy + P['leg'] + oR[1])), P['legR'])
    body = wave_hem(P['body'], wind * 6 + (2 if walking else 0), lt * 3.0 + a['ph'])
    sway = (-s_ * 1.4 if walking else 0) + math.sin(lt * 1.1 + a['ph']) * 0.4
    if abs(sway) > 0.05: body = body.rotate(sway, resample=Image.BICUBIC, center=(P['w'] / 2, body.height))
    lay.paste(body, (ox, oy + P['neck']), body)
    ang = (math.sin(lt * 5.0) * 4.5 if talk else math.sin(lt * 0.9 + a['ph']) * 1.5) + (s_ * 1.6 if walking else 0)
    hd = P['head'].rotate(ang, resample=Image.BICUBIC, center=(P['w'] / 2, P['neck'])); lay.paste(hd, (ox, oy), hd)
    lean = -pdir * 12 * pk                                                      # наклон всего тела к предмету
    if abs(lean) > 0.1: lay = lay.rotate(lean, resample=Image.BICUBIC, center=(pw / 2, phh - 4))
    # без пятен-теней под ногами (style.yaml → no_shadow_under_feet)
    canvas.paste(lay, (int(x - pw / 2), int(a['feet'] + bob - phh + 4)), lay)


def dust(canvas, lt, seed, n=40, warm=True):
    """Мелкая жизнь: пылинки в свете медленно плывут."""
    d = ImageDraw.Draw(canvas); r_ = random.Random(seed)
    for _ in range(n):
        x0, y0, sp_ = r_.uniform(0, BW), r_.uniform(0, BH * 0.8), r_.uniform(4, 14)
        x = (x0 + lt * sp_) % BW; y = y0 + math.sin(lt * 0.7 + x0) * 12; rr = r_.choice([1, 2, 2, 3])
        d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=(255, 235, 190) if warm else (230, 230, 240))


def birds(canvas, lt, seed):
    d = ImageDraw.Draw(canvas); r_ = random.Random(seed)
    for _ in range(3):
        x0, y0, v = r_.uniform(-0.3, 1) * BW, r_.uniform(0.08, 0.3) * BH, r_.uniform(60, 120)
        x = x0 + lt * v; y = y0 + math.sin(lt * 1.5 + x0) * 8; f = math.sin(lt * 9 + x0) * 7
        if -40 < x < BW + 40: d.line([(x - 14, y - f), (x, y), (x + 14, y - f)], fill=(60, 50, 50), width=3)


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

# ---------- свободное место на полу (style.yaml → no_overlap_bg_props) ----------
def clutter(bg, cx, w, feet, h):
    """Доля «чужих» пикселей (кувшин, горшок, скамья) на уровне ступней героя: сравнение с цветом пола."""
    a = np.asarray(bg).astype(int); y0, y1 = int(feet - 0.11 * h), int(min(a.shape[0] - 1, feet + 0.015 * h))
    floor = np.median(a[y0:y1].reshape(-1, 3), 0)
    x0, x1 = int(max(0, cx - w * 0.38)), int(min(a.shape[1], cx + w * 0.38))
    if x1 <= x0: return 0.0
    patch = a[y0:y1, x0:x1]; dist = np.abs(patch - floor).sum(2)
    return float((dist > 70).mean())


def place_free(bg, acts):
    """Каждого героя ставит на ближайшее свободное место пола (не на кувшин), не наезжая на соседей; порядок слева направо сохраняется."""
    order = sorted(acts, key=lambda a: a['x'])
    for i, a in enumerate(order):
        if a.get('walk') or a.get('_pusher'): continue        # идущие и толкающие ставятся своей логикой
        w, h = a['sp'].width, a['sp'].height; best = None
        for dx in sorted(range(-int(BW * 0.16), int(BW * 0.16) + 1, 8), key=abs):
            x = a['x'] + dx
            if not (w * 0.6 < x < BW - w * 0.6): continue
            if any(abs(x - b['x']) < (w + b['sp'].width) * 0.58 for b in order[:i]): continue
            c_ = 0.0 if bg is None else clutter(bg, x, w, a['feet'], h)
            if dx == 0: a['_c0'] = c_
            if c_ < 0.30: best = x; break
        if best is None: QA_ERR.append(f"{a.get('_shot', '')} {a['name']}: нет свободного места на полу — стоит на предмете фона")
        else:
            if abs(best - a['x']) > 1: print(f"  {a['name']}: сдвинут на {best - a['x']:+.0f} px — на месте был предмет фона (занято {a.get('_c0', 0):.2f})")
            a['x'] = best


# ---------- подготовка фонов ----------
for k, it in enumerate(timeline):
    sh = it['shot']; typ = sh.get('type', 'interior')
    if typ in ('title', 'ayah', 'lesson', 'quote'): it['base'] = card(sh, typ)
    elif typ == 'exterior': it['base'] = exterior(sh)
    else: it['base'] = cover(Image.open(f'{A}/scenery/{sh["bg"]}').convert('RGB'), BW, BH)
    acts = []
    for spec_ in sh.get('actors', []):
        name, xf, rel = spec_[0], spec_[1], spec_[2]
        hh = BH * (0.54 if typ != 'exterior' else 0.44) * rel        # на улице дом заметно выше человека
        sp_ = sprite(f'{A}/characters/{name}.png', hh)
        bgm = np.asarray((it['base']['near'] if isinstance(it['base'], dict) else it['base']).convert('RGB').resize((32, 18))).reshape(-1, 3).mean(0)
        acts.append(dict(name=name, sp=sp_, parts=rig_parts(sp_, tint=bgm), x=xf * BW, feet=BH * 0.84, ph=rnd.random() * 6))   # над субтитрами
    for a_, spec in zip(acts, sh.get('actors', [])):
        if len(spec) > 4 and isinstance(spec[4], dict) and 'walk' in spec[4]: a_['walk'] = spec[4]['walk']   # [x_цель, t0, t1]
    st_ = sh.get('stone') or {}
    for a_ in acts: a_['_shot'] = sh['id']; a_['_pusher'] = a_['name'] in st_.get('by', []) and 'move' in st_
    if acts: place_free(None if isinstance(it['base'], dict) else it['base'], acts)
    it['actors'] = acts; it['pan'] = (-1) ** k
    it['wind'] = sh.get('wind', 1.0 if typ == 'exterior' else 0.12)

for it in timeline:
    st = it['shot'].get('stone')
    if st and 'move' in st:
        names = [a['name'] for a in it['actors']]
        if not st.get('allow_push'): QA_ERR.append(f'{it["shot"]["id"]}: камень двигают в кадре — запрещено (style.yaml → no_push_on_screen): покажите «до/после», действие — словами')
        if not st.get('by'): QA_ERR.append(f'{it["shot"]["id"]}: камень двигается сам — нужен герой, который его толкает (by)')
        for nm in st.get('by', []):
            if nm not in names: QA_ERR.append(f'{it["shot"]["id"]}: толкает {nm}, но его нет в кадре')
if QA_ERR:
    print('ПРОВЕРКА КАДРОВ НЕ ПРОЙДЕНА:'); [print(' -', e) for e in QA_ERR]; sys.exit(1)
print('проверка кадров: предметы стоят на земле')

# ---------- субтитры ----------
def subtitle(fr, who, text, prog=0.0):
    """Субтитры не выше двух строк: длинная реплика показывается страницами по ходу речи."""
    d = ImageDraw.Draw(fr); f = font(34); words = (f'{who}: ' + text).split(); rows, cur = [], ''
    for w_ in words:
        if d.textlength(cur + ' ' + w_, font=f) > W * 0.78 and cur: rows.append(cur); cur = w_
        else: cur = (cur + ' ' + w_).strip()
    rows.append(cur)
    if len(rows) > 2:
        pages = [rows[i:i + 2] for i in range(0, len(rows), 2)]; nch = [sum(len(r) for r in pg) for pg in pages]
        acc, k = 0, 0
        for k, c in enumerate(nch):
            acc += c
            if prog * sum(nch) <= acc: break
        rows = pages[k]
    y = H - 40 - 46 * len(rows)
    ov = Image.new('RGBA', fr.size); do = ImageDraw.Draw(ov)
    do.rounded_rectangle([W * 0.08, y - 14, W * 0.92, H - 26], radius=20, fill=(20, 20, 30, 140))
    fr.paste(ov, (0, 0), ov); d = ImageDraw.Draw(fr)
    for r in rows:
        tw = d.textlength(r, font=f); d.text(((W - tw) / 2, y), r, font=f, fill=(255, 255, 255)); y += 46


# ---------- рендер ----------
os.makedirs(f'output/{EP}', exist_ok=True)
PREVIEW = os.environ.get('PREVIEW')
want = {int((it['t'] + it['dur'] * q) * FPS) for it in timeline for q in (0.25, 0.55, 0.85)} if PREVIEW else None
if os.environ.get('FRAMES'): want = {int(v) for v in os.environ['FRAMES'].split(',')}   # 3 кадра на сцену
JUMP = []; prev = None; prev_idx = -1
ff = None if PREVIEW else subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                       '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '23', '-pix_fmt', 'yuv420p', f'output/{EP}/clip.mp4'], stdin=subprocess.PIPE)
idx = 0
CLIP = os.environ.get('CLIP')                              # отладка: только одна сцена, без звука
rng_frames = range(N)
if CLIP:
    c_ = next(i for i in timeline if i['shot']['id'] == CLIP); rng_frames = range(int(c_['t'] * FPS), int((c_['t'] + c_['dur']) * FPS))
for f_ in (sorted(want) if PREVIEW else rng_frames):
    tg = f_ / FPS
    while idx + 1 < len(timeline) and tg >= timeline[idx + 1]['t']: idx += 1
    it = timeline[idx]; lt = tg - it['t']; u = lt / it['dur']
    if isinstance(it['base'], dict):                          # улица: небо плывёт, ближний слой, живая природа
        L = it['base']; off = int((L['sky'].width - BW) * (0.5 + 0.5 * math.sin(tg * 0.02)) * 0 + (lt * 6) % (L['sky'].width - BW))
        canvas = L['sky'].crop((off, 0, off + BW, BH)); canvas.paste(L['near'], (0, 0), L['near'])
        draw_live(canvas, L['live'], lt, it['wind'])
        if it['shot'].get('light') in ('day', 'dawn', 'evening'): birds(canvas, lt, idx)
        st = it['shot'].get('stone')
        if st:
            sx = st['x']
            if 'move' in st: x1, t0, t1 = st['move']; sx = sx + (x1 - sx) * ease((lt - t0) / (t1 - t0))
            cx_, cy_ = sx * BW, BH * 0.84; dd = ImageDraw.Draw(canvas); z = st.get('size', 1.9)   # большой валун по пояс ребёнку, стоит на земле
            R = 52 * z; cyr = cy_ - R * 0.78
            dd.ellipse([cx_ - R * 1.1, cy_ - R * 0.12, cx_ + R * 1.1, cy_ + R * 0.12], fill=(170, 135, 95))     # тёмный след на песке
            dd.ellipse([cx_ - R, cyr - R * 0.8, cx_ + R, cyr + R * 0.8], fill=(150, 145, 140), outline=(40, 44, 66), width=5)
            rot = (sx - st['x']) * BW / (R * 0.9)                 # катится: поворот ровно на пройденный путь
            for k in range(3):                                    # трещинки вращаются вместе с камнем — видно, что катится
                aa = rot + k * 2.1; r1, r2 = R * 0.25, R * 0.62
                dd.line([(cx_ + r1 * math.cos(aa), cyr + 0.8 * r1 * math.sin(aa)), (cx_ + r2 * math.cos(aa + 0.4), cyr + 0.8 * r2 * math.sin(aa + 0.4))], fill=(105, 100, 98), width=5)
            dd.arc([cx_ - R * 0.75, cyr - R * 0.65, cx_ + R * 0.3, cyr + R * 0.2], 200, 260, fill=(195, 190, 185), width=7)
    else:
        canvas = it['base'].copy()
    speaking = next((l for l in it['lines'] if l['t0'] <= lt <= l['t1']), None)
    pushers = {}
    st = it['shot'].get('stone')
    if st and 'move' in st:
        x1, t0, t1 = st['move']; sx = st['x'] + (x1 - st['x']) * ease((lt - t0) / (t1 - t0)); dr = 1 if x1 > st['x'] else -1
        k_ = min(ease((lt - t0 + 0.6) / 0.6), ease((t1 + 0.6 - lt) / 0.6))          # подошли, упёрлись, толкают, отпустили
        acc = 40 * st.get('size', 1.9)                        # руки касаются камня
        for nm in st.get('by', []):
            a_ = next((a for a in it['actors'] if a['name'] == nm), None)
            if not a_: continue
            acc += a_['parts']['w'] * 0.42; pushers[nm] = (dr, k_, sx * BW - dr * acc); acc += a_['parts']['w'] * 0.75
    for a in sorted(it['actors'], key=lambda a: a['feet']):
        talk = bool(speaking and ACTOR_OF.get(speaking['who']) == a['name'])
        draw_actor(canvas, a, lt, talk, it['wind'], pushers.get(a['name']))
    if it['shot'].get('light') in ('lamp', 'night_lamp', 'evening'): dust(canvas, lt, idx, 35)
    ue = ease(u)                                              # камера — плавный старт и остановка
    cw, ch = BW / (1.0 + 0.06 * ue) / 1.12, BH / (1.0 + 0.06 * ue) / 1.12
    cx0 = (BW - cw) / 2 + it['pan'] * (BW - cw) * 0.45 * (ue - 0.5); cy0 = (BH - ch) / 2
    fr = canvas.resize((W, H), Image.BILINEAR, box=(cx0, cy0, cx0 + cw, cy0 + ch))
    fr = apply_light(fr, it['shot'].get('light', 'day'), k_out=ease((u - 0.25) / 0.15), flick=0.08 * math.sin(lt * 11) + 0.05 * math.sin(lt * 23))
    if speaking: subtitle(fr, speaking['who'], speaking['text'], (lt - speaking['t0']) / max(0.1, speaking['t1'] - speaking['t0']))
    fade = min(1, lt / 0.35, (it['dur'] - lt) / 0.35)
    if fade < 1: fr = Image.fromarray((np.asarray(fr) * max(0, fade)).astype(np.uint8))
    if PREVIEW: (fr if PREVIEW == 'full' else fr.resize((640, 360))).save(f'output/{EP}/p_{f_:05d}.png'); continue
    small = np.asarray(fr.resize((96, 54))).astype(np.int16)  # проверка соседних кадров: резкие скачки внутри сцены
    if prev is not None and prev_idx == idx and fade >= 1 and np.abs(small - prev).mean() > 14:
        JUMP.append(f'кадр {f_} (сцена {it["shot"]["id"]}): резкий скачок изображения')
    prev, prev_idx = small, idx
    ff.stdin.write(fr.tobytes())
    if f_ % 480 == 0: print(f'кадр {f_}/{N}', flush=True)
if PREVIEW: sys.exit(0)
ff.stdin.close(); ff.wait()
if JUMP:
    print('ПРОВЕРКА ПЛАВНОСТИ НЕ ПРОЙДЕНА:'); [print(' -', j) for j in JUMP[:20]]; sys.exit(1)
print('проверка плавности: скачков нет')
if CLIP: sys.exit(0)

# ---------- звук: фон локаций + голоса, без музыки ----------
SR = 24000; NS = int(TOTAL * SR) + SR; mix = np.zeros(NS); rng = np.random.default_rng(1)
def bandnoise(n, lo, hi):
    x = np.fft.rfft(rng.normal(0, 1, n)); fr_ = np.fft.rfftfreq(n, 1 / SR); x[(fr_ < lo) | (fr_ > hi)] = 0
    y = np.fft.irfft(x, n); return y / (np.abs(y).max() + 1e-9)
import glob as _g
def samples(topic):
    out = []
    for f in sorted(_g.glob(f'{A}/sounds/{topic}_*.wav')):
        sr_, w_ = wavfile.read(f); w_ = w_.astype(float); w_ /= (np.abs(w_).max() + 1e-9); out.append(w_)
    return out
SND = {k: samples(k) for k in ('birds', 'crickets', 'wind', 'fire', 'stone', 'steps')}
def place(dst, w_, i0, gain):
    n_ = min(len(w_), len(dst) - i0)
    if n_ > 0: dst[i0:i0 + n_] += w_[:n_] * gain
def loop(w_, n_):
    return np.tile(w_, n_ // len(w_) + 1)[:n_] if len(w_) else np.zeros(n_)
for it in timeline:
    i0, n = int(it['t'] * SR), int(it['dur'] * SR); amb = it['shot'].get('amb', 'wind'); tt = np.arange(n) / SR
    s_ = np.zeros(n)
    # тихий фон: настоящий ветер (если нет записи — мягкий шум без писка)
    s_ += loop(SND['wind'][0], n) * 0.05 if SND['wind'] else bandnoise(n, 80, 600) * 0.025
    if amb == 'crickets' and SND['crickets']: s_ += loop(SND['crickets'][0], n) * 0.05
    if amb == 'room' and SND['fire']: s_ += loop(SND['fire'][0], n) * 0.05
    if amb == 'birds' and SND['birds']:                     # птицы — редко: короткий отрывок раз в 12–20 с
        t_ = rng.uniform(1, 5)
        while t_ < it['dur'] - 3:
            w_ = SND['birds'][int(rng.integers(len(SND['birds'])))]; L_ = int(rng.uniform(2, 3.5) * SR)
            st = int(rng.uniform(0, max(1, len(w_) - L_))); seg = w_[st:st + L_]; seg = seg * np.hanning(len(seg))
            place(s_, seg, int(t_ * SR), 0.06); t_ += rng.uniform(12, 20)
    st_ = it['shot'].get('stone')                           # скрежет камня, пока его толкают
    if st_ and 'move' in st_ and SND['stone']:
        x1, t0, t1 = st_['move']; w_ = loop(SND['stone'][0], int((t1 - t0) * SR)); w_ *= np.hanning(len(w_)) ** 0.3
        place(s_, w_, int(t0 * SR), 0.12)
    for spec in it['shot'].get('actors', []):               # шаги по песку во время ходьбы
        if len(spec) > 4 and isinstance(spec[4], dict) and 'walk' in spec[4] and SND['steps']:
            _, t0, t1 = spec[4]['walk']; k_ = t0
            while k_ < t1:
                w_ = SND['steps'][0]; st = int(rng.uniform(0, max(1, len(w_) - SR // 3))); place(s_, w_[st:st + SR // 4] * np.hanning(SR // 4), int(k_ * SR), 0.05); k_ += 0.39
    fade = np.minimum(1, np.minimum(tt / 0.4, (it['dur'] - tt) / 0.4)); mix[i0:i0 + n] += (s_ * fade)[:len(mix) - i0]
speech = np.zeros(NS)
for it in timeline:
    for l in it['lines']:
        sr, w = wavfile.read(f'{TTS}/{l["key"]}.wav'); w = w.astype(float); w /= (np.abs(w).max() + 1e-9)
        i0 = int((it['t'] + l['t0']) * SR); speech[i0:i0 + len(w)] += w[:NS - i0] * 0.85
duck = np.convolve((np.abs(speech) > 0.02).astype(float), np.ones(int(0.3 * SR)) / int(0.3 * SR), 'same')
out = mix * (1 - 0.55 * np.clip(duck, 0, 1)) + speech; out /= max(1.0, np.abs(out).max() / 0.95)
wavfile.write(f'output/{EP}/audio.wav', SR, (out * 32767).astype(np.int16))
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', f'output/{EP}/clip.mp4', '-i', f'output/{EP}/audio.wav', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k',
                '-shortest', f'output/{EP}/final.mp4'], check=True)
json.dump([dict(id=i['shot']['id'], t=round(i['t'], 2), dur=round(i['dur'], 2)) for i in timeline], open(f'output/{EP}/timeline.json', 'w'))
print('готово', f'output/{EP}/final.mp4')
