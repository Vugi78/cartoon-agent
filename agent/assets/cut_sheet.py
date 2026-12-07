"""Нарезка листа Gemini (объекты на белом фоне) на отдельные PNG с прозрачностью.
Подписи-текст отбрасываются, оторванные куски (дверь, ставни) присоединяются к своему объекту."""
import numpy as np
from PIL import Image
from scipy import ndimage


def matte(im):
    """Фон = светлые пиксели, связанные с краем листа (заливка от края), + крупные замкнутые чисто-белые
    просветы (между рукой и телом). Белая одежда внутри контура остаётся непрозрачной."""
    H, W = im.shape[:2]
    mn, mx = im.min(2), im.max(2)
    cand = (mn >= 238) & ((mx - mn) < 14)
    lab, n = ndimage.label(cand)
    edge = set(np.unique(np.r_[lab[0], lab[-1], lab[:, 0], lab[:, -1]])) - {0}
    bg = np.isin(lab, list(edge))
    pure = (mn >= 250) & ((mx - mn) < 6)
    lab2, n2 = ndimage.label(pure & ~bg)
    if n2:
        sizes = ndimage.sum(np.ones_like(lab2), lab2, range(1, n2 + 1))
        big = np.where(sizes > 0.0012 * H * W)[0] + 1
        bg |= np.isin(lab2, big)
    return ndimage.binary_opening(~bg, iterations=1)


def fill_small(m, max_px=60):
    holes = ndimage.binary_fill_holes(m) & ~m
    lab, n = ndimage.label(holes)
    if n:
        sizes = ndimage.sum(np.ones_like(lab), lab, range(1, n + 1))
        m = m | np.isin(lab, np.where(sizes <= max_px)[0] + 1)
    return m


def cut(path, prefix, out_dir, min_frac=0.004):
    im = np.asarray(Image.open(path).convert('RGB')).astype(int)
    H, W = im.shape[:2]
    fg = matte(im)
    lab, n = ndimage.label(ndimage.binary_dilation(fg, iterations=3))
    for i, sl in enumerate(ndimage.find_objects(lab)):          # убрать подписи
        h, w = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start
        if h < 0.075 * H and w > 1.8 * h:
            fg[sl][lab[sl] == i + 1] = False
    def runs(mask, gap):
        idx = np.where(mask)[0]; out = []
        if not len(idx): return out
        s0 = p0 = idx[0]
        for v in idx[1:]:
            if v - p0 > gap: out.append((s0, p0 + 1)); s0 = v
            p0 = v
        out.append((s0, p0 + 1)); return out
    ordered = []
    for (y0, y1) in runs(fg.any(1), 10):                      # полосы-ряды
        band = fg[y0:y1]
        for (x0, x1) in runs(band.sum(0) > 1, 8):              # объекты в ряду
            if band[:, x0:x1].sum() <= min_frac * H * W: continue
            sub = band[:, x0:x1]
            l2, n2 = ndimage.label(ndimage.binary_dilation(sub, iterations=6))
            parts = [o for j, o in enumerate(ndimage.find_objects(l2)) if (sub[o] & (l2[o] == j + 1)).sum() > min_frac * H * W]
            if len(parts) <= 1:
                ordered.append((None, (slice(y0, y1), slice(x0, x1))))
            else:                                               # несколько предметов в одной колонке — делим
                for o in sorted(parts, key=lambda o: (o[0].start // (H // 6), o[1].start)):
                    ordered.append((None, (slice(y0 + o[0].start, y0 + o[0].stop), slice(x0 + o[1].start, x0 + o[1].stop))))
    names = []
    for k, (i, sl) in enumerate(ordered, 1):
        m = fill_small(fg[sl])
        rows_ = np.where(m.any(1))[0]; cols_ = np.where(m.any(0))[0]
        y0, y1, x0, x1 = rows_[0], rows_[-1] + 1, cols_[0], cols_[-1] + 1
        rgba = np.dstack([im[sl][y0:y1, x0:x1], m[y0:y1, x0:x1] * 255]).astype(np.uint8)
        name = f'{prefix}_{k:02d}'
        Image.fromarray(rgba, 'RGBA').save(f'{out_dir}/{name}.png'); names.append(name)
    return names
