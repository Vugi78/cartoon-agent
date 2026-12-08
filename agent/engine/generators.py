"""Генераторы предметов и «живого фона». У каждого — seed и настройки: каждый раз новый вариант."""
import math
import random
from PIL import ImageDraw
from .paint import OUTLINE, shade, mix, rgb, bezier, thick_path, ip, patch_blend, ellipse_pts


def palm(d, base, H, t=0.0, seed=1, height=0.73, fronds=14, wind=1.0):
    """Финиковая пальма с качающимися листьями (вторичное движение)."""
    r = random.Random(seed)
    PX, PY = base
    top_y = PY - height * H
    trunk = bezier((PX, PY), (PX + 40, PY - height * H * 0.32), (PX - 30, PY - height * H * 0.66), (PX + 90 + 12 * math.sin(t * 0.9) * wind, top_y), 40)
    for i in range(len(trunk) - 1):
        (x0, y0), (x1, y1) = trunk[i], trunk[i + 1]
        w = 70 - i * 0.9
        c = rgb('#8C6239') if i % 2 else rgb('#7A5230')
        d.polygon(ip([(x0 - w / 2, y0), (x0 + w / 2, y0), (x1 + w / 2 + 6, y1), (x1 - w / 2 - 6, y1)]), fill=c, outline=shade(c, 0.7))
        d.line(ip([(x1 - w / 2 - 6, y1), (x1 + w / 2 + 6, y1)]), fill=shade(c, 0.6), width=3)
        d.line(ip([(x0 - w / 4, y0), (x1 - w / 4, y1)]), fill=shade(c, 1.15), width=4)
    top = trunk[-1]
    for g in range(26):
        gx = top[0] + 30 + r.randint(-40, 50); gy = top[1] + 60 + r.randint(0, 70)
        d.ellipse([gx - 11, gy - 14, gx + 11, gy + 14], fill=mix(rgb('#C46A1E'), rgb('#8E3B12'), r.random()), outline=OUTLINE)
    for k in range(fronds):
        ang = -math.pi + k * (2 * math.pi / fronds) + r.random() * 0.2
        ang += 0.05 * math.sin(t * 1.6 + k * 0.7) * wind
        length = 520 + r.random() * 220
        droop = 18 * math.sin(t * 2.1 + k) * wind
        ex = top[0] + math.cos(ang) * length; ey = top[1] + math.sin(ang) * length * 0.45 + length * 0.35 + droop
        c1 = (top[0] + math.cos(ang) * length * 0.4, top[1] + math.sin(ang) * length * 0.4 - 120)
        c2 = (top[0] + math.cos(ang) * length * 0.8, top[1] + math.sin(ang) * length * 0.5 - 30 + droop * 0.5)
        spine = bezier(top, c1, c2, (ex, ey), 30)
        base_c = mix(rgb('#3F6E2F'), rgb('#7FAE45'), r.random())
        for j in range(2, len(spine) - 1):
            x, y = spine[j]; nx, ny = spine[j + 1]
            dx, dy = nx - x, ny - y; L = math.hypot(dx, dy) or 1
            px, py = -dy / L, dx / L
            ll = 95 * math.sin(math.pi * j / len(spine)) + 18
            for s in (-1, 1):
                tip = (x + px * ll * s + dx * 1.5, y + py * ll * s + abs(py) * 20 + 30)
                d.polygon(ip(thick_path(bezier((x, y), (x + px * ll * 0.5 * s, y + py * ll * 0.5 * s), tip, tip, 6), [14, 12, 9, 6, 4, 2, 1])),
                          fill=shade(base_c, 0.85 + 0.25 * (s > 0)))
        d.line(ip(spine), fill=shade(base_c, 0.6), width=8)


def bird(d, x, y, t, scale=1.0, col=(70, 60, 64)):
    """Летящая птица: взмахи крыльев."""
    f = math.sin(t * 14) * 0.9
    s = 26 * scale
    d.line(ip([(x - s, y - s * 0.5 * f), (x - s * 0.4, y - s * 0.1), (x, y)]), fill=col, width=int(5 * scale))
    d.line(ip([(x + s, y - s * 0.5 * f), (x + s * 0.4, y - s * 0.1), (x, y)]), fill=col, width=int(5 * scale))
    d.ellipse([x - 5 * scale, y - 4 * scale, x + 6 * scale, y + 5 * scale], fill=col)


def smoke(canvas, x, base_y, t, seed=3, puffs=9):
    """Дым над очагом: клубы поднимаются, растут и тают."""
    r = random.Random(seed)
    for i in range(puffs):
        life = ((t * 0.18 + i / puffs) % 1.0)
        y = base_y - life * 520
        xx = x + math.sin(life * 5 + i) * 40 + life * 120
        rad = 30 + life * 110
        a = 0.35 * (1 - life) * min(1.0, life * 6)
        patch_blend(canvas, ellipse_pts(xx, y, rad, rad * 0.8), (236, 228, 220), a, blur=18)


def dust(d, t, W, H, n=140, seed=5):
    """Пылинки в лучах света: медленно плывут."""
    r = random.Random(seed)
    for i in range(n):
        x0, y0, sp = r.random() * W, r.random() * H, 8 + r.random() * 20
        x = (x0 + t * sp) % W; y = (y0 + math.sin(t * 0.6 + i) * 20 - t * sp * 0.3) % H
        rr = 0.8 + r.random() * 1.8
        a = int(140 + 100 * math.sin(t * 2 + i))
        d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=(255, 244, 222))
