"""Локация «Рынок»: широкая улица (2 кадра в ширину) для панорамы камеры.
Слои: far (небо, дальний город) и near (дома, лавки, товары, песок). Запуск: python3 scenes/market_bg.py cache/market"""
import json, math, os, random, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from agent.engine.paint import rgb, shade, mix, bezier, ip, ellipse_pts, OUTLINE

OUT = sys.argv[1] if len(sys.argv) > 1 else 'cache/market'
W, H = 7680, 2160
STREET_Y = 1520                 # где кончаются дома и начинается улица
r = random.Random(21)


def grad(w, h, stops):
    t = np.linspace(0, 1, h)
    cs = np.array([s[1] for s in stops], float); ps = [s[0] for s in stops]
    col = np.stack([np.interp(t, ps, cs[:, i]) for i in range(3)], 1)
    return Image.fromarray(np.repeat(col[:, None, :], w, 1).astype(np.uint8))


def noise(w, h, cell, seed, oct_=4):
    g = np.random.default_rng(seed); acc = np.zeros((h, w)); a = 1; tot = 0
    for o in range(oct_):
        c = max(2, int(cell / 2 ** o))
        sm = g.random((h // c + 2, w // c + 2))
        acc += np.asarray(Image.fromarray((sm * 255).astype(np.uint8)).resize((w + 2 * c, h + 2 * c), Image.BICUBIC), float)[:h, :w] / 255 * a
        tot += a; a /= 2
    return acc / tot


def texture(img, box, cell, seed, k):
    x0, y0, x1, y1 = [int(v) for v in box]
    reg = np.asarray(img.crop((x0, y0, x1, y1)), float)
    n = noise(x1 - x0, y1 - y0, cell, seed)[..., None]
    img.paste(Image.fromarray(np.clip(reg * (1 + (n - 0.5) * 2 * k), 0, 255).astype(np.uint8)), (x0, y0))


# ---------- дальний слой ----------
far = grad(W, H, [(0, rgb('#79B2DB')), (0.45, rgb('#F6D9AE')), (1, rgb('#F9E6C4'))])
fd = ImageDraw.Draw(far)
for cx, cy, sc in [(900, 230, 1), (2600, 160, .8), (4200, 260, 1.1), (6100, 190, .9), (7300, 300, .7)]:
    for k in range(9):
        rx = (170 + r.random() * 150) * sc; ox = (r.random() - .5) * 480 * sc; oy = (r.random() - .5) * 60
        fd.ellipse([cx + ox - rx, cy + oy - rx * .36, cx + ox + rx, cy + oy + rx * .36], fill=(255, 244, 230))
far = far.filter(ImageFilter.GaussianBlur(3)) if False else far
haze1, haze2 = mix(rgb('#F6D9AE'), rgb('#B89384'), .35), mix(rgb('#F6D9AE'), rgb('#9C7466'), .55)
for base, col, sc, seed in [(1050, haze1, 1.0, 3), (1250, haze2, 1.3, 7)]:
    rr = random.Random(seed); x = -60
    while x < W:
        bw, bh = rr.randint(160, 340) * sc, rr.randint(180, 460) * sc
        fd.rectangle([x, base - bh, x + bw, H], fill=col)
        if rr.random() < .3:
            dr = bw * .42
            fd.ellipse([x + bw / 2 - dr, base - bh - dr * 1.1, x + bw / 2 + dr, base - bh + dr * .9], fill=col)
        if rr.random() < .12:                                      # минарет
            fd.rectangle([x + bw * .4, base - bh - 420 * sc, x + bw * .4 + 46 * sc, base - bh], fill=col)
            fd.polygon(ip([(x + bw * .4 - 8, base - bh - 420 * sc), (x + bw * .4 + 54 * sc, base - bh - 420 * sc), (x + bw * .4 + 23 * sc, base - bh - 500 * sc)]), fill=col)
        x += bw + rr.randint(-20, 30)

# ---------- ближний слой ----------
near = Image.new('RGB', (W, H)); near.paste(far)
nd = ImageDraw.Draw(near)
WALLS = [rgb('#D9B27C'), rgb('#E7CFA3'), rgb('#C98E5A'), rgb('#EFE3CC'), rgb('#D4A06A'), rgb('#BF8456')]
x = -40; houses = []
while x < W + 40:
    bw = r.randint(520, 860); top = r.randint(520, 900); col = r.choice(WALLS)
    houses.append((x, top, bw, col)); x += bw + r.randint(-10, 6)
for (hx, top, bw, col) in houses:
    nd.rectangle([hx, top, hx + bw, STREET_Y], fill=col)
    texture(near, (max(0, hx), top, min(W, hx + bw), STREET_Y), 60, int(hx) % 97 + 1, .09)
    nd = ImageDraw.Draw(near)
    nd.rectangle([hx, top, hx + bw, STREET_Y], outline=shade(col, .7), width=4)
    nd.rectangle([hx - 6, top - 34, hx + bw + 6, top + 4], fill=shade(col, 1.06), outline=shade(col, .7), width=3)   # парапет
    for bx in range(int(hx) + 40, int(hx + bw) - 20, 110):                                                       # балки-вигасы
        nd.rectangle([bx, top + 30, bx + 22, top + 52], fill=rgb('#6E4529'))
    # кладка
    for yy in range(top + 80, STREET_Y, 70):
        if r.random() < .5:
            sx = hx + r.randint(0, bw - 160); nd.line([(sx, yy), (sx + r.randint(60, 160), yy)], fill=shade(col, .86), width=3)
    # окна с машрабией или ставнями
    for wx in range(int(hx) + 90, int(hx + bw) - 160, 260):
        wy = top + 110 + r.randint(0, 60)
        if r.random() < .5:
            nd.rounded_rectangle([wx, wy, wx + 120, wy + 170], 50, fill=rgb('#3A2418'))
            for gy in range(wy + 10, wy + 170, 26):
                for gx in range(wx + 8, wx + 120, 26):
                    nd.polygon(ip([(gx + 10, gy), (gx + 20, gy + 10), (gx + 10, gy + 20), (gx, gy + 10)]), outline=rgb('#8A5A36'), width=3)
        else:
            nd.rectangle([wx, wy, wx + 120, wy + 150], fill=rgb('#2E3440'))
            for s_ in (0, 1):
                c2 = r.choice([rgb('#2E6F8E'), rgb('#3F7F5F'), rgb('#9C4A2F')])
                sx = wx - 50 if s_ == 0 else wx + 120
                nd.rectangle([sx, wy, sx + 50, wy + 150], fill=c2, outline=shade(c2, .6), width=3)
                for k in range(5): nd.line([(sx + 4, wy + 15 + k * 28), (sx + 46, wy + 15 + k * 28)], fill=shade(c2, .7), width=3)
        if r.random() < .5:                                                                                      # горшок с цветами
            nd.rectangle([wx + 10, wy + 170, wx + 110, wy + 182], fill=shade(col, .8))
            for k in range(5):
                fx = wx + 22 + k * 19
                nd.ellipse([fx - 12, wy + 140, fx + 12, wy + 166], fill=rgb('#5E8C3A'))
                nd.ellipse([fx - 6, wy + 136, fx + 6, wy + 148], fill=r.choice([rgb('#E76F51'), rgb('#F4D35E'), rgb('#E9A6C0')]))
    # арка входа/лавки
    ax = hx + bw * r.uniform(.3, .55); aw = 240
    nd.rectangle([ax - aw / 2, STREET_Y - 380, ax + aw / 2, STREET_Y], fill=rgb('#2B1B12'))
    nd.pieslice([ax - aw / 2, STREET_Y - 500, ax + aw / 2, STREET_Y - 260], 180, 360, fill=rgb('#2B1B12'))
    nd.arc([ax - aw / 2 - 16, STREET_Y - 516, ax + aw / 2 + 16, STREET_Y - 244], 180, 360, fill=shade(col, .75), width=14)

# гирлянда фонариков через улицу
for k in range(0, W, 1400):
    pts = bezier((k, 700), (k + 400, 860), (k + 1000, 860), (k + 1400, 700), 40)
    nd.line(ip(pts), fill=rgb('#4A3528'), width=4)
    for j in range(3, 40, 5):
        px, py = pts[j]
        c = r.choice([rgb('#E9C46A'), rgb('#E76F51'), rgb('#2A9D8F')])
        nd.line([(px, py), (px, py + 26)], fill=rgb('#4A3528'), width=3)
        nd.polygon(ip([(px - 16, py + 26), (px + 16, py + 26), (px + 20, py + 60), (px, py + 82), (px - 20, py + 60)]), fill=c, outline=OUTLINE)

# улица: песок, колеи, камешки, следы
nd.rectangle([0, STREET_Y, W, H], fill=rgb('#DDBB88'))
sand = grad(W, H - STREET_Y, [(0, rgb('#D6B07A')), (1, rgb('#EDCF9C'))])
near.paste(sand, (0, STREET_Y)); texture(near, (0, STREET_Y, W, H), 120, 9, .10); texture(near, (0, STREET_Y, W, H), 6, 19, .06)
nd = ImageDraw.Draw(near)
yy = STREET_Y + 40
while yy < H:
    k = (yy - STREET_Y) / (H - STREET_Y); ph = r.random() * 6
    nd.line([(xx, yy + (6 + 10 * k) * math.sin(xx / (170 + 120 * k) + ph)) for xx in range(0, W + 20, 24)], fill=rgb('#C9A471'), width=int(2 + 3 * k))
    yy += int(34 + 70 * k)
for wy in (1820, 1880):                                                                                          # колея от телеги
    nd.line([(xx, wy + 8 * math.sin(xx / 900)) for xx in range(0, W, 30)], fill=rgb('#C29A66'), width=12)
for _ in range(500):
    py = STREET_Y + 20 + r.random() ** .7 * (H - STREET_Y - 20); k = (py - STREET_Y) / (H - STREET_Y)
    px = r.random() * W; rr = (3 + r.random() * 7) * (.6 + k)
    c = mix(rgb('#9C8A74'), rgb('#C9B08C'), r.random())
    nd.ellipse([px - rr * 1.3, py - rr * .8, px + rr * 1.3, py + rr * .6], fill=c)

# лавки: стол, полосатый навес с фестонами, товары
GOODS = ['dates', 'fruit', 'pots', 'spice', 'carpet']
def stall(sx, kind):
    sy = STREET_Y + 60; w = 560
    nd.line([(sx + 20, sy - 420), (sx + 20, sy + 90)], fill=rgb('#6E4529'), width=16)
    nd.line([(sx + w - 20, sy - 420), (sx + w - 20, sy + 90)], fill=rgb('#6E4529'), width=16)
    c1, c2 = r.choice([(rgb('#C0392B'), rgb('#F5E6CC')), (rgb('#2A6F8F'), rgb('#F5E6CC')), (rgb('#D68A2E'), rgb('#FFF4DC')), (rgb('#3F7F5F'), rgb('#F5E6CC'))])
    for i in range(8):
        nd.polygon(ip([(sx - 30 + i * (w + 60) / 8, sy - 470), (sx - 30 + (i + 1) * (w + 60) / 8, sy - 470),
                       (sx - 30 + (i + 1) * (w + 60) / 8, sy - 370), (sx - 30 + i * (w + 60) / 8, sy - 370)]), fill=c1 if i % 2 else c2)
        cx_ = sx - 30 + (i + .5) * (w + 60) / 8
        nd.pieslice([cx_ - (w + 60) / 16, sy - 410, cx_ + (w + 60) / 16, sy - 330], 0, 180, fill=c1 if i % 2 else c2)
    nd.line([(sx - 30, sy - 470), (sx + w + 30, sy - 470)], fill=OUTLINE, width=4)
    nd.rectangle([sx, sy - 40, sx + w, sy + 10], fill=rgb('#8C5A34'), outline=OUTLINE, width=4)
    nd.rectangle([sx + 10, sy + 10, sx + w - 10, sy + 90], fill=rgb('#6E4529'))
    for i in range(6): nd.line([(sx + 20 + i * 90, sy + 14), (sx + 20 + i * 90, sy + 88)], fill=rgb('#55331C'), width=3)
    if kind == 'dates':
        for b in range(3):
            bx = sx + 90 + b * 180
            nd.chord([bx - 75, sy - 120, bx + 75, sy - 10], 0, 180, fill=rgb('#C9A15A'), outline=OUTLINE, width=3)
            for k in range(40):
                a = r.random() * math.pi; rr = r.random() * 62
                nd.ellipse([bx + math.cos(a) * rr - 9, sy - 70 - math.sin(a) * rr * .45 - 12, bx + math.cos(a) * rr + 9, sy - 70 - math.sin(a) * rr * .45 + 12], fill=mix(rgb('#7A2E0E'), rgb('#B5561E'), r.random()))
    elif kind == 'fruit':
        for b in range(3):
            bx = sx + 90 + b * 180; col = [rgb('#F28C28'), rgb('#B8323A'), rgb('#E9C46A')][b]
            for row in range(4):
                for k in range(6 - row):
                    fx = bx - 70 + row * 14 + k * 28; fy = sy - 52 - row * 24
                    nd.ellipse([fx - 15, fy - 15, fx + 15, fy + 15], fill=col, outline=shade(col, .7))
                    nd.ellipse([fx - 7, fy - 9, fx - 1, fy - 3], fill=shade(col, 1.3))
    elif kind == 'pots':
        for b in range(5):
            bx = sx + 60 + b * 110; hh = r.randint(90, 150); col = r.choice([rgb('#B5562F'), rgb('#A9552F'), rgb('#C07443')])
            nd.ellipse([bx - 42, sy - 40 - hh, bx + 42, sy - 30], fill=col, outline=OUTLINE, width=3)
            nd.rectangle([bx - 18, sy - 50 - hh, bx + 18, sy - 25 - hh], fill=shade(col, .8), outline=OUTLINE, width=2)
            nd.line([(bx - 30, sy - 40 - hh * .55), (bx + 30, sy - 40 - hh * .55)], fill=rgb('#F5E6CC'), width=4)
    elif kind == 'spice':
        for b in range(4):
            bx = sx + 80 + b * 135; col = [rgb('#C0392B'), rgb('#E9B33B'), rgb('#D2691E'), rgb('#6B8E23')][b]
            nd.rectangle([bx - 55, sy - 90, bx + 55, sy - 40], fill=rgb('#D9C49A'), outline=OUTLINE, width=3)
            nd.polygon(ip([(bx - 52, sy - 90), (bx + 52, sy - 90), (bx, sy - 160)]), fill=col, outline=shade(col, .6))
    else:
        for b in range(4):
            cy_ = sy - 60 - b * 40; col = [rgb('#8E2C2C'), rgb('#2A4F7F'), rgb('#7F5A2A'), rgb('#3F6F4F')][b]
            nd.rounded_rectangle([sx + 40, cy_ - 22, sx + w - 40, cy_ + 18], 18, fill=col, outline=OUTLINE, width=3)
            for k in range(int(sx + 60), int(sx + w - 60), 40):
                nd.polygon(ip([(k, cy_ - 2), (k + 10, cy_ - 12), (k + 20, cy_ - 2), (k + 10, cy_ + 8)]), fill=rgb('#E9C46A'))
for i, sx in enumerate(range(300, W - 500, 1250)):
    stall(sx, GOODS[i % len(GOODS)])

# передний план: телега с мешками и кувшины у стены
cx_ = 4600
nd.rectangle([cx_, 1700, cx_ + 520, 1780], fill=rgb('#8C5A34'), outline=OUTLINE, width=5)
for wx in (cx_ + 90, cx_ + 430):
    nd.ellipse([wx - 70, 1720, wx + 70, 1860], outline=rgb('#5A3A24'), width=14)
    for a in range(0, 360, 45):
        nd.line([(wx, 1790), (wx + 60 * math.cos(math.radians(a)), 1790 + 60 * math.sin(math.radians(a)))], fill=rgb('#5A3A24'), width=6)
for k in range(4):
    sx = cx_ + 40 + k * 115
    nd.rounded_rectangle([sx, 1590, sx + 110, 1705], 30, fill=rgb('#D9C49A'), outline=OUTLINE, width=3)
nd.line([(cx_ + 520, 1740), (cx_ + 760, 1640)], fill=rgb('#6E4529'), width=12)

os.makedirs(OUT, exist_ok=True)
far.save(OUT + '/far.png')
fa, na = np.asarray(far, int), np.asarray(near, int)
alpha = (np.abs(na - fa).max(2) > 6).astype(np.uint8) * 255; alpha[1000:] = 255
nr = near.convert('RGBA'); nr.putalpha(Image.fromarray(alpha).filter(ImageFilter.MaxFilter(3))); nr.save(OUT + '/near.png')
json.dump(dict(W=W, H=H, STREET_Y=STREET_Y), open(OUT + '/layout.json', 'w'))
print('market saved', OUT)
