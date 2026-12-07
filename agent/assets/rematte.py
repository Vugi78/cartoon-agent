"""Пересчёт прозрачности у готовых спрайтов (дома, мечети, лавки, деревья, предметы, мебель, цветы).
Старая вырезка считала фоном всё светлое — белые стены и белая одежда становились прозрачными.
Новая: фон = только чисто-белое, связанное с краем листа (заливка от края; контур объекта её останавливает).
Внутренние просветы оставляем только у деревьев/цветов (между ветками) и только крупные чисто-белые.
Отчёт: agent/assets/opacity_report.json (доля «дыр» внутри силуэта по каждому файлу)."""
import glob, json, os, sys
import numpy as np
from PIL import Image
from scipy import ndimage

SOLID = ('houses', 'mosques', 'shops', 'props', 'furniture')       # непрозрачные целиком внутри контура


def matte_rgb(rgb, solid):
    H, W = rgb.shape[:2]; pad = 6
    big = np.full((H + 2 * pad, W + 2 * pad, 3), 255, np.int16); big[pad:-pad, pad:-pad] = rgb
    mn, mx = big.min(2), big.max(2)
    cand = (mn >= 246) & ((mx - mn) < 10)
    lab, n = ndimage.label(cand)
    bg = lab == lab[0, 0]
    if not solid:                                               # крупные чисто-белые окна между ветками — фон
        pure = (mn >= 251) & ((mx - mn) < 6) & ~bg
        l2, n2 = ndimage.label(pure)
        if n2:
            sz = ndimage.sum(np.ones_like(l2), l2, range(1, n2 + 1))
            bg |= np.isin(l2, np.where(sz > 0.004 * H * W)[0] + 1)
    fg = ~bg
    fg = ndimage.binary_opening(fg, iterations=1)
    lab, n = ndimage.label(fg)                                  # убрать крошки
    if n > 1:
        sz = ndimage.sum(np.ones_like(lab), lab, range(1, n + 1))
        fg = np.isin(lab, np.where(sz >= max(30, 0.002 * sz.max() * 50 / 50))[0] + 1)
    if solid: fg = ndimage.binary_fill_holes(fg)
    return fg[pad:-pad, pad:-pad]


def holes_ratio(alpha):
    a = alpha > 40; f = ndimage.binary_fill_holes(a)
    return float((f & ~a).sum() / max(1, f.sum()))


def main(paths=None):
    rep = {}
    files = paths or sorted(glob.glob('agent/assets/scenery/*/*.png'))
    for f in files:
        sub = f.split('/')[-2]; im = Image.open(f).convert('RGBA'); arr = np.asarray(im)
        before = float((arr[:, :, 3] > 40).mean())
        fg = matte_rgb(arr[:, :, :3].astype(np.int16), sub in SOLID)
        out = arr.copy(); out[:, :, 3] = (fg * 255).astype(np.uint8)
        Image.fromarray(out, 'RGBA').save(f)
        rep[f] = dict(fill_before=round(before, 3), fill_after=round(float(fg.mean()), 3), holes=round(holes_ratio(out[:, :, 3]), 4))
    json.dump(rep, open('agent/assets/opacity_report.json', 'w'), indent=1, ensure_ascii=False)
    worst = sorted(rep.items(), key=lambda kv: kv[1]['fill_after'] - kv[1]['fill_before'], reverse=True)[:8]
    for f, r in worst: print(f, r)


if __name__ == '__main__':
    main(sys.argv[1:] or None)
