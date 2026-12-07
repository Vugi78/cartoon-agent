"""Фон улицы для toon2: небо плывёт, дома стоят на земле, деревья и трава качаются."""
import math, random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
A = 'agent/assets'
W, H = 1280, 720


def cover(im, w, h):
    s = max(w / im.width, h / im.height)
    im = im.resize((int(im.width * s) + 1, int(im.height * s) + 1), Image.LANCZOS)
    x, y = (im.width - w) // 2, (im.height - h) // 2
    return im.crop((x, y, x + w, y + h))


def fit(im, h):
    s = h / im.height
    return im.resize((max(1, int(im.width * s)), max(1, int(h))), Image.LANCZOS)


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


def room(name):
    """Интерьер (мечеть, комната, кухня…): картинка целиком, без плывущего неба и травы; пол — линия земли сцены."""
    im = cover(Image.open(f'{A}/scenery/interiors/{name}.jpg').convert('RGB'), W, H)
    return dict(sky=im, near=Image.new('RGBA', (W, H)), live=[], grass=[], static=True)


def draw_bg(bg, t):
    if bg.get('static'): return bg['sky'].convert('RGBA')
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


