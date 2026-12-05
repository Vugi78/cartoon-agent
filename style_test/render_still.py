"""Пробный кадр стиля: восточный двор с колодцем, вечерний свет, безликие герои.
Всё рисуется кодом (Pillow + numpy). Рисуем в 2x и уменьшаем для сглаживания."""
import math, random, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "agent"))
import realism
TILT = float(sys.argv[2]) if len(sys.argv) > 2 else 45.0
FILL = float(sys.argv[3]) if len(sys.argv) > 3 else 0.5
realism.check_ground("outdoor", "sand")
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageChops

OUT_W, OUT_H = 1920, 1080
S = 2
W, H = OUT_W * S, OUT_H * S
FLOOR_Y = int(H * 0.74)
rng = random.Random(7)
np_rng = np.random.default_rng(7)

# ---------- утилиты ----------
def rgb(h):
    h = h.lstrip('#'); return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))

def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))

def shade(c, f):
    return tuple(max(0, min(255, int(v * f))) for v in c)

def grad_img(w, h, stops, vertical=True):
    """stops: [(pos 0..1, (r,g,b)), ...]"""
    n = h if vertical else w
    t = np.linspace(0, 1, n)
    out = np.zeros((n, 3))
    ps = [s[0] for s in stops]; cs = np.array([s[1] for s in stops], float)
    for ch in range(3):
        out[:, ch] = np.interp(t, ps, cs[:, ch])
    arr = np.repeat(out[:, None, :], w, axis=1) if vertical else np.repeat(out[None, :, :], h, axis=0)
    return Image.fromarray(arr.astype(np.uint8), 'RGB')

def noise(w, h, cell, seed, octaves=3):
    g = np.random.default_rng(seed)
    acc = np.zeros((h, w)); amp = 1.0; tot = 0
    for o in range(octaves):
        c = max(2, int(cell / (2 ** o)))
        small = g.random((h // c + 2, w // c + 2))
        im = Image.fromarray((small * 255).astype(np.uint8)).resize((w + c * 2, h + c * 2), Image.BICUBIC)
        acc += np.asarray(im, float)[:h, :w] / 255 * amp
        tot += amp; amp *= 0.5
    return acc / tot

def paste_fill(canvas, mask, fill, opacity=1.0):
    """fill: (r,g,b) или Image RGB того же размера, mask: L"""
    if isinstance(fill, tuple):
        fill = Image.new('RGB', canvas.size, fill)
    if opacity < 1:
        mask = mask.point(lambda v: int(v * opacity))
    canvas.paste(fill, (0, 0), mask)

def new_mask():
    return Image.new('L', (W, H), 0)

def textured(base_img, mask, cell, seed, strength=0.18, octaves=4):
    """Наложить шум-текстуру на область."""
    n = noise(W, H, cell, seed, octaves)
    arr = np.asarray(base_img, float)
    f = 1 + (n[..., None] - 0.5) * 2 * strength
    tex = Image.fromarray(np.clip(arr * f, 0, 255).astype(np.uint8))
    base_img.paste(tex, (0, 0), mask)

def soft_shadow(canvas, mask, blur, opacity, color=(40, 25, 30)):
    m = mask.filter(ImageFilter.GaussianBlur(blur)).point(lambda v: int(v * opacity))
    canvas.paste(Image.new('RGB', canvas.size, color), (0, 0), m)

def poly(draw, pts, **kw):
    draw.polygon([(int(x), int(y)) for x, y in pts], **kw)

def bezier(p0, p1, p2, p3, n=40):
    pts = []
    for i in range(n + 1):
        t = i / n; u = 1 - t
        pts.append((u ** 3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t ** 3 * p3[0],
                    u ** 3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t ** 3 * p3[1]))
    return pts

def thick_path(pts, w0, w1):
    """Полигон вдоль ломаной с переменной толщиной."""
    left, right = [], []
    n = len(pts)
    for i, (x, y) in enumerate(pts):
        a = pts[max(0, i - 1)]; b = pts[min(n - 1, i + 1)]
        dx, dy = b[0] - a[0], b[1] - a[1]; L = math.hypot(dx, dy) or 1
        nx, ny = -dy / L, dx / L
        w = (w0 + (w1 - w0) * i / (n - 1)) / 2
        left.append((x + nx * w, y + ny * w)); right.append((x - nx * w, y - ny * w))
    return left + right[::-1]

OUTLINE = (58, 38, 34)
LW = 4  # толщина контура в 2x

# ---------- палитра вечера ----------
SKY_TOP, SKY_MID, SKY_LOW = rgb('#6FA3CF'), rgb('#F3C99A'), rgb('#FBE3B8')
WALL = rgb('#D8B07E'); WALL_DARK = rgb('#B98B5C')
STONE = rgb('#CDB089'); WOOD = rgb('#7A4B2C'); WOOD_DARK = rgb('#55301B')
LIGHT = (255, 214, 150)

canvas = grad_img(W, H, [(0, SKY_TOP), (0.42, SKY_MID), (0.74, SKY_LOW), (1, SKY_LOW)])
d = ImageDraw.Draw(canvas)

# солнечное свечение слева сверху
yy, xx = np.mgrid[0:H, 0:W]
sun = (W * 0.16, H * 0.12)
dist = np.hypot(xx - sun[0], yy - sun[1]) / (W * 0.55)
glow = np.clip(1 - dist, 0, 1) ** 2.2
arr = np.asarray(canvas, float)
arr = arr + glow[..., None] * np.array([70, 45, 10])
canvas = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
d = ImageDraw.Draw(canvas)

# облака (мягкие)
cl = Image.new('L', (W, H), 0); cd = ImageDraw.Draw(cl)
for cx, cy, sc in [(0.45, 0.10, 1.0), (0.70, 0.17, 0.8), (0.92, 0.07, 0.7), (0.30, 0.22, 0.6)]:
    for k in range(9):
        rx = (180 + rng.random() * 160) * sc; ry = rx * 0.38
        ox = (rng.random() - 0.5) * 520 * sc; oy = (rng.random() - 0.5) * 70 * sc
        cd.ellipse([W * cx + ox - rx, H * cy + oy - ry, W * cx + ox + rx, H * cy + oy + ry], fill=255)
cl = cl.filter(ImageFilter.GaussianBlur(26))
paste_fill(canvas, cl, (255, 240, 226), 0.75)
d = ImageDraw.Draw(canvas)

# ---------- дальний город (дымка) ----------
def far_city(base_y, color, seed, scale):
    r = random.Random(seed)
    m = new_mask(); md = ImageDraw.Draw(m)
    x = -50
    while x < W + 50:
        bw = r.randint(140, 320) * scale; bh = r.randint(160, 420) * scale
        md.rectangle([x, base_y - bh, x + bw, base_y + 400], fill=255)
        if r.random() < 0.35:  # купол
            dr = bw * 0.42
            md.ellipse([x + bw / 2 - dr, base_y - bh - dr * 1.1, x + bw / 2 + dr, base_y - bh + dr * 0.9], fill=255)
            md.rectangle([x + bw / 2 - 3 * scale, base_y - bh - dr * 1.5, x + bw / 2 + 3 * scale, base_y - bh - dr], fill=255)
        x += bw + r.randint(-30, 40) * scale
    paste_fill(canvas, m, color)

far_city(int(H * 0.44), mix(SKY_MID, (190, 150, 140), 0.35), 3, 1.0)
# минарет
mx = int(W * 0.66)
m = new_mask(); md = ImageDraw.Draw(m)
md.rectangle([mx - 34, H * 0.12, mx + 34, H * 0.5], fill=255)
md.rectangle([mx - 58, H * 0.22, mx + 58, H * 0.235], fill=255)          # балкон
md.polygon([(mx - 40, H * 0.12), (mx + 40, H * 0.12), (mx, H * 0.065)], fill=255)  # шпиль
md.rectangle([mx - 3, H * 0.045, mx + 3, H * 0.07], fill=255)
md.ellipse([mx - 16, H * 0.028, mx + 16, H * 0.05], fill=255)
md.ellipse([mx - 9, H * 0.026, mx + 19, H * 0.046], fill=0)              # полумесяц
paste_fill(canvas, m, mix(SKY_MID, (175, 135, 130), 0.5))
far_city(int(H * 0.52), mix(SKY_MID, (165, 120, 105), 0.55), 11, 1.25)
# большой купол мечети
m = new_mask(); md = ImageDraw.Draw(m)
cxm = W * 0.80
md.ellipse([cxm - 260, H * 0.27, cxm + 260, H * 0.53], fill=255)
md.rectangle([cxm - 300, H * 0.40, cxm + 300, H * 0.6], fill=255)
md.rectangle([cxm - 4, H * 0.23, cxm + 4, H * 0.28], fill=255)
paste_fill(canvas, m, mix(SKY_MID, (160, 112, 98), 0.62))
d = ImageDraw.Draw(canvas)

# ---------- стена двора ----------
WALL_TOP = int(H * 0.36)
wall = grad_img(W, H, [(0, WALL), (0.36, mix(WALL, LIGHT, 0.25)), (0.74, WALL_DARK), (1, WALL_DARK)])
wall_mask = new_mask(); ImageDraw.Draw(wall_mask).rectangle([0, WALL_TOP, W, FLOOR_Y], fill=255)
# горизонтальный градиент света: слева светлее
lr = grad_img(W, H, [(0, (255, 235, 200)), (1, (200, 170, 150))], vertical=False)
wall = ImageChops.multiply(wall, lr.point(lambda v: min(255, v + 40)))
textured(wall, wall_mask, 90, 21, 0.10, 5)
canvas.paste(wall, (0, 0), wall_mask)
d = ImageDraw.Draw(canvas)
# каменная кладка
row_h = 64
for ry in range(WALL_TOP + 30, FLOOR_Y, row_h):
    off = (ry // row_h) % 2 * 70
    d.line([(0, ry), (W, ry)], fill=shade(WALL_DARK, 0.86), width=3)
    for bx in range(-off, W, 140 + rng.randint(-10, 10)):
        d.line([(bx, ry), (bx, ry + row_h)], fill=shade(WALL_DARK, 0.86), width=3)
        if rng.random() < 0.18:  # отдельные камни темнее/светлее
            c = shade(WALL, 0.9 + rng.random() * 0.15)
            d.rectangle([bx + 4, ry + 4, bx + 136, ry + row_h - 4], fill=None, outline=None)
# верхний бортик стены
d.rectangle([0, WALL_TOP - 26, W, WALL_TOP + 30], fill=shade(WALL, 1.05))
d.rectangle([0, WALL_TOP + 22, W, WALL_TOP + 34], fill=shade(WALL_DARK, 0.8))
d.line([(0, WALL_TOP - 26), (W, WALL_TOP - 26)], fill=shade(WALL_DARK, 0.75), width=4)
# тень от бортика
sh = new_mask(); ImageDraw.Draw(sh).rectangle([0, WALL_TOP + 34, W, WALL_TOP + 70], fill=255)
soft_shadow(canvas, sh, 18, 0.25)
d = ImageDraw.Draw(canvas)
# трещинки
for _ in range(14):
    x0 = rng.randint(0, W); y0 = rng.randint(WALL_TOP + 60, FLOOR_Y - 60)
    pts = [(x0, y0)]
    for k in range(5):
        x0 += rng.randint(-18, 18); y0 += rng.randint(8, 26); pts.append((x0, y0))
    d.line(pts, fill=shade(WALL_DARK, 0.7), width=2)

# ---------- арка с дверью ----------
def arch_shape(cx, top, w, bottom):
    pts = [(cx - w / 2, bottom)]
    for i in range(41):
        a = math.pi + math.pi * i / 40
        pts.append((cx + math.cos(a) * w / 2, top + w / 2 + math.sin(a) * w / 2 * 1.15))
    pts.append((cx + w / 2, bottom))
    return pts

DOOR_CX, DOOR_W, DOOR_TOP = int(W * 0.60), 560, int(H * 0.42)
# обрамление арки с орнаментом
frame = arch_shape(DOOR_CX, DOOR_TOP - 60, DOOR_W + 120, FLOOR_Y)
poly(d, frame, fill=shade(WALL, 1.12), outline=shade(WALL_DARK, 0.7))
# орнаментная полоса (геометрия)
for i in range(0, 41, 2):
    a = math.pi + math.pi * i / 40
    px = DOOR_CX + math.cos(a) * (DOOR_W / 2 + 32); py = DOOR_TOP - 60 + (DOOR_W + 120) / 2 + math.sin(a) * (DOOR_W / 2 + 32) * 1.15
    s_ = 12
    d.polygon([(px, py - s_), (px + s_, py), (px, py + s_), (px - s_, py)], fill=rgb('#2E6F8E'))
    d.ellipse([px - 4, py - 4, px + 4, py + 4], fill=rgb('#E9C46A'))
door = arch_shape(DOOR_CX, DOOR_TOP, DOOR_W, FLOOR_Y)
poly(d, door, fill=WOOD, outline=OUTLINE)
dm = new_mask(); ImageDraw.Draw(dm).polygon([(int(x), int(y)) for x, y in door], fill=255)
door_img = grad_img(W, H, [(0, shade(WOOD, 1.15)), (1, shade(WOOD, 0.8))], vertical=False)
textured(door_img, dm, 18, 5, 0.22, 3)
canvas.paste(door_img, (0, 0), dm)
d = ImageDraw.Draw(canvas)
# доски, створки, гвозди
for k in range(1, 8):
    x = DOOR_CX - DOOR_W / 2 + DOOR_W * k / 8
    d.line([(x, DOOR_TOP + 40), (x, FLOOR_Y)], fill=WOOD_DARK, width=3)
d.line([(DOOR_CX, DOOR_TOP), (DOOR_CX, FLOOR_Y)], fill=OUTLINE, width=6)
for yb in (DOOR_TOP + 300, DOOR_TOP + 620):
    d.rectangle([DOOR_CX - DOOR_W / 2 + 10, yb, DOOR_CX + DOOR_W / 2 - 10, yb + 26], fill=shade(WOOD_DARK, 0.9))
    for xs in range(int(DOOR_CX - DOOR_W / 2 + 34), int(DOOR_CX + DOOR_W / 2 - 20), 46):
        d.ellipse([xs - 7, yb + 6, xs + 7, yb + 20], fill=rgb('#C9A15A'), outline=OUTLINE)
for s_ in (-1, 1):  # кольца-ручки
    hx = DOOR_CX + s_ * 46; hy = DOOR_TOP + 470
    d.ellipse([hx - 26, hy - 4, hx + 26, hy + 48], outline=rgb('#C9A15A'), width=7)
    d.ellipse([hx - 10, hy - 14, hx + 10, hy + 6], fill=rgb('#C9A15A'), outline=OUTLINE)
# ступенька
d.rectangle([DOOR_CX - DOOR_W / 2 - 80, FLOOR_Y - 26, DOOR_CX + DOOR_W / 2 + 80, FLOOR_Y + 14], fill=shade(STONE, 1.08), outline=shade(STONE, 0.7), width=3)

# ---------- окно с машрабией ----------
WIN_CX, WIN_W, WIN_TOP = int(W * 0.86), 380, int(H * 0.44)
win = arch_shape(WIN_CX, WIN_TOP, WIN_W, WIN_TOP + 560)
poly(d, arch_shape(WIN_CX, WIN_TOP - 30, WIN_W + 60, WIN_TOP + 590), fill=shade(WALL, 1.1), outline=shade(WALL_DARK, 0.7))
poly(d, win, fill=rgb('#3A2418'))
wm = new_mask(); ImageDraw.Draw(wm).polygon([(int(x), int(y)) for x, y in win], fill=255)
lat = Image.new('L', (W, H), 0); ld = ImageDraw.Draw(lat)
step = 46
for gy in range(WIN_TOP - 40, WIN_TOP + 600, step):
    for gx in range(WIN_CX - WIN_W, WIN_CX + WIN_W, step):
        ox = (gy // step) % 2 * step / 2
        cx_, cy_ = gx + ox, gy
        ld.polygon([(cx_, cy_ - 20), (cx_ + 20, cy_), (cx_, cy_ + 20), (cx_ - 20, cy_)], outline=255, width=7)
        ld.ellipse([cx_ - 6, cy_ - 6, cx_ + 6, cy_ + 6], fill=255)
lat = ImageChops.multiply(lat, wm)
paste_fill(canvas, lat, rgb('#8A5A36'))
d = ImageDraw.Draw(canvas)
d.rectangle([WIN_CX - WIN_W / 2 - 40, WIN_TOP + 560, WIN_CX + WIN_W / 2 + 40, WIN_TOP + 590], fill=shade(STONE, 1.05), outline=shade(STONE, 0.7), width=3)
# горшок с цветком на подоконнике
px_, py_ = WIN_CX + 130, WIN_TOP + 560
poly(d, [(px_ - 34, py_ - 70), (px_ + 34, py_ - 70), (px_ + 24, py_), (px_ - 24, py_)], fill=rgb('#B5562F'), outline=OUTLINE, width=3)
for k in range(9):
    a = -math.pi / 2 + (k - 4) * 0.28
    lx, ly = px_ + math.cos(a) * 80, py_ - 70 + math.sin(a) * 90
    d.line([(px_, py_ - 70), (lx, ly)], fill=rgb('#4E7A3A'), width=5)
    d.ellipse([lx - 16, ly - 9, lx + 16, ly + 9], fill=rgb('#6E9E4A'))
for k in range(4):
    fx, fy = px_ + (k - 1.5) * 36, py_ - 150 - (k % 2) * 20
    for p in range(5):
        a = p * 2 * math.pi / 5
        d.ellipse([fx + math.cos(a) * 12 - 9, fy + math.sin(a) * 12 - 9, fx + math.cos(a) * 12 + 9, fy + math.sin(a) * 12 + 9], fill=rgb('#E76F51'))
    d.ellipse([fx - 6, fy - 6, fx + 6, fy + 6], fill=rgb('#F4D35E'))

# ---------- фонарь ----------
LX, LY = DOOR_CX + DOOR_W / 2 + 130, DOOR_TOP + 40
d.line([(LX - 90, LY - 60), (LX, LY - 60), (LX, LY)], fill=OUTLINE, width=8)
glow_m = new_mask(); ImageDraw.Draw(glow_m).ellipse([LX - 120, LY - 20, LX + 120, LY + 220], fill=255)
paste_fill(canvas, glow_m.filter(ImageFilter.GaussianBlur(40)), (255, 210, 120), 0.45)
d = ImageDraw.Draw(canvas)
poly(d, [(LX - 40, LY + 20), (LX + 40, LY + 20), (LX + 52, LY + 120), (LX, LY + 175), (LX - 52, LY + 120)], fill=rgb('#FFD27A'), outline=OUTLINE, width=4)
for k in (-1, 0, 1):
    d.line([(LX + k * 26, LY + 20), (LX + k * 34, LY + 125)], fill=rgb('#7A4B2C'), width=4)
poly(d, [(LX - 46, LY + 22), (LX + 46, LY + 22), (LX, LY - 8)], fill=rgb('#A06A2C'), outline=OUTLINE, width=3)

# ---------- виноградная лоза по стене ----------
def leaf(dr, x, y, size, ang, col):
    pts = []
    for i in range(24):
        t = i / 24 * 2 * math.pi
        r = size * (0.55 + 0.45 * abs(math.sin(t * 2.5)))
        pts.append((x + math.cos(t + ang) * r, y + math.sin(t + ang) * r * 0.85))
    dr.polygon(pts, fill=col, outline=shade(col, 0.7))
vine_pts = bezier((DOOR_CX - 420, FLOOR_Y), (DOOR_CX - 560, H * 0.55), (DOOR_CX - 200, H * 0.42), (DOOR_CX - 60, WALL_TOP + 10), 60)
d.line(vine_pts, fill=rgb('#6B4A2B'), width=12)
for i, (x, y) in enumerate(vine_pts[::2]):
    for s_ in (-1, 1):
        if rng.random() < 0.85:
            col = mix(rgb('#5E8C3A'), rgb('#9CC25A'), rng.random())
            leaf(d, x + s_ * rng.randint(20, 50), y + rng.randint(-20, 20), rng.randint(24, 40), rng.random() * 6, col)
    if i % 6 == 3:  # грозди
        for g in range(10):
            gx = x + 30 + (g % 3) * 16; gy = y + 30 + (g // 3) * 15
            d.ellipse([gx - 9, gy - 9, gx + 9, gy + 9], fill=rgb('#5B2A6E'), outline=rgb('#3B1A48'))
# зелень, свисающая со стены
for x in range(0, W, 40):
    if rng.random() < 0.45:
        for k in range(rng.randint(2, 5)):
            leaf(d, x + rng.randint(-20, 20), WALL_TOP - 30 + rng.randint(0, 70), rng.randint(16, 28), rng.random() * 6,
                 mix(rgb('#4F7F35'), rgb('#8DB850'), rng.random()))

# ---------- земля: песок (правило ground.outdoor_allowed) ----------
SAND_FAR, SAND_NEAR = rgb('#D9B987'), rgb('#ECCF9C')
floor = grad_img(W, H, [(0, SAND_FAR), (0.74, SAND_FAR), (1, SAND_NEAR)])
fm = new_mask(); ImageDraw.Draw(fm).rectangle([0, FLOOR_Y, W, H], fill=255)
canvas.paste(floor, (0, 0), fm)
textured(canvas, fm, 140, 9, 0.10, 5)
textured(canvas, fm, 6, 19, 0.07, 2)   # мелкое зерно песка
# песчаный нанос у основания стены
drift = grad_img(W, H, [(0, (0, 0, 0)), (FLOOR_Y / H - 0.012, (0, 0, 0)), (FLOOR_Y / H, (255, 255, 255)), (1, (255, 255, 255))]).convert('L')
paste_fill(canvas, drift.point(lambda v: int(v * 0.6)), SAND_FAR)
# неровная кромка наноса
dm_ = new_mask(); dd_ = ImageDraw.Draw(dm_)
pts_ = [(0, FLOOR_Y + 10)]
for x in range(0, W + 60, 60):
    pts_.append((x, FLOOR_Y - 18 - 22 * math.sin(x / 310) - rng.random() * 10))
pts_ += [(W, FLOOR_Y + 10)]
dd_.polygon(pts_, fill=255)
paste_fill(canvas, dm_.filter(ImageFilter.GaussianBlur(6)), SAND_FAR)
# рябь от ветра
rip_d = new_mask(); rip_l = new_mask(); rd_ = ImageDraw.Draw(rip_d); rl_ = ImageDraw.Draw(rip_l)
y = FLOOR_Y + 40
while y < H:
    k = (y - FLOOR_Y) / (H - FLOOR_Y)
    amp = 6 + 10 * k; ph = rng.random() * 6
    line = [(x, y + amp * math.sin(x / (160 + 120 * k) + ph) + 4 * math.sin(x / 47 + ph)) for x in range(-20, W + 40, 20)]
    rd_.line(line, fill=255, width=int(2 + 3 * k))
    rl_.line([(x, yy_ - 3 - 2 * k) for x, yy_ in line], fill=255, width=int(2 + 2 * k))
    y += int(30 + 70 * k + rng.random() * 25)
paste_fill(canvas, rip_d.filter(ImageFilter.GaussianBlur(2)), shade(SAND_FAR, 0.80), 0.35)
paste_fill(canvas, rip_l.filter(ImageFilter.GaussianBlur(2)), (255, 240, 205), 0.30)
d = ImageDraw.Draw(canvas)
# камешки (ближе — крупнее)
for _ in range(170):
    y = FLOOR_Y + 20 + (rng.random() ** 0.7) * (H - FLOOR_Y - 20)
    k = (y - FLOOR_Y) / (H - FLOOR_Y)
    x = rng.randint(0, W); r_ = (3 + rng.random() * 7) * (0.6 + k * 1.2)
    c = mix(rgb('#9C8A74'), rgb('#C9B08C'), rng.random())
    d.ellipse([x - r_ * 1.3, y + r_ * 0.4, x + r_ * 1.5, y + r_ * 0.9], fill=shade(SAND_FAR, 0.78))  # тень камешка
    d.ellipse([x - r_ * 1.3, y - r_ * 0.8, x + r_ * 1.3, y + r_ * 0.6], fill=c)
    d.ellipse([x - r_ * 0.7, y - r_ * 0.6, x - r_ * 0.1, y - r_ * 0.2], fill=shade(c, 1.25))
# следы на песке: от двери к колодцу
fp = new_mask(); fpd = ImageDraw.Draw(fp)
for i in range(11):
    t = i / 10
    x = W * 0.60 - t * W * 0.18; y = FLOOR_Y + 70 + t * (H * 0.18)
    s_ = 1 if i % 2 else -1
    sc = 1 + t * 0.6
    fpd.ellipse([x - 16 * sc, y + s_ * 14 * sc - 9 * sc, x + 16 * sc, y + s_ * 14 * sc + 9 * sc], fill=255)
paste_fill(canvas, fp.filter(ImageFilter.GaussianBlur(3)), shade(SAND_FAR, 0.80), 0.45)
d = ImageDraw.Draw(canvas)
# сухая трава у стены
for _ in range(26):
    x = rng.randint(0, W); y = FLOOR_Y + rng.randint(-6, 30)
    for k in range(rng.randint(5, 11)):
        a_ = -math.pi / 2 + (rng.random() - 0.5) * 1.3; L_ = rng.randint(22, 60)
        d.line([(x, y), (x + math.cos(a_) * L_, y + math.sin(a_) * L_)], fill=mix(rgb('#A89B5C'), rgb('#C8B878'), rng.random()), width=3)
# мягкая контактная тень стены
cm = new_mask(); ImageDraw.Draw(cm).rectangle([0, FLOOR_Y - 20, W, FLOOR_Y + 10], fill=255)
soft_shadow(canvas, cm, 16, 0.18)
d = ImageDraw.Draw(canvas)

# ---------- пальма ----------
PX, PY = int(W * 0.10), int(H * 0.93)
trunk = bezier((PX, PY), (PX + 40, H * 0.70), (PX - 30, H * 0.45), (PX + 90, H * 0.20), 40)
# тень пальмы на пол/стену
psh = new_mask(); ImageDraw.Draw(psh).polygon([(PX - 30, PY), (PX + 40, PY), (PX + 900, FLOOR_Y + 40), (PX + 820, FLOOR_Y + 10)], fill=255)
soft_shadow(canvas, psh, 30, 0.22)
d = ImageDraw.Draw(canvas)
for i in range(len(trunk) - 1):
    (x0, y0), (x1, y1) = trunk[i], trunk[i + 1]
    wdt = 70 - i * 0.9
    c = rgb('#8C6239') if i % 2 else rgb('#7A5230')
    poly(d, [(x0 - wdt / 2, y0), (x0 + wdt / 2, y0), (x1 + wdt / 2 + 6, y1), (x1 - wdt / 2 - 6, y1)], fill=c, outline=shade(c, 0.7))
    d.line([(x1 - wdt / 2 - 6, y1), (x1 + wdt / 2 + 6, y1)], fill=shade(c, 0.6), width=3)
    d.line([(x0 + wdt / 4, y0), (x1 + wdt / 4, y1)], fill=shade(c, 1.15), width=4)  # освещённая сторона
top = trunk[-1]
# гроздь фиников
for g in range(26):
    gx = top[0] + 30 + rng.randint(-40, 50); gy = top[1] + 60 + rng.randint(0, 70)
    d.ellipse([gx - 11, gy - 14, gx + 11, gy + 14], fill=mix(rgb('#C46A1E'), rgb('#8E3B12'), rng.random()), outline=OUTLINE)
# листья
for k in range(14):
    ang = -math.pi + k * (2 * math.pi / 14) + rng.random() * 0.2
    length = 520 + rng.random() * 220
    ex = top[0] + math.cos(ang) * length; ey = top[1] + math.sin(ang) * length * 0.45 + length * 0.35
    c1 = (top[0] + math.cos(ang) * length * 0.4, top[1] + math.sin(ang) * length * 0.4 - 120)
    c2 = (top[0] + math.cos(ang) * length * 0.8, top[1] + math.sin(ang) * length * 0.5 - 30)
    spine = bezier(top, c1, c2, (ex, ey), 30)
    base_c = mix(rgb('#3F6E2F'), rgb('#7FAE45'), rng.random())
    for j in range(2, len(spine) - 1):
        x, y = spine[j]; nx, ny = spine[j + 1]
        dx, dy = nx - x, ny - y; L = math.hypot(dx, dy) or 1
        px_, py_ = -dy / L, dx / L
        ll = 95 * math.sin(math.pi * j / len(spine)) + 18
        for s_ in (-1, 1):
            tip = (x + px_ * ll * s_ + dx * 1.5, y + py_ * ll * s_ + abs(py_) * 20 + 30)
            d.polygon(thick_path(bezier((x, y), (x + px_ * ll * 0.5 * s_, y + py_ * ll * 0.5 * s_), tip, tip, 6), 14, 2), fill=shade(base_c, 0.85 + 0.25 * (s_ > 0)))
    d.line(spine, fill=shade(base_c, 0.6), width=8)

# ---------- глиняные кувшины ----------
def jar(cx, base, h, col):
    w = h * 0.62
    pts = []
    for i in range(31):
        t = i / 30
        r = w / 2 * (0.55 + 0.55 * math.sin(math.pi * (0.15 + 0.75 * t)))
        pts.append((cx - r, base - h * t))
    pts += [(2 * cx - x_, y_) for x_, y_ in pts[::-1]]
    sm = new_mask(); ImageDraw.Draw(sm).ellipse([cx - w * 0.5, base - 18, cx + w * 1.3, base + 22], fill=255)
    soft_shadow(canvas, sm, 14, 0.35)
    dd = ImageDraw.Draw(canvas)
    poly(dd, pts, fill=col, outline=OUTLINE, width=LW)
    dd.ellipse([cx - w * 0.22, base - h - 14, cx + w * 0.22, base - h + 12], fill=shade(col, 0.6), outline=OUTLINE, width=3)
    dd.line([(cx - w * 0.30, base - h * 0.75), (cx - w * 0.36, base - h * 0.35)], fill=shade(col, 1.3), width=10)  # блик
    dd.line([(cx - w * 0.42, base - h * 0.55), (cx + w * 0.42, base - h * 0.55)], fill=shade(col, 0.8), width=4)  # поясок
    for k in range(7):
        a = -0.35 + k * 0.12
        dd.ellipse([cx + math.sin(a) * w * 0.42 - 5, base - h * 0.47 - 5, cx + math.sin(a) * w * 0.42 + 5, base - h * 0.47 + 5], fill=shade(col, 0.75))

jar(int(W * 0.79), FLOOR_Y + 60, 230, rgb('#B9663A'))
jar(int(W * 0.835), FLOOR_Y + 70, 170, rgb('#A9552F'))
jar(int(W * 0.21), FLOOR_Y + 80, 190, rgb('#C07443'))
d = ImageDraw.Draw(canvas)

# ---------- колодец ----------
WX, WBASE = int(W * 0.40), int(H * 0.90)
WW, WH_ = 520, 300
# тень колодца
wsh = new_mask(); ImageDraw.Draw(wsh).ellipse([WX - WW * 0.4, WBASE - 30, WX + WW * 1.1, WBASE + 60], fill=255)
soft_shadow(canvas, wsh, 24, 0.4)
d = ImageDraw.Draw(canvas)
# стойки и перекладина (за колодцем — задняя часть)
for s_ in (-1, 1):
    x = WX + s_ * (WW / 2 - 30)
    d.rectangle([x - 20, WBASE - WH_ - 380, x + 20, WBASE - WH_ + 20], fill=WOOD, outline=OUTLINE, width=LW)
    d.line([(x - 8, WBASE - WH_ - 370), (x - 8, WBASE - WH_)], fill=shade(WOOD, 1.25), width=5)
d.rectangle([WX - WW / 2 + 20, WBASE - WH_ - 400, WX + WW / 2 - 20, WBASE - WH_ - 360], fill=WOOD, outline=OUTLINE, width=LW)
# ворот (вал) с верёвкой
d.rectangle([WX - 150, WBASE - WH_ - 330, WX + 150, WBASE - WH_ - 290], fill=shade(WOOD, 1.1), outline=OUTLINE, width=LW)
for k in range(-130, 140, 14):
    d.line([(WX + k, WBASE - WH_ - 330), (WX + k + 10, WBASE - WH_ - 290)], fill=rgb('#C9A76B'), width=5)
d.line([(WX - 20, WBASE - WH_ - 380), (WX - 20, WBASE - WH_ - 330)], fill=OUTLINE, width=4)
# цилиндр колодца
rim_h = 70
body = [(WX - WW / 2, WBASE - WH_), (WX + WW / 2, WBASE - WH_), (WX + WW / 2, WBASE), (WX - WW / 2, WBASE)]
bm = new_mask(); bd = ImageDraw.Draw(bm)
bd.rectangle([WX - WW / 2, WBASE - WH_, WX + WW / 2, WBASE], fill=255)
bd.ellipse([WX - WW / 2, WBASE - 40, WX + WW / 2, WBASE + 40], fill=255)
cyl = grad_img(W, H, [(0, shade(STONE, 0.75)), ((WX - WW / 2) / W, shade(STONE, 1.15)), ((WX) / W, shade(STONE, 1.0)), ((WX + WW / 2) / W, shade(STONE, 0.62)), (1, shade(STONE, 0.6))], vertical=False)
textured(cyl, bm, 20, 33, 0.16, 3)
canvas.paste(cyl, (0, 0), bm)
d = ImageDraw.Draw(canvas)
# камни кладки (по цилиндру — дуги)
for r_i, yb in enumerate(range(int(WBASE - WH_ + 30), int(WBASE), 56)):
    d.arc([WX - WW / 2, yb - 30, WX + WW / 2, yb + 30], 0, 180, fill=shade(STONE, 0.55), width=4)
    off = (r_i % 2) * 0.5
    for k in range(6):
        a = math.pi * (k + off) / 6
        xx_ = WX - math.cos(a) * WW / 2
        d.line([(xx_, yb + math.sin(a) * 30), (xx_, yb + 56 + math.sin(a) * 30)], fill=shade(STONE, 0.55), width=4)
d.line([(WX - WW / 2, WBASE - WH_), (WX - WW / 2, WBASE)], fill=OUTLINE, width=LW)
d.line([(WX + WW / 2, WBASE - WH_), (WX + WW / 2, WBASE)], fill=OUTLINE, width=LW)
d.arc([WX - WW / 2, WBASE - 40, WX + WW / 2, WBASE + 40], 0, 180, fill=OUTLINE, width=LW)
# верхний каменный обод
d.ellipse([WX - WW / 2 - 24, WBASE - WH_ - rim_h / 2 - 10, WX + WW / 2 + 24, WBASE - WH_ + rim_h / 2 + 10], fill=shade(STONE, 1.12), outline=OUTLINE, width=LW)
d.ellipse([WX - WW / 2 + 16, WBASE - WH_ - rim_h / 2 + 8, WX + WW / 2 - 16, WBASE - WH_ + rim_h / 2 - 8], fill=rgb('#1E1A22'), outline=shade(STONE, 0.7), width=4)
d.arc([WX - WW / 2 + 40, WBASE - WH_ - 10, WX + WW / 2 - 40, WBASE - WH_ + 26], 200, 340, fill=rgb('#3E5C70'), width=4)  # блеск воды в глубине
# верёвка из колодца к ведру
ROPE = rgb('#C9A76B')

# ---------- персонажи ----------
SKIN = [rgb('#E3B58C'), rgb('#D9A577'), rgb('#C98F63')]

def person(cx, feet_y, height, robe, skin, head='kufi', head_col=(245, 242, 235), facing=1,
           arms=((40, 30), (40, 30)), child=False, dots_dy=0.0, sash=None):
    """Безликий персонаж: голова без черт, только две точки. arms — углы (плечо, локоть) в градусах от вертикали."""
    dd = ImageDraw.Draw(canvas)
    head_r = height * (0.105 if child else 0.085)
    neck_y = feet_y - height + head_r * 2.05
    sh_w = height * (0.20 if child else 0.23)
    hem_w = height * (0.27 if child else 0.31)
    hem_y = feet_y - height * 0.035
    # тень под ногами
    sm = new_mask(); ImageDraw.Draw(sm).ellipse([cx - hem_w * 0.55, feet_y - 14, cx + hem_w * 0.9, feet_y + 18], fill=255)
    soft_shadow(canvas, sm, 10, 0.45)
    dd = ImageDraw.Draw(canvas)
    # сандалии
    for s_ in (-1, 1):
        dd.ellipse([cx + s_ * hem_w * 0.18 - 26 + facing * 8, feet_y - 16, cx + s_ * hem_w * 0.18 + 26 + facing * 8, feet_y + 6], fill=rgb('#5A3A24'), outline=OUTLINE, width=3)
    # заднее плечо/рука
    def arm(side, shoulder_deg, elbow_deg, front):
        sx = cx + side * sh_w * 0.42; sy = neck_y + height * 0.05
        up = height * 0.17; lo = height * 0.16
        a1 = math.radians(shoulder_deg) * facing
        ex = sx + math.sin(a1) * up; ey = sy + math.cos(a1) * up
        a2 = math.radians(elbow_deg) * facing
        hx = ex + math.sin(a2) * lo; hy = ey + math.cos(a2) * lo
        sleeve = shade(robe, 1.0 if front else 0.82)
        dd.line([(sx, sy), (ex, ey), (hx, hy)], fill=OUTLINE, width=int(height * 0.075) + 2 * LW, joint='curve')
        dd.line([(sx, sy), (ex, ey), (hx, hy)], fill=sleeve, width=int(height * 0.075), joint='curve')
        dd.ellipse([sx - height * 0.0375, sy - height * 0.0375, sx + height * 0.0375, sy + height * 0.0375], fill=sleeve)
        hr = height * 0.032
        dd.ellipse([hx - hr, hy - hr, hx + hr, hy + hr], fill=skin, outline=OUTLINE, width=3)
        return (hx, hy)
    back_side = -facing
    hands = {}
    hands['back'] = arm(back_side, *arms[1], front=False)
    dd = ImageDraw.Draw(canvas)
    # тело-одеяние: трапеция со скруглением
    body_pts = [(cx - sh_w / 2, neck_y + 10), (cx + sh_w / 2, neck_y + 10), (cx + hem_w / 2, hem_y), (cx - hem_w / 2, hem_y)]
    bm2 = new_mask(); ImageDraw.Draw(bm2).polygon([(int(x), int(y)) for x, y in body_pts], fill=255)
    ImageDraw.Draw(bm2).ellipse([cx - sh_w / 2, neck_y - 10, cx + sh_w / 2, neck_y + 60], fill=255)
    rg = grad_img(W, H, [(0, shade(robe, 1.18)), (max(0.0, (cx - hem_w / 2) / W), shade(robe, 1.18)), (min(1.0, (cx + hem_w / 2) / W), shade(robe, 0.78)), (1, shade(robe, 0.78))], vertical=False)
    textured(rg, bm2, 10, int(cx) % 97, 0.05, 2)
    canvas.paste(rg, (0, 0), bm2)
    dd = ImageDraw.Draw(canvas)
    poly(dd, body_pts, outline=OUTLINE, width=LW)
    # складки
    for k in (-0.22, 0.05, 0.28):
        x0 = cx + sh_w * k * 0.8; x1 = cx + hem_w * k * 1.05
        dd.line([(x0, neck_y + height * 0.25), (x1, hem_y - 6)], fill=shade(robe, 0.74), width=4)
    dd.line([(cx - hem_w / 2 + 4, hem_y - 10), (cx + hem_w / 2 - 4, hem_y - 10)], fill=shade(robe, 0.8), width=3)
    if sash:
        sy_ = neck_y + height * 0.33
        dd.rectangle([cx - sh_w * 0.62, sy_, cx + sh_w * 0.62, sy_ + height * 0.035], fill=sash, outline=OUTLINE, width=3)
    # голова
    hy = feet_y - height + head_r
    dd.rectangle([cx - head_r * 0.35, hy + head_r * 0.6, cx + head_r * 0.35, neck_y + 16], fill=shade(skin, 0.85))
    hm = new_mask(); ImageDraw.Draw(hm).ellipse([cx - head_r, hy - head_r, cx + head_r, hy + head_r], fill=255)
    hg = grad_img(W, H, [(0, shade(skin, 1.12)), (max(0.0, (cx - head_r) / W), shade(skin, 1.12)), (min(1.0, (cx + head_r) / W), shade(skin, 0.82)), (1, shade(skin, 0.82))], vertical=False)
    canvas.paste(hg, (0, 0), hm)
    dd = ImageDraw.Draw(canvas)
    dd.ellipse([cx - head_r, hy - head_r, cx + head_r, hy + head_r], outline=OUTLINE, width=LW)
    # головной убор
    if head == 'kufi':
        dd.chord([cx - head_r * 0.98, hy - head_r * 1.08, cx + head_r * 0.98, hy + head_r * 0.25], 180, 360, fill=head_col, outline=OUTLINE, width=3)
        for k in range(-3, 4):
            dd.ellipse([cx + k * head_r * 0.22 - 3, hy - head_r * 0.45 - 3, cx + k * head_r * 0.22 + 3, hy - head_r * 0.45 + 3], fill=shade(head_col, 0.8))
    elif head == 'hijab':
        hp = [(cx - head_r * 1.25, hy + head_r * 0.2), (cx - head_r * 1.15, hy - head_r * 0.9), (cx, hy - head_r * 1.32),
              (cx + head_r * 1.15, hy - head_r * 0.9), (cx + head_r * 1.25, hy + head_r * 0.2), (cx + sh_w * 0.62, neck_y + height * 0.10),
              (cx - sh_w * 0.62, neck_y + height * 0.10)]
        poly(dd, hp, fill=head_col, outline=OUTLINE, width=LW)
        dd.ellipse([cx - head_r * 0.78 + facing * head_r * 0.12, hy - head_r * 0.72, cx + head_r * 0.78 + facing * head_r * 0.12, hy + head_r * 0.82], fill=skin, outline=shade(head_col, 0.7), width=3)
        dd.line([(cx - head_r * 0.9, hy + head_r * 1.0), (cx + head_r * 0.6, neck_y + height * 0.08)], fill=shade(head_col, 0.78), width=4)
    # две точки вместо лица (без глаз, рта, носа)
    fx = cx + facing * head_r * 0.28; fy = hy - head_r * (0.05 - dots_dy)
    dr_ = max(5, head_r * 0.075)
    for s_ in (-1, 1):
        px_ = fx + s_ * head_r * 0.27
        dd.ellipse([px_ - dr_, fy - dr_, px_ + dr_, fy + dr_], fill=rgb('#2B1E1A'))
    hands['front'] = arm(-back_side, *arms[0], front=True)
    return hands

# --- отец у колодца: наливает воду из ведра в чашу сына (правило liquids.pour) ---
FX, FFEET = int(WX + WW / 2 + 130), int(H * 0.935)
realism.check_support('Отец', FFEET, FLOOR_Y)
f_hands = person(FX, FFEET, 820, rgb('#F2EEE6'), SKIN[1], head='kufi', facing=-1,
                 arms=((70, 105), (55, 95)), sash=rgb('#8C6239'))
d = ImageDraw.Draw(canvas)
TOWARD = -1                      # льём влево, к сыну
BHW, BHH = 70, 62                # полуширина/полувысота ведра
bc = ((f_hands['front'][0] + f_hands['back'][0]) / 2 - 75, (f_hands['front'][1] + f_hands['back'][1]) / 2 + 10)
ang = math.radians(TILT) * TOWARD
def rot(px_, py_, c=bc, a_=None):
    a_ = ang if a_ is None else a_
    return (c[0] + px_ * math.cos(a_) - py_ * math.sin(a_), c[1] + px_ * math.sin(a_) + py_ * math.cos(a_))
bucket = [rot(-BHW, -BHH), rot(BHW, -BHH), rot(BHW * 0.8, BHH), rot(-BHW * 0.8, BHH)]
poly(d, bucket, fill=rgb('#6F4A2E'), outline=OUTLINE, width=LW)
for k in (-22, 24):
    d.line([rot(-BHW * 0.97, k), rot(BHW * 0.97, k)], fill=rgb('#9A9A9A'), width=7)
d.line([rot(-BHW + 8, -BHH), rot(0, -BHH - 60), rot(BHW - 8, -BHH)], fill=rgb('#4A4A4A'), width=5, joint='curve')
# горловина ведра: видна вода, её поверхность горизонтальна
lip = realism.lip_point(bc, TILT, BHW, BHH, TOWARD)
# верёвка от ворота к дужке ведра
rope = bezier((WX - 20, WBASE - WH_ - 290), (WX + 60, WBASE - WH_ - 120), (bc[0] - 60, bc[1] - 200), rot(0, -BHH - 60), 30)
d.line(rope, fill=ROPE, width=6)

# --- сын держит чашу ПОД краем ведра; ставим его так, чтобы при наклоне 45° струя попадала в центр чаши ---
SFEET = int(H * 0.965)
realism.check_support('Сын', SFEET, FLOOR_Y)
SON_H, SON_ARMS = 540, ((55, 95), (45, 90))
def son_cup(sx):
    # та же геометрия рук, что в person(): считаем без рисования
    head_r = SON_H * 0.105; neck_y = SFEET - SON_H + head_r * 2.05; sh_w = SON_H * 0.20
    hs = []
    for side, (s1, e1) in ((-1, SON_ARMS[1]), (1, SON_ARMS[0])):
        sx_ = sx + side * sh_w * 0.42; sy_ = neck_y + SON_H * 0.05
        a1 = math.radians(s1); ex = sx_ + math.sin(a1) * SON_H * 0.17; ey = sy_ + math.cos(a1) * SON_H * 0.17
        a2 = math.radians(e1); hs.append((ex + math.sin(a2) * SON_H * 0.16, ey + math.cos(a2) * SON_H * 0.16))
    return ((hs[0][0] + hs[1][0]) / 2 + 20, (hs[0][1] + hs[1][1]) / 2 - 18)
REF_TILT = 45.0
ref_lip = realism.lip_point(bc, REF_TILT, BHW, BHH, TOWARD)
probe = son_cup(0)
cup_mouth_y = probe[1] - 30
ref = realism.physical_pour(ref_lip, cup_mouth_y, REF_TILT, TOWARD)
SX = int(ref[2] - probe[0])
s_hands = person(SX, SFEET, SON_H, rgb('#7FA7C9'), SKIN[0], head='kufi', head_col=(250, 250, 248), facing=1,
                 arms=SON_ARMS, child=True, dots_dy=-0.12)
d = ImageDraw.Draw(canvas)
cupx, cupy = son_cup(SX)
CUP_HW = 46
cup_poly = [(cupx - CUP_HW, cupy - 30), (cupx + CUP_HW, cupy - 30), (cupx + 30, cupy + 26), (cupx - 30, cupy + 26)]
poly(d, cup_poly, fill=rgb('#B5562F'), outline=OUTLINE, width=LW)
d.ellipse([cupx - CUP_HW, cupy - 40, cupx + CUP_HW, cupy - 20], fill=rgb('#3B2A22'), outline=OUTLINE, width=3)
# уровень воды в чаше растёт по мере наливания
if FILL > 0:
    wr = CUP_HW * (0.62 + 0.36 * FILL)
    d.ellipse([cupx - wr, cupy - 30 - 8 * FILL - 7, cupx + wr, cupy - 30 - 8 * FILL + 7], fill=rgb('#6FA6C6'))
# струя: парабола от нижней точки края ведра до горлышка чаши
res = realism.physical_pour(lip, cup_mouth_y, TILT, TOWARD)
if res:
    pts_s, speeds, land_x = res
    realism.check_lands_inside((land_x, cup_mouth_y), (cupx, cup_mouth_y), CUP_HW)
    w0 = 10 + 0.35 * (TILT - 25)                # чем сильнее наклон, тем толще струя
    widths = [w0 * math.sqrt(speeds[0] / v) for v in speeds]   # сужается при падении
    left, right = [], []
    for i, (x, y) in enumerate(pts_s):
        a_ = pts_s[max(0, i - 1)]; b_ = pts_s[min(len(pts_s) - 1, i + 1)]
        dx, dy = b_[0] - a_[0], b_[1] - a_[1]; L = math.hypot(dx, dy) or 1
        nx, ny = -dy / L, dx / L; w_ = widths[i] / 2
        left.append((x + nx * w_, y + ny * w_)); right.append((x - nx * w_, y - ny * w_))
    sm = new_mask(); ImageDraw.Draw(sm).polygon([(int(x), int(y)) for x, y in left + right[::-1]], fill=255)
    paste_fill(canvas, sm, rgb('#86BEDC'), 0.9)
    d = ImageDraw.Draw(canvas)
    d.line(pts_s[:-2], fill=(235, 248, 255), width=3)
    # всплеск и круги в чаше — только в месте падения
    for r_ in (14, 24):
        d.ellipse([land_x - r_, cup_mouth_y - 4 - r_ * 0.25, land_x + r_, cup_mouth_y - 4 + r_ * 0.25], outline=(225, 242, 252), width=2)
    for k in range(5):
        a_ = math.pi * (0.15 + 0.7 * k / 4)
        sx_, sy_ = land_x + math.cos(a_) * 22, cup_mouth_y - 8 - math.sin(a_) * 18
        d.ellipse([sx_ - 4, sy_ - 4, sx_ + 4, sy_ + 4], fill=(215, 238, 250))
# передний край чаши поверх конца струи
d.arc([cupx - CUP_HW, cupy - 40, cupx + CUP_HW, cupy - 20], 0, 180, fill=OUTLINE, width=4)

# --- дочь у двери: несёт корзинку с финиками ---
DX_, DFEET = int(DOOR_CX - 60), int(FLOOR_Y + 70)
realism.check_support('Дочь', DFEET, FLOOR_Y)
dh = person(DX_, DFEET, 470, rgb('#C77B8E'), SKIN[0], head='hijab', head_col=rgb('#F1E3C6'), facing=-1,
            arms=((20, 75), (8, 12)), child=True, dots_dy=-0.05)
d = ImageDraw.Draw(canvas)
kx, ky = dh['front']
d.arc([kx - 50, ky - 80, kx + 50, ky + 10], 180, 360, fill=rgb('#8C6239'), width=7)
poly(d, [(kx - 56, ky - 30), (kx + 56, ky - 30), (kx + 42, ky + 34), (kx - 42, ky + 34)], fill=rgb('#C9A15A'), outline=OUTLINE, width=4)
for k in range(-2, 3):
    d.line([(kx + k * 20, ky - 30), (kx + k * 15, ky + 34)], fill=rgb('#9C7A3C'), width=3)
for k in range(7):
    d.ellipse([kx - 44 + k * 13, ky - 46 + (k % 2) * 6, kx - 24 + k * 13, ky - 22 + (k % 2) * 6], fill=rgb('#8E3B12'), outline=OUTLINE)

# --- кошка у кувшинов (тоже без мордочки: только точки) ---
CX, CY = int(W * 0.745), int(FLOOR_Y + 110)
cs = new_mask(); ImageDraw.Draw(cs).ellipse([CX - 90, CY - 8, CX + 120, CY + 22], fill=255)
soft_shadow(canvas, cs, 10, 0.4)
d = ImageDraw.Draw(canvas)
cat = rgb('#D98E3F')
d.ellipse([CX - 80, CY - 110, CX + 70, CY + 8], fill=cat, outline=OUTLINE, width=LW)
d.line(bezier((CX + 60, CY - 10), (CX + 150, CY - 10), (CX + 150, CY - 100), (CX + 110, CY - 120), 20), fill=OUTLINE, width=22)
d.line(bezier((CX + 60, CY - 10), (CX + 150, CY - 10), (CX + 150, CY - 100), (CX + 110, CY - 120), 20), fill=cat, width=14)
d.ellipse([CX - 110, CY - 190, CX - 10, CY - 92], fill=cat, outline=OUTLINE, width=LW)
for s_ in (-1, 1):
    ex_ = CX - 60 + s_ * 30
    poly(d, [(ex_ - 18, CY - 172), (ex_ + 18, CY - 172), (ex_ + s_ * 8, CY - 215)], fill=cat, outline=OUTLINE, width=3)
for k in range(3):
    d.line([(CX - 30 + k * 20, CY - 100), (CX - 20 + k * 20, CY - 40)], fill=shade(cat, 0.8), width=6)
for s_ in (-1, 1):
    d.ellipse([CX - 72 + s_ * 16 - 5, CY - 146 - 5, CX - 72 + s_ * 16 + 5, CY - 146 + 5], fill=rgb('#2B1E1A'))

# ---------- птицы на стене ----------
for bx_ in (int(W * 0.30), int(W * 0.335), int(W * 0.95)):
    byy = WALL_TOP - 30
    d.ellipse([bx_ - 26, byy - 34, bx_ + 26, byy], fill=rgb('#6B6F78'), outline=OUTLINE, width=3)
    d.ellipse([bx_ + 8, byy - 52, bx_ + 36, byy - 24], fill=rgb('#6B6F78'), outline=OUTLINE, width=3)
    poly(d, [(bx_ + 34, byy - 40), (bx_ + 48, byy - 36), (bx_ + 34, byy - 32)], fill=rgb('#E0A83A'))
    d.ellipse([bx_ + 24, byy - 44, bx_ + 30, byy - 38], fill=rgb('#1E1A1A'))
    poly(d, [(bx_ - 26, byy - 20), (bx_ - 48, byy - 6), (bx_ - 24, byy - 8)], fill=rgb('#555960'))

# ---------- свет: лучи и пыль ----------
rays = Image.new('L', (W, H), 0); rd = ImageDraw.Draw(rays)
for k in range(6):
    x0 = W * (0.05 + k * 0.09)
    rd.polygon([(x0, -50), (x0 + 120, -50), (x0 + 1500, H), (x0 + 1150, H)], fill=60 + k * 8)
rays = rays.filter(ImageFilter.GaussianBlur(60))
paste_fill(canvas, rays, (255, 236, 196), 0.35)
d = ImageDraw.Draw(canvas)
dust = Image.new('L', (W, H), 0); dsd = ImageDraw.Draw(dust)
for _ in range(260):
    x = rng.randint(0, W); y = rng.randint(0, H)
    r_ = rng.random() * 4 + 1.5
    dsd.ellipse([x - r_, y - r_, x + r_, y + r_], fill=rng.randint(90, 200))
dust = dust.filter(ImageFilter.GaussianBlur(1.5))
paste_fill(canvas, dust, (255, 244, 220), 0.8)

# ---------- общий цвет + виньетка ----------
arr = np.asarray(canvas, float)
vig = np.hypot((xx - W / 2) / (W / 2), (yy - H / 2) / (H / 2))
v = np.clip(1 - (vig - 0.75) * 0.45, 0.72, 1)
arr = arr * v[..., None]
arr = arr * np.array([1.03, 1.0, 0.95])  # тёплый вечер
canvas = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))

# ---------- уменьшение до 1080p ----------
out = canvas.resize((OUT_W, OUT_H), Image.LANCZOS)

# ---------- строка арабского текста (мелко, полупрозрачно) ----------
ov = Image.new('RGBA', out.size, (0, 0, 0, 0)); od = ImageDraw.Draw(ov)
font_ar = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 26, layout_engine=ImageFont.Layout.RAQM)
font_src = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 18)
txt = 'إنما الأعمال بالنيات'
tb = od.textbbox((0, 0), txt, font=font_ar, direction='rtl')
tw = tb[2] - tb[0]
ty = OUT_H - 70
od.rounded_rectangle([OUT_W / 2 - tw / 2 - 22, ty - 10, OUT_W / 2 + tw / 2 + 22, ty + 58], 14, fill=(20, 14, 10, 90))
od.text((OUT_W / 2 - tw / 2, ty - 2), txt, font=font_ar, direction='rtl', fill=(255, 250, 240, 200))
src = 'аль-Бухари, № 1'
sb = od.textbbox((0, 0), src, font=font_src)
od.text((OUT_W / 2 - (sb[2] - sb[0]) / 2, ty + 32), src, font=font_src, fill=(255, 250, 240, 160))
out = Image.alpha_composite(out.convert('RGBA'), ov).convert('RGB')

out_path = sys.argv[1] if len(sys.argv) > 1 else 'style_frame.png'
out.save(out_path)
print('saved', out_path)
