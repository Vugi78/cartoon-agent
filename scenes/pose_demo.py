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


# ---------- позы ----------
class Poses:
    """Все кадры персонажа в одном масштабе (по стоящему кадру), якорь — середина стоп."""
    def __init__(self, ch):
        self.ch = ch; self.fr = {}
        files = {os.path.basename(f)[:-4]: f for f in glob.glob(f'{NS}/poses/{ch}/*.png')}
        ref = Image.open(files.get('crouch_0') or files.get('kneel_0') or files.get('sit_0'))
        self.k = HEIGHT[ch] * H / ref.height
        for n, f in files.items():
            im = Image.open(f).convert('RGBA')
            im = im.resize((max(1, int(im.width * self.k)), max(1, int(im.height * self.k))), Image.LANCZOS)
            a = np.asarray(im)[:, :, 3] > 40
            rows = np.where(a.any(1))[0]; bot = rows[-1]
            band = a[max(0, bot - max(3, im.height // 25)):bot + 1]
            fx = np.where(band.any(0))[0].mean()
            self.fr[n] = (im, fx, bot)
        self.fr['stand'] = self.fr.get('crouch_0') or self.fr.get('kneel_0')

    def draw(self, cv, name, x, y=GROUND, face=1, alpha=1.0, lift=0):
        im, fx, bot = self.fr[name]
        if face < 0: im = im.transpose(Image.FLIP_LEFT_RIGHT); fx = im.width - fx
        if alpha < 1:
            im = im.copy(); im.putalpha(im.getchannel('A').point(lambda v: int(v * alpha)))
        cv.alpha_composite(im, (int(x - fx), int(y - bot - lift)))


def shadow(cv, x, w, y=GROUND, k=1.0):
    sh = Image.new('RGBA', cv.size); d = ImageDraw.Draw(sh)
    d.ellipse([x - w / 2, y - w * 0.07, x + w / 2, y + w * 0.07], fill=(60, 40, 20, int(70 * k)))
    cv.alpha_composite(sh.filter(ImageFilter.GaussianBlur(4)))


class Track:
    """Расписание поз: [(t0, t1, kind, args)]. kind: hold(name) | seq(names) | cycle(names, fps)."""
    def __init__(self, p, x, face=1):
        self.p, self.items, self.x0, self.face, self.moves = p, [], x, face, []

    def hold(self, t0, t1, n): self.items.append((t0, t1, 'hold', n)); return self
    def seq(self, t0, t1, names): self.items.append((t0, t1, 'seq', names)); return self
    def cycle(self, t0, t1, names, fps=8): self.items.append((t0, t1, 'cycle', (names, fps))); return self
    def move(self, t0, t1, x1, smooth=True): self.moves.append((t0, t1, x1, smooth)); return self
    def turn(self, t, face): self.items.append((t, t, 'face', face)); return self

    def x(self, t):
        x = self.x0
        for t0, t1, x1, sm in self.moves:
            if t >= t1: x = x1
            elif t > t0:
                u = (t - t0) / (t1 - t0); x = x + (x1 - x) * (ease(u) if sm else u); break
            else: break
        return x

    def draw(self, cv, t, lift_fn=None):
        face = self.face
        for t0, t1, k, a in self.items:
            if k == 'face' and t >= t0: face = a
        cur = None
        for it in self.items:
            if it[2] != 'face' and it[0] <= t: cur = it
        if cur is None: return
        t0, t1, k, a = cur; x = self.x(t)
        lift = lift_fn(t) if lift_fn else 0
        shadow(cv, x, self.p.fr['stand'][0].width * 0.9, k=max(0.3, 1 - lift / 120))
        if k == 'hold':
            self.p.draw(cv, a, x, face=face, lift=lift)
        elif k == 'cycle':
            names, fps = a; i = int((t - t0) * fps) % len(names)
            self.p.draw(cv, names[i], x, face=face, lift=lift)
        else:                                                # seq: плавный переход кадр→кадр (наплыв)
            u = min(1, max(0, (t - t0) / max(1e-3, t1 - t0))) * (len(a) - 1)
            i = int(u); f = u - i
            if i >= len(a) - 1: self.p.draw(cv, a[-1], x, face=face, lift=lift); return
            blend = ease(min(1, max(0, (f - 0.6) / 0.4)))       # 60% времени держим кадр, потом наплыв
            self.p.draw(cv, a[i], x, face=face, lift=lift)
            if blend > 0: self.p.draw(cv, a[i + 1], x, face=face, alpha=blend, lift=lift)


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
P = {c: Poses(c) for c in ('yusuf', 'maryam', 'ahmad')}
FRONT = {c: fit(Image.open(f'{NS}/characters/{c}.png').convert('RGBA'), HEIGHT[c] * H) for c in ('amina', 'mahmud', 'halima', 'ahmad', 'yusuf', 'maryam')}
RUN = ['run_0', 'run_1', 'run_2', 'run_3']
CR = ['crouch_0', 'crouch_1', 'crouch_2', 'crouch_3']; KN = ['kneel_0', 'kneel_1', 'kneel_2', 'kneel_3']
SIT = ['sit_0', 'sit_1', 'sit_2', 'sit_3']; JUMP = ['jump_0', 'jump_1', 'jump_2', 'jump_3']
FR = ['fruit_0', 'fruit_1', 'fruit_2', 'fruit_3']


def stone_draw(cv, x, t_roll, r=34):
    s = Image.new('RGBA', (r * 2 + 4, r * 2 + 4)); d = ImageDraw.Draw(s)
    d.ellipse([2, 2, r * 2, r * 2], fill=(140, 130, 118), outline=(80, 70, 60), width=3)
    d.arc([12, 14, r * 2 - 14, r * 2 - 6], 200, 320, fill=(175, 165, 150), width=4); d.ellipse([r - 6, r + 6, r + 6, r + 14], fill=(110, 100, 90))
    s = s.rotate(-math.degrees(t_roll), resample=Image.BICUBIC)
    shadow(cv, x, r * 2.2); cv.alpha_composite(s, (int(x - s.width / 2), int(GROUND - s.height + 4)))


def sc_stone():
    bg = street('sunny', ['house_a_01', 'mosque_02', 'house_b_03'], ['tree_a_02', 'tree_b_04'], 2)
    y = Track(P['yusuf'], -80).cycle(0, 3.2, RUN, 9).move(0, 3.2, W * 0.36).hold(3.2, 4.5, 'stand') \
        .seq(4.5, 7.5, CR).seq(7.5, 9.5, CR[::-1]).cycle(9.5, 22, ['push_0', 'push_1'], 2.2).move(9.5, 9.5, W * 0.36).move(12, 22, W * 0.68, False)
    m = Track(P['maryam'], -80).hold(0, 9, 'stand').cycle(9, 12, RUN, 9).move(9, 12, W * 0.29).cycle(12, 22, ['push_0', 'push_1'], 2.2).move(12, 22, W * 0.61, False) \
        .hold(22, 30, 'stand').turn(24, -1)
    y.hold(22, 30, 'stand').turn(25, -1)
    def stone_x(t): return W * 0.45 if t < 12 else W * 0.45 + (W * 0.77 - W * 0.45) * min(1, (t - 12) / 10)
    def f(t):
        cv = draw_bg(bg, t); x = stone_x(t); stone_draw(cv, x, (x - W * 0.45) / 34)
        m.draw(cv, t); y.draw(cv, t); draw_grass(cv, bg, t); label(cv, 'Бег · присед · толкают камень'); return cv
    return f, 30


def sc_fruit():
    bg = street('cloudy', ['house_b_01', 'house_a_06'], ['tree_a_05'], 4)
    tr = bg['live'][0]; tr['x'] = W * 0.62; tr['base'] = GROUND + 6; tr['fruits'] = [(0.3, 0.25), (0.55, 0.18), (0.7, 0.35), (0.42, 0.4)]
    m = Track(P['maryam'], W * 0.55).hold(0, 2, 'stand').seq(2, 8, FR).hold(8, 10, 'fruit_3').turn(9, -1).hold(10, 12, 'hold_0').hold(12, 20, 'give_0').hold(20, 25, 'stand')
    y = Track(P['yusuf'], -80).cycle(5, 9, RUN, 9).move(5, 9, W * 0.40).hold(9, 13, 'stand').hold(13, 20, 'hold_0').hold(20, 25, 'stand')
    def f(t):
        cv = draw_bg(bg, t)
        if t > 7: tr['fruits'] = tr['fruits'][:3]
        y.draw(cv, t); m.draw(cv, t); draw_grass(cv, bg, t); label(cv, 'Срывает фрукт · отдаёт'); return cv
    return f, 25


def sc_sit():
    bg = street('sunny', ['house_a_07', 'house_b_05', 'shop_03'], ['tree_b_02'], 6)
    a = Track(P['ahmad'], W * 0.62, -1).hold(0, 2, 'stand').seq(2, 6, CR).seq(6, 8, CR[::-1]).hold(8, 10, 'stand').seq(10, 15, KN).hold(15, 30, 'kneel_3')
    y = Track(P['yusuf'], W * 0.30).hold(0, 12, 'stand').seq(12, 17, SIT).hold(17, 30, 'sit_3')
    m = Track(P['maryam'], W * 0.40).hold(0, 14, 'stand').seq(14, 19, KN).hold(19, 30, 'kneel_3')
    def f(t):
        cv = draw_bg(bg, t); y.draw(cv, t); m.draw(cv, t); a.draw(cv, t); draw_grass(cv, bg, t); label(cv, 'Присед · на колени · садятся'); return cv
    return f, 30


def sc_pull():
    bg = street('sunset', ['house_b_02', 'mosque_01'], ['tree_a_03', 'tree_b_07'], 8)
    def box_x(t): return W * 0.78 - (W * 0.30) * ease(min(1, max(0, (t - 3) / 14)))
    a = Track(P['ahmad'], W * 0.55, -1).hold(0, 3, 'stand').cycle(3, 17, ['pull_0', 'pull_1'], 1.6).move(3, 17, W * 0.25).hold(17, 22, 'stand')
    y = Track(P['yusuf'], W * 0.44, -1).hold(0, 3, 'stand').cycle(3, 17, ['pull_0', 'pull_1'], 1.6).move(3, 17, W * 0.14).hold(17, 22, 'stand')
    def f(t):
        cv = draw_bg(bg, t); bx = box_x(t); d = ImageDraw.Draw(cv)
        ax = a.x(t); pulling = 3 <= t < 17
        if pulling: d.line([(ax - 40, GROUND - H * 0.26), (bx - 40, GROUND - 40)], fill=(120, 90, 50), width=4)
        shadow(cv, bx, 110); d.rectangle([bx - 55, GROUND - 80, bx + 55, GROUND], fill=(160, 110, 60), outline=(90, 60, 30), width=4)
        d.line([(bx - 55, GROUND - 40), (bx + 55, GROUND - 40)], fill=(90, 60, 30), width=3)
        y.draw(cv, t); a.draw(cv, t); draw_grass(cv, bg, t); label(cv, 'Тянут ящик'); return cv
    return f, 22


def sc_jump():
    bg = street('sunny', ['house_a_02', 'house_a_08'], ['tree_b_05', 'tree_a_07'], 10)
    def lift_fn(t0):
        def L(t):
            u = (t - t0) % 3.0
            return 0 if not (0.9 < u < 1.8) else math.sin((u - 0.9) / 0.9 * math.pi) * 90
        return L
    def jseq(tr, t0):
        for k in range(4):
            s = t0 + k * 3; tr.hold(s, s + 0.5, 'stand').hold(s + 0.5, s + 0.9, 'jump_0').hold(s + 0.9, s + 1.2, 'jump_1').hold(s + 1.2, s + 1.6, 'jump_2').hold(s + 1.6, s + 2.1, 'jump_3').hold(s + 2.1, s + 3, 'stand')
        return tr
    y = jseq(Track(P['yusuf'], W * 0.38), 0); m = jseq(Track(P['maryam'], W * 0.58, -1), 0.5)
    ly, lm = lift_fn(0), lift_fn(0.5)
    def f(t):
        cv = draw_bg(bg, t); y.draw(cv, t, ly); m.draw(cv, t, lm); draw_grass(cv, bg, t); label(cv, 'Прыгают от радости'); return cv
    return f, 13


def sc_give():
    bg = street('cloudy', ['shop_05', 'house_b_04'], ['tree_a_08'], 12)
    a = Track(P['ahmad'], W * 0.45).hold(0, 2, 'stand').seq(2, 6, ['stand', 'take_0', 'take_1']).seq(6, 9, ['take_1', 'hold_0']).hold(9, 12, 'hold_0').hold(12, 18, 'give_0').hold(18, 20, 'stand')
    m = Track(P['maryam'], W * 0.66, -1).hold(0, 12, 'stand').hold(12, 18, 'hold_0').hold(18, 20, 'stand')
    def f(t):
        cv = draw_bg(bg, t); d = ImageDraw.Draw(cv)
        # корзина: на земле → в руках у папы → у Марьям
        if t < 4.5: bx, by = W * 0.45 + 70, GROUND
        elif t < 12: bx, by = W * 0.45 + 34, GROUND - H * 0.24
        elif t < 15: bx, by = W * 0.45 + 34 + (W * 0.66 - 30 - W * 0.45 - 34) * ease((t - 12) / 3), GROUND - H * 0.24 + H * 0.06 * ease((t - 12) / 3)
        else: bx, by = W * 0.66 - 30, GROUND - H * 0.18
        a.draw(cv, t); m.draw(cv, t); d = ImageDraw.Draw(cv)
        d.pieslice([bx - 26, by - 30, bx + 26, by + 6], 0, 180, fill=(190, 140, 70), outline=(110, 70, 30), width=3)
        for k in range(3): d.ellipse([bx - 18 + k * 12, by - 22, bx - 6 + k * 12, by - 10], fill=(245, 150, 40))
        draw_grass(cv, bg, t); label(cv, 'Берёт с земли · держит · отдаёт'); return cv
    return f, 20


def sc_family():
    bg = street('sunset', ['house_a_06', 'mosque_03', 'house_b_06'], ['tree_b_08'], 14)
    order = [('halima', 0.16), ('mahmud', 0.29), ('amina', 0.44), ('ahmad', 0.58), ('maryam', 0.72), ('yusuf', 0.84)]
    def f(t):
        cv = draw_bg(bg, t)
        for i, (c, xf) in enumerate(order):
            if c == 'ahmad' and t > 6: P['ahmad'].draw(cv, 'dua_0', W * xf, face=1); continue
            sp = FRONT[c]; br = 1 + 0.008 * math.sin(t * 2 + i)
            im = sp.resize((sp.width, int(sp.height * br)), Image.LANCZOS)
            shadow(cv, W * xf, sp.width * 0.8); cv.alpha_composite(im, (int(W * xf - im.width / 2), int(GROUND - im.height)))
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
        sys.exit()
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
