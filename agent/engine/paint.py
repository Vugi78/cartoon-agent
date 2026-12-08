"""Базовые инструменты рисования: цвета, кривые, «чернильный» контур, мягкие тени в локальном окне."""
import math
from PIL import Image, ImageDraw, ImageFilter

OUTLINE = (58, 38, 34)


def rgb(h):
    h = h.lstrip('#'); return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def shade(c, f):
    return tuple(max(0, min(255, int(v * f))) for v in c)


def bezier(p0, p1, p2, p3, n=24):
    out = []
    for i in range(n + 1):
        t = i / n; u = 1 - t
        out.append((u ** 3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t ** 3 * p3[0],
                    u ** 3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t ** 3 * p3[1]))
    return out


def thick_path(pts, widths):
    """Полигон вдоль ломаной; widths — число или список толщин по точкам."""
    n = len(pts)
    if not isinstance(widths, (list, tuple)):
        widths = [widths] * n
    left, right = [], []
    for i, (x, y) in enumerate(pts):
        a = pts[max(0, i - 1)]; b = pts[min(n - 1, i + 1)]
        dx, dy = b[0] - a[0], b[1] - a[1]; L = math.hypot(dx, dy) or 1
        nx, ny = -dy / L, dx / L; w = widths[i] / 2
        left.append((x + nx * w, y + ny * w)); right.append((x - nx * w, y - ny * w))
    return left + right[::-1]


def ip(pts):
    return [(int(round(x)), int(round(y))) for x, y in pts]


def ink_poly(draw, pts, fill, light_dir=1, w=7):
    """Контур «как от кисти»: толще на теневой стороне (сдвиг тёмной подложки в сторону тени)."""
    off = light_dir * w * 0.45
    shifted = [(x + off, y + w * 0.3) for x, y in pts]
    draw.polygon(ip(shifted), fill=OUTLINE, outline=OUTLINE, width=w)
    draw.polygon(ip(pts), fill=fill)
    draw.line(ip(pts + pts[:1]), fill=OUTLINE, width=2)


def ink_ellipse(draw, box, fill, light_dir=1, w=7):
    x0, y0, x1, y1 = box
    off = light_dir * w * 0.45
    draw.ellipse([x0 - w / 2 + off, y0 - w / 2 + w * 0.3, x1 + w / 2 + off, y1 + w / 2 + w * 0.3], fill=OUTLINE)
    draw.ellipse(box, fill=fill, outline=OUTLINE, width=2)


def ellipse_pts(cx, cy, rx, ry, ang=0.0, n=20):
    ca, sa = math.cos(ang), math.sin(ang)
    return [(cx + rx * math.cos(2 * math.pi * i / n) * ca - ry * math.sin(2 * math.pi * i / n) * sa,
             cy + rx * math.cos(2 * math.pi * i / n) * sa + ry * math.sin(2 * math.pi * i / n) * ca) for i in range(n)]


def patch_blend(canvas, pts, color, opacity, blur=0, pad=None):
    """Залить полигон полупрозрачно (и размыть) только в его окрестности — быстро."""
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    pad = pad if pad is not None else int(blur * 3 + 4)
    x0, y0 = int(min(xs)) - pad, int(min(ys)) - pad
    x1, y1 = int(max(xs)) + pad, int(max(ys)) + pad
    x0c, y0c = max(0, x0), max(0, y0); x1c, y1c = min(canvas.width, x1), min(canvas.height, y1)
    if x1c <= x0c or y1c <= y0c:
        return
    m = Image.new('L', (x1 - x0, y1 - y0), 0)
    ImageDraw.Draw(m).polygon(ip([(x - x0, y - y0) for x, y in pts]), fill=255)
    if blur:
        m = m.filter(ImageFilter.GaussianBlur(blur))
    m = m.point(lambda v: int(v * opacity)).crop((x0c - x0, y0c - y0, x1c - x0, y1c - y0))
    canvas.paste(Image.new('RGB', m.size, color), (x0c, y0c), m)


def crescent(canvas, cx, cy, r, shift, color, opacity=1.0):
    """Теневой полумесяц на круге (объём головы) — круг минус сдвинутый круг."""
    x0, y0 = int(cx - r - 2), int(cy - r - 2); size = int(2 * r + 4)
    m = Image.new('L', (size, size), 0); md = ImageDraw.Draw(m)
    md.ellipse([2, 2, 2 + 2 * r, 2 + 2 * r], fill=int(255 * opacity))
    md.ellipse([2 - shift, 2 - abs(shift) * 0.3, 2 + 2 * r - shift, 2 + 2 * r - abs(shift) * 0.3], fill=0)
    canvas.paste(Image.new('RGB', (size, size), color), (x0, y0), m)


def star4(draw, x, y, r, col):
    draw.polygon(ip([(x, y - r), (x + r * 0.25, y - r * 0.25), (x + r, y), (x + r * 0.25, y + r * 0.25),
                     (x, y + r), (x - r * 0.25, y + r * 0.25), (x - r, y), (x - r * 0.25, y - r * 0.25)]), fill=col, outline=OUTLINE)
