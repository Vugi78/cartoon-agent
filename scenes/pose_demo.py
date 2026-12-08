"""Демо-ролик без звука: новые герои и библиотека поз (agent/assets/new_style).
python3 scenes/pose_demo.py [out.mp4]   PREVIEW=1 — только контрольные кадры."""
import glob, math, os, random, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1280, 720, 30
A = 'agent/assets'; NS = f'{A}/new_style'
FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
rnd = random.Random(5)
GROUND = 0.86 * H
HEIGHT = {'yusuf': 0.36, 'maryam': 0.34, 'ahmad': 0.50, 'amina': 0.48, 'mahmud': 0.48, 'halima': 0.46}


def cover(im, w, h):
    s = max(w / im.width, h / im.height)
    im = im.resize((int(im.width * s) + 1, int(im.height * s) + 1), Image.LANCZOS)
    x, y = (im.width - w) // 2, (im.height - h) // 2
    return im.crop((x, y, x + w, y + h))


def fit(im, h):
    s = h / im.height
    return im.resize((max(1, int(im.width * s)), max(1, int(h))), Image.LANCZOS)


def ease(u):
    u = min(1, max(0, u)); return u * u * (3 - 2 * u)


# ---------- позы (agent/engine/pose_lib.py) ----------
sys.path.insert(0, 'agent/engine')
import pose_lib
from pose_lib import Poses as _P, SEQ_FRAME, contact_qa, push_object_size


class Track:
    """Расписание: hold(name) | seq(names) — кадры по SEQ_FRAME с, без наплыва | cycle(names, fps)."""
    def __init__(self, p, x, face=1):
        self.p, self.items, self.x0, self.face, self.moves, self.xfn = p, [], x, face, [], None

    def hold(self, t0, t1, n): self.items.append((t0, t1, 'hold', n)); return self
    def seq(self, t0, names): self.items.append((t0, t0 + SEQ_FRAME * len(names), 'seq', names)); return self
    def cycle(self, t0, t1, names, fps=10): self.items.append((t0, t1, 'cycle', (names, fps))); return self
    def move(self, t0, t1, x1, smooth=True): self.moves.append((t0, t1, x1, smooth)); return self
    def turn(self, t, face): self.items.append((t, t, 'face', face)); return self

    def x(self, t):
        if self.xfn: return self.xfn(t)
        x = self.x0
        for t0, t1, x1, sm in self.moves:
            if t >= t1: x = x1
            elif t > t0:
                u = (t - t0) / (t1 - t0); x = x + (x1 - x) * (ease(u) if sm else u); break
            else: break
        return x

    def state(self, t):
        face = self.face
        for t0, t1, k, a in self.items:
            if k == 'face' and t >= t0: face = a
        cur = None
        for it in self.items:
            if it[2] != 'face' and it[0] <= t: cur = it
        if cur is None: return None, face
        t0, t1, k, a = cur
        if k == 'hold': return a, face
        if k == 'cycle': return a[0][int((t - t0) * a[1]) % len(a[0])], face
        return a[min(len(a) - 1, int((t - t0) / SEQ_FRAME))], face

    def draw(self, cv, t, lift_fn=None):
        n, face = self.state(t)
        if n is None: return None
        return self.p.draw(cv, n, self.x(t), GROUND, face, lift_fn(t) if lift_fn else 0)


# ---------- фон ----------
def sky(name):
    return cover(Image.open(f'{A}/scenery/sky/{name}.jpg').convert('RGB'), int(W * 1.3), H).filter(ImageFilter.GaussianBlur(1.5))


def street(skyname, houses, trees, seed=1):
    r = random.Random(seed)
    near = Image.new('RGBA', (W, H)); d = ImageDraw.Draw(near)
    hz, gy = int(H * 0.50), int(H * 0.56)
    pts = [(x, hz - 22 * math.sin(x / 200 + seed) - 9 * math.sin(x / 70)) for x in range(0, W + 20, 20)]
    d.polygon(pts + [(W, gy + 5), (0, gy + 5)], fill=(226, 198, 152, 255))
    g = np.linspace(0, 1, H - gy)[:, None, None]
    sand = (np.array([236, 205, 150]) * (1 - g) + np.array([212, 172, 116]) * g).repeat(W, 1)
    sand += np.random.default_rng(seed).normal(0, 4, sand.shape)
    near.paste(Image.fromarray(np.clip(sand, 0, 255).astype(np.uint8)), (0, gy)); d = ImageDraw.Draw(near)
    for _ in range(110):
        x, y = r.randrange(W), r.randrange(gy + 8, H); rr = r.choice([2, 3])
        d.ellipse([x - rr, y - rr * 0.6, x + rr, y + rr * 0.6], fill=(190, 150, 100, 255))
    xs = np.linspace(0.14, 0.86, len(houses)) if len(houses) > 1 else [0.5]
    for h, xf in zip(houses, xs):
        sub = 'mosques' if h.startswith('mosque') else ('shops' if h.startswith('shop') else 'houses')
        sp = fit(Image.open(f'{A}/scenery/{sub}/{h}.png').convert('RGBA'), H * (0.44 if sub != 'mosques' else 0.56))
        a = np.asarray(sp)[:, :, 3] > 40; fr = np.where(a.mean(1) > 0.5)[0]; foot = fr[-1] if len(fr) else sp.height - 1
        base = H * 0.72
        near.alpha_composite(sp, (int(xf * W - sp.width / 2), int(base - foot)))
    live = []
    for k, tr in enumerate(trees):
        sp = fit(Image.open(f'{A}/scenery/trees/{tr}.png').convert('RGBA'), H * r.uniform(0.46, 0.56))
        live.append(dict(sp=sp, x=(k + 0.5) / len(trees) * W + r.uniform(-60, 60), base=H * r.uniform(0.76, 0.80), ph=r.random() * 6))
    grass = [dict(x=r.uniform(0, W), y=H * r.uniform(0.88, 1.0), h=r.uniform(12, 26), ph=r.random() * 6,
                  col=r.choice([(150, 160, 70), (120, 140, 60), (170, 165, 90)])) for _ in range(26)]
    return dict(sky=sky(skyname), near=near, live=live, grass=grass)


def draw_bg(bg, t):
    off = int((t * 6) % (bg['sky'].width - W))                 # облака плывут
    cv = bg['sky'].crop((off, 0, off + W, H)).convert('RGBA')
    cv.alpha_composite(bg['near'])
    for o in bg['live']:
        sp = o['sp']; sw = math.sin(t * 1.3 + o['ph']) * 1.2; sl = int(sp.height * 0.55)
        left, top = int(o['x'] - sp.width / 2), int(o['base'] - sp.height)
        trunk = sp.crop((0, sl, sp.width, sp.height)); crown = sp.crop((0, 0, sp.width, sl + 8))
        cv.alpha_composite(trunk, (left, top + sl))
        cv.alpha_composite(crown.rotate(sw, resample=Image.BICUBIC, center=(sp.width / 2, sl + 8)), (left, top))
        for fx, fy in o.get('fruits', []):
            d = ImageDraw.Draw(cv); x, y = left + fx * sp.width + sw * 2, top + fy * sp.height
            d.ellipse([x - 7, y - 7, x + 7, y + 7], fill=(245, 150, 40), outline=(150, 80, 20))
    return cv


def draw_grass(cv, bg, t):
    d = ImageDraw.Draw(cv)
    for o in bg['grass']:
        sw = math.sin(t * 2.4 + o['ph']); x, y, hh = o['x'], o['y'], o['h']
        for k in range(-2, 3):
            d.line([(x + k * 3, y), (x + k * 4 + sw * hh * 0.35 + k * hh * 0.1, y - hh * (1 - abs(k) * 0.15))], fill=o['col'], width=2)


def title(text, sub, t, dur):
    im = sky('sunset').crop((0, 0, W, H)).convert('RGBA'); d = ImageDraw.Draw(im)
    d.rounded_rectangle([70, 70, W - 70, H - 70], radius=30, outline=(255, 245, 220), width=5)
    for txt, f, y in ((text, ImageFont.truetype(FONT, 72), 0.40), (sub, ImageFont.truetype(FONT, 34), 0.55)):
        bb = d.textbbox((0, 0), txt, font=f); x = (W - bb[2] + bb[0]) / 2
        d.text((x + 3, H * y + 3), txt, font=f, fill=(60, 40, 30)); d.text((x, H * y), txt, font=f, fill='white')
    k = min(1, t / 0.6, (dur - t) / 0.6)
    return Image.blend(Image.new('RGBA', (W, H), 'black'), im, max(0, k))


def label(cv, txt):
    d = ImageDraw.Draw(cv); f = ImageFont.truetype(FONT, 26); bb = d.textbbox((0, 0), txt, font=f)
    d.rounded_rectangle([20, 18, 44 + bb[2], 30 + bb[3]], radius=10, fill=(0, 0, 0, 120)); d.text((32, 22), txt, font=f, fill='white')


# ---------- сцены ----------
P = {c: _P(c, HEIGHT[c] * H) for c in ('yusuf', 'maryam', 'ahmad')}
FRONT = {c: fit(Image.open(f'{NS}/characters/{c}.png').convert('RGBA'), HEIGHT[c] * H) for c in ('amina', 'mahmud', 'halima', 'ahmad', 'yusuf', 'maryam')}
RUN = ['run_0', 'run_1', 'run_2', 'run_3']
CR = ['crouch_0', 'crouch_1', 'crouch_2', 'crouch_3']; KN = ['kneel_0', 'kneel_1', 'kneel_2', 'kneel_3']
SIT = ['sit_0', 'sit_1', 'sit_2', 'sit_3']; JUMP = ['jump_0', 'jump_1', 'jump_2', 'jump_3']
FR = ['fruit_0', 'fruit_1', 'fruit_2', 'fruit_3']


def shadow(cv, x, w, y=GROUND, k=1.0):
    sh = Image.new('RGBA', cv.size); d = ImageDraw.Draw(sh)
    d.ellipse([x - w / 2, y - w * 0.07, x + w / 2, y + w * 0.07], fill=(60, 40, 20, int(70 * k)))
    cv.alpha_composite(sh.filter(ImageFilter.GaussianBlur(4)))


def stone_draw(cv, cx, roll, r):
    s = Image.new('RGBA', (int(r * 2) + 6, int(r * 2) + 6)); d = ImageDraw.Draw(s); R = int(r)
    d.ellipse([3, 3, 2 * R, 2 * R], fill=(140, 130, 118), outline=(80, 70, 60), width=4)
    d.arc([R // 3, R // 3, 2 * R - R // 3, 2 * R - R // 6], 200, 320, fill=(175, 165, 150), width=6)
    d.ellipse([R - 10, R + 10, R + 8, R + 24], fill=(110, 100, 90)); d.ellipse([R + 20, R - 30, R + 32, R - 20], fill=(115, 105, 95))
    s = s.rotate(-math.degrees(roll), resample=Image.BICUBIC)
    shadow(cv, cx, r * 2.2); cv.alpha_composite(s, (int(cx - s.width / 2), int(GROUND - s.height + 6)))


def pusher_x(p, name, contact_x, face=1):
    """x героя так, чтобы ладони кадра name были ровно на contact_x."""
    f = p.fr[name]; return contact_x - (f['hand'][0] - f['ax']) * face


def sc_stone():
    bg = street('sunny', ['house_a_01', 'mosque_02', 'house_b_03'], ['tree_a_02', 'tree_b_04'], 2)
    py, pm = P['yusuf'], P['maryam']
    r = max(push_object_size(py), push_object_size(pm)) / 2           # камень по высоте ладоней
    x0, x1 = W * 0.52, W * 0.82
    def scx(t): return x0 if t < 12 else x0 + (x1 - x0) * ease(min(1, (t - 12) / 11))
    PUSH = ['push_0', 'push_1']
    y = Track(py, -80).cycle(0, 3.2, RUN).hold(3.2, 4.5, 'stand').seq(4.5, CR).hold(5.4, 6.6, 'crouch_3').seq(6.6, CR[::-1]) \
        .hold(7.5, 9, 'stand').cycle(9, 10, RUN).cycle(10, 23, PUSH, 3).hold(23, 30, 'stand').turn(25, -1)
    m = Track(pm, -80).hold(0, 9, 'stand').cycle(9, 11.5, RUN).cycle(11.5, 23, PUSH, 3).hold(23, 30, 'stand').turn(24, -1)
    def contact_x(tr, p, t, t_run0, t_run1, start):
        n = tr.state(t)[0] if t < 23 else 'push_0'
        tx = pusher_x(p, n if n.startswith('push') else 'push_0', scx(t) - r)
        if t < t_run0: return start
        if t < t_run1: return start + (tx - start) * (t - t_run0) / (t_run1 - t_run0)
        return tx
    def yx(t):
        if t < 3.2: return -80 + (W * 0.30 + 80) * t / 3.2
        return contact_x(y, py, t, 9, 10, W * 0.30)
    def mx(t): return contact_x(m, pm, t, 9, 11.5, -80)
    y.xfn, m.xfn = yx, mx
    def f(t):
        cv = draw_bg(bg, t); cx = scx(t); stone_draw(cv, cx, (cx - x0) / r, r)
        hy = y.draw(cv, t)
        n = m.state(t)[0]
        hm = m.p.draw(cv, n, mx(t), GROUND + 16, m.state(t)[1]) if t >= 9 else None   # Марьям — на полшага ближе к зрителю
        for who, h, tr in (('Юсуф', hy, y), ('Марьям', hm, m)):
            if h and tr.state(t)[0].startswith('push'):
                contact_qa(f'камень/{who} t={t:.2f}', h, (cx - r, h[1]), tol=8)
                if h[1] < GROUND - 2 * r: pose_lib.QA.append(f'камень/{who} t={t:.2f}: ладони выше камня')
        draw_grass(cv, bg, t); label(cv, 'Бег · присед · толкают камень'); return cv
    return f, 30


def sc_fruit():
    bg = street('cloudy', ['house_b_01', 'house_a_06'], ['tree_a_05'], 4)
    tr = bg['live'][0]; pm, py = P['maryam'], P['yusuf']
    hx, hy = pm.hand('fruit_2', W * 0.52, GROUND)                      # фрукт висит ровно там, куда дотягивается рука
    tr['x'] = hx + tr['sp'].width * 0.05; tr['base'] = GROUND + 4
    left, top = tr['x'] - tr['sp'].width / 2, tr['base'] - tr['sp'].height
    fr_pt = ((hx - left) / tr['sp'].width, (hy - top) / tr['sp'].height)
    tr['fruits'] = [fr_pt, (0.3, 0.22), (0.62, 0.15)]
    m = Track(pm, W * 0.52).hold(0, 2, 'stand').seq(2, FR[:3]).hold(2.66, 4, 'fruit_2').hold(4, 4.6, 'fruit_3').hold(4.6, 6, 'hold_0') \
        .turn(6.5, -1).hold(6, 13, 'hold_0').hold(13, 19, 'give_0').hold(19, 25, 'stand')
    y = Track(py, -80).cycle(5, 9, RUN).move(5, 9, W * 0.30).hold(9, 13, 'stand').hold(13, 19, 'hold_0').hold(19, 25, 'stand')
    def f(t):
        cv = draw_bg(bg, t)
        tr['fruits'] = [fr_pt, (0.3, 0.22), (0.62, 0.15)] if t < 4 else [(0.3, 0.22), (0.62, 0.15)]
        if t >= 13: pass
        hy_ = y.draw(cv, t); hm = m.draw(cv, t); d = ImageDraw.Draw(cv)
        if 4 <= t < 16: fx, fy = hm                                    # фрукт в руке Марьям
        elif 16 <= t < 19: fx, fy = hm[0] + (hy_[0] - hm[0]) * ease((t - 16) / 1.2), hm[1] + (hy_[1] - hm[1]) * ease((t - 16) / 1.2)
        elif t >= 19: fx, fy = None, None
        else: fx = None
        if fx is not None: d.ellipse([fx - 8, fy - 8, fx + 8, fy + 8], fill=(245, 150, 40), outline=(150, 80, 20))
        draw_grass(cv, bg, t); label(cv, 'Срывает фрукт · отдаёт'); return cv
    return f, 25


def sc_sit():
    bg = street('sunny', ['house_a_07', 'house_b_05', 'shop_03'], ['tree_b_02'], 6)
    a = Track(P['ahmad'], W * 0.66, -1).hold(0, 2, 'stand').seq(2, CR).hold(2.9, 4.5, 'crouch_3').seq(4.5, CR[::-1]).hold(5.4, 8, 'stand').seq(8, KN).hold(8.9, 30, 'kneel_3')
    y = Track(P['yusuf'], W * 0.28).hold(0, 11, 'stand').seq(11, SIT).hold(11.9, 30, 'sit_3')
    m = Track(P['maryam'], W * 0.42).hold(0, 13, 'stand').seq(13, KN).hold(13.9, 30, 'kneel_3')
    def f(t):
        cv = draw_bg(bg, t); y.draw(cv, t); m.draw(cv, t); a.draw(cv, t); draw_grass(cv, bg, t); label(cv, 'Присед · на колени · садятся'); return cv
    return f, 30


def sc_pull():
    bg = street('sunset', ['house_b_02', 'mosque_01'], ['tree_a_03', 'tree_b_07'], 8)
    pa, py = P['ahmad'], P['yusuf']
    def box_x(t): return W * 0.82 - (W * 0.30) * ease(min(1, max(0, (t - 3) / 14)))
    a = Track(pa, 0, -1).hold(0, 3, 'stand').cycle(3, 17, ['pull_0', 'pull_1'], 2).hold(17, 22, 'stand')
    y = Track(py, 0, -1).hold(0, 3, 'stand').cycle(3, 17, ['pull_0', 'pull_1'], 2).hold(17, 22, 'stand')
    rope = W * 0.30                                                 # длина верёвки до рук Ахмада
    a.xfn = lambda t: box_x(t) - rope
    y.xfn = lambda t: box_x(t) - rope - pa.height * 0.55
    def f(t):
        cv = draw_bg(bg, t); bx = box_x(t); d = ImageDraw.Draw(cv); bh = pa.height * 0.30
        shadow(cv, bx, 120)
        ha = a.draw(cv, t); hy = y.draw(cv, t); d = ImageDraw.Draw(cv)
        ring = (bx - 60, GROUND - bh * 0.5)
        if a.state(t)[0].startswith('pull'):
            d.line([hy, ha, ring], fill=(120, 90, 50), width=4)           # верёвка идёт через руки обоих к ящику
        d.rectangle([bx - 60, GROUND - bh, bx + 60, GROUND], fill=(160, 110, 60), outline=(90, 60, 30), width=4)
        d.line([(bx - 60, GROUND - bh / 2), (bx + 60, GROUND - bh / 2)], fill=(90, 60, 30), width=3)
        draw_grass(cv, bg, t); label(cv, 'Тянут ящик за верёвку'); return cv
    return f, 22


def sc_jump():
    bg = street('sunny', ['house_a_02', 'house_a_08'], ['tree_b_05', 'tree_a_07'], 10)
    def lift_fn(t0):
        def L(t):
            u = (t - t0) % 3.0
            return 0 if not (1.0 < u < 1.7) else math.sin((u - 1.0) / 0.7 * math.pi) * 90
        return L
    def jseq(tr, t0):
        for k in range(4):
            s0 = t0 + k * 3
            tr.hold(s0, s0 + 0.7, 'stand').hold(s0 + 0.7, s0 + 1.0, 'jump_0').hold(s0 + 1.0, s0 + 1.35, 'jump_1').hold(s0 + 1.35, s0 + 1.7, 'jump_2').hold(s0 + 1.7, s0 + 2.1, 'jump_3').hold(s0 + 2.1, s0 + 3, 'stand')
        return tr
    y = jseq(Track(P['yusuf'], W * 0.38), 0); m = jseq(Track(P['maryam'], W * 0.60, -1), 0.5)
    ly, lm = lift_fn(0), lift_fn(0.5)
    def f(t):
        cv = draw_bg(bg, t); y.draw(cv, t, ly); m.draw(cv, t, lm); draw_grass(cv, bg, t); label(cv, 'Прыгают от радости'); return cv
    return f, 13


def basket(cv, x, y):
    d = ImageDraw.Draw(cv)
    d.pieslice([x - 28, y - 32, x + 28, y + 8], 0, 180, fill=(190, 140, 70), outline=(110, 70, 30), width=3)
    for k in range(3): d.ellipse([x - 19 + k * 13, y - 24, x - 7 + k * 13, y - 11], fill=(245, 150, 40))


def sc_give():
    bg = street('cloudy', ['shop_05', 'house_b_04'], ['tree_a_08'], 12)
    pa, pm = P['ahmad'], P['maryam']
    ax_ = W * 0.42
    gx, gy = pa.hand('take_1', ax_, GROUND)                          # корзина стоит там, куда опускаются руки
    gy = GROUND
    a = Track(pa, ax_).hold(0, 2, 'stand').hold(2, 2.4, 'take_0').hold(2.4, 4, 'take_1').hold(4, 4.4, 'take_0').hold(4.4, 12, 'hold_0').hold(12, 15, 'give_0').hold(15, 20, 'stand')
    hx_give = pa.hand('give_0', ax_, GROUND)[0]
    mf = pm.fr['hold_0']; mx_ = hx_give + (mf['hand'][0] - mf['ax']) + 4                # Марьям встаёт так, чтобы её руки встретили корзину
    m = Track(pm, mx_, -1).hold(0, 12, 'stand').hold(12, 20, 'hold_0')
    def f(t):
        cv = draw_bg(bg, t)
        if t < 2.4: basket(cv, gx, gy)
        ha = a.draw(cv, t); hm = m.draw(cv, t)
        if 2.4 <= t < 12.6: basket(cv, *ha)                          # в руках у папы (каждый кадр — по точке рук)
        elif 12.6 <= t < 13.4:                                       # передача: из рук в руки, руки обоих протянуты
            u = ease((t - 12.6) / 0.8); basket(cv, ha[0] + (hm[0] - ha[0]) * u, ha[1] + (hm[1] - ha[1]) * u)
            if abs(ha[0] - hm[0]) > 40: pose_lib.QA.append(f'корзина t={t:.2f}: руки далеко (dx={abs(ha[0]-hm[0]):.0f})')
        elif t >= 13.4: basket(cv, *hm)
        draw_grass(cv, bg, t); label(cv, 'Берёт с земли · держит · отдаёт'); return cv
    return f, 20


def sc_family():
    bg = street('sunset', ['house_a_06', 'mosque_03', 'house_b_06'], ['tree_b_08'], 14)
    order = [('halima', 0.16), ('mahmud', 0.29), ('amina', 0.44), ('ahmad', 0.58), ('maryam', 0.72), ('yusuf', 0.84)]
    def f(t):
        cv = draw_bg(bg, t)
        for i, (c, xf) in enumerate(order):
            if c == 'ahmad' and t > 6: P['ahmad'].draw(cv, 'dua_0', W * xf, GROUND, 1); continue
            sp = FRONT[c]; shadow(cv, W * xf, sp.width * 0.8)
            cv.alpha_composite(sp, (int(W * xf - sp.width / 2), int(GROUND - sp.height)))
        draw_grass(cv, bg, t); label(cv, 'Вся семья · дуа'); return cv
    return f, 14


SCENES = [(lambda t: title('Новые герои', 'проверка движений · без звука', t, 5), 5), sc_stone(), sc_fruit(), sc_sit(), sc_pull(), sc_jump(), sc_give(), sc_family(),
          (lambda t: title('Конец демо', 'позы из библиотеки агента', t, 5), 5)]

if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else 'pose_demo.mp4'
    if os.environ.get('PREVIEW'):
        os.makedirs('/tmp/pv', exist_ok=True)
        for si, (f, dur) in enumerate(SCENES):
            for k, t in enumerate(np.linspace(0.2, dur - 0.2, 4)):
                f(t).convert('RGB').save(f'/tmp/pv/s{si}_{k}.jpg', quality=80)
        print('QA:', len(pose_lib.QA), pose_lib.QA[:5]); sys.exit()
    p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                          '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p', out], stdin=subprocess.PIPE)
    for si, (f, dur) in enumerate(SCENES):
        n = int(dur * FPS)
        for i in range(n):
            t = i / FPS; fr = f(t).convert('RGB')
            k = min(1, t / 0.4, (dur - t) / 0.4)                    # затемнение между сценами
            if k < 1: fr = Image.blend(Image.new('RGB', fr.size), fr, max(0, k))
            p.stdin.write(fr.tobytes())
        print('scene', si, 'ok', flush=True)
    p.stdin.close(); p.wait()
    if pose_lib.QA:
        print('QA контакта: ошибок', len(pose_lib.QA)); print('\n'.join(sorted(set(q.split(' t=')[0] for q in pose_lib.QA))))
        sys.exit(1)
