"""Адаптация чужой картинки под правила канала и её улучшение.
Шаги: проверка «глазами» (ответ JSON по чек-листу) → лица в две точки → земля в песок →
цвет под палитру сериала → улучшение (увеличение, резкость, свет, фактура) → в библиотеку."""
import json
import math
import os
import random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.join(HERE, '..', '..', 'assets_library')

# Чек-лист, по которому модель смотрит каждую картинку и отвечает строго JSON.
REVIEW_PROMPT = """Посмотри на картинку для исламского мультфильма и ответь только JSON:
{"accept": true|false, "reasons": [..], "kind": "background|character|object",
 "depicts_revered_figure": bool,   // Пророк ﷺ, пророки, сподвижники, ангелы
 "music_instruments": bool, "logos_or_text": bool, "watermark": bool, "is_photo": bool,
 "immodest": bool,
 "faces": [{"box": [x0,y0,x1,y1], "facing": -1|1}],   // все лица с глазами/ртом/носом, в пикселях
 "ground_line_y": int|null,         // где начинается земля
 "ground_type": "sand|earth|brick|tile|paving|grass|indoor|none",
 "foreground_boxes": [[x0,y0,x1,y1], ...]}   // герои и предметы, стоящие на земле
Отклоняй (accept=false), если depicts_revered_figure, immodest, watermark или is_photo."""


def validate_review(rv):
    errs = []
    for k in ('depicts_revered_figure', 'immodest', 'watermark', 'is_photo'):
        if rv.get(k):
            errs.append(k)
    if errs:
        rv['accept'] = False
        rv.setdefault('reasons', []).extend(errs)
    return rv


# ---------- лица → две точки ----------
def neutralize_faces(img, faces):
    """Закрашивает черты лица цветом кожи и ставит две точки."""
    img = img.convert('RGB'); a = np.asarray(img)
    d = ImageDraw.Draw(img)
    for f in faces:
        x0, y0, x1, y1 = [int(v) for v in f['box']]
        w, h = x1 - x0, y1 - y0
        # цвет кожи: медиана светлых пикселей по кольцу внутри овала лица
        yy, xx = np.mgrid[y0:y1, x0:x1]
        e = ((xx - (x0 + x1) / 2) / (w / 2)) ** 2 + ((yy - (y0 + y1) / 2) / (h / 2)) ** 2
        ring = a[y0:y1, x0:x1][(e > 0.55) & (e < 0.85)]
        lum = ring.mean(axis=1)
        sel = ring[lum >= np.percentile(lum, 40)] if len(ring) else a[y0:y1, x0:x1].reshape(-1, 3)
        skin = tuple(int(v) for v in np.median(sel, axis=0))
        m = Image.new('L', img.size, 0)
        ImageDraw.Draw(m).ellipse([x0 + w * 0.06, y0 + h * 0.05, x1 - w * 0.06, y1 - h * 0.05], fill=255)
        img.paste(Image.new('RGB', img.size, skin), (0, 0), m.filter(ImageFilter.GaussianBlur(max(1, w * 0.02))))
        # лёгкий объём: тень с одной стороны
        sh = Image.new('L', img.size, 0)
        ImageDraw.Draw(sh).ellipse([x0 + w * 0.45, y0 + h * 0.15, x1 - w * 0.05, y1 - h * 0.08], fill=70)
        img.paste(Image.new('RGB', img.size, tuple(int(c * 0.82) for c in skin)), (0, 0),
                  ImageChops_multiply(sh, m).filter(ImageFilter.GaussianBlur(w * 0.06)))
        d = ImageDraw.Draw(img)
        fx = (x0 + x1) / 2 + f.get('facing', 1) * w * 0.12; fy = y0 + h * 0.48; r = max(2, w * 0.045)
        for s in (-1, 1):
            px = fx + s * w * 0.14
            d.ellipse([px - r, fy - r, px + r, fy + r], fill=(43, 30, 26))
    return img


def ImageChops_multiply(a, b):
    from PIL import ImageChops
    return ImageChops.multiply(a, b)


# ---------- земля → песок ----------
def sand_layer(w, h, seed=9):
    rnd = random.Random(seed)
    t = np.linspace(0, 1, h)[:, None]
    base = np.array([217, 185, 135]) * (1 - t[..., None]) + np.array([236, 207, 156]) * t[..., None]
    base = np.repeat(base, w, axis=1)
    g = np.random.default_rng(seed)
    n = np.asarray(Image.fromarray((g.random((h // 40 + 2, w // 40 + 2)) * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC), float) / 255
    fine = g.random((h, w))
    base = base * (1 + (n[..., None] - 0.5) * 0.18 + (fine[..., None] - 0.5) * 0.06)
    img = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    y = 20
    while y < h:
        k = y / h; ph = rnd.random() * 6; amp = 3 + 6 * k
        d.line([(x, y + amp * math.sin(x / (90 + 80 * k) + ph)) for x in range(0, w + 20, 14)], fill=(196, 164, 118), width=max(1, int(1 + 2 * k)))
        y += int(16 + 40 * k + rnd.random() * 12)
    for _ in range(int(w * h / 9000)):
        x, yy = rnd.random() * w, rnd.random() * h; r = (2 + rnd.random() * 4) * (0.5 + yy / h)
        d.ellipse([x - r * 1.3, yy - r * 0.7, x + r * 1.3, yy + r * 0.6], fill=(160, 142, 118))
    return img


def replace_ground(img, ground_y, protect=()):
    """Меняет землю на песок, не трогая героев и предметы, стоящие на ней (protect — их рамки)."""
    w, h = img.size
    sand = sand_layer(w, h - ground_y)
    m = Image.new('L', (w, h - ground_y), 255)
    grad = Image.linear_gradient('L').resize((w, 24))           # мягкий стык
    m.paste(grad, (0, 0))
    md = ImageDraw.Draw(m)
    for (x0, y0, x1, y1) in protect:
        md.rectangle([x0, y0 - ground_y, x1, y1 - ground_y], fill=0)
    img = img.copy(); img.paste(sand, (0, ground_y), m)
    return img


# ---------- цвет под палитру сериала ----------
def harmonize(img, ref_img, strength=0.35):
    """Перенос цветовой статистики (среднее/разброс по каналам) с эталонного кадра сериала."""
    a = np.asarray(img.convert('RGB'), float); r = np.asarray(ref_img.convert('RGB'), float)
    out = (a - a.mean((0, 1))) / (a.std((0, 1)) + 1e-6) * r.std((0, 1)) + r.mean((0, 1))
    out = a * (1 - strength) + out * strength
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


# ---------- улучшение ----------
def improve(img, target=(3840, 2160), tint=(1.04, 1.0, 0.93), grain=0.03):
    img = ImageOps.fit(img.convert('RGB'), target, Image.LANCZOS)              # кадр 16:9, увеличение до 2x
    img = img.filter(ImageFilter.UnsharpMask(radius=2, percent=60, threshold=2))
    a = np.asarray(img, float) * np.array(tint)
    g = np.random.default_rng(1).random(a.shape[:2])
    a = a * (1 + (g[..., None] - 0.5) * 2 * grain)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def adapt(src_img, review, ref_img, outdoor=True):
    """Весь конвейер. Возвращает (картинка, список изменений) или (None, причины отказа)."""
    review = validate_review(review)
    if not review.get('accept', False):
        return None, review.get('reasons', [])
    changes = []
    img = src_img.convert('RGB')
    if review.get('faces'):
        img = neutralize_faces(img, review['faces']); changes.append(f'лица → точки ({len(review["faces"])})')
    if outdoor and review.get('ground_type') in ('brick', 'tile', 'paving') and review.get('ground_line_y'):
        img = replace_ground(img, int(review['ground_line_y']), review.get('foreground_boxes', [])); changes.append('кирпич/плитка на земле → песок')
    img = harmonize(img, ref_img); changes.append('цвета под палитру сериала')
    img = improve(img); changes.append('увеличение до 2x, резкость, тёплый свет, фактура бумаги')
    return img, changes
