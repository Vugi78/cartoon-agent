"""Режет лист 5x2 (Leonardo) на 10 отдельных PNG с прозрачным фоном.
python3 agent/art/cut_sheet.py <лист.jpg> <папка_выхода> [префикс]
Фон — однотонный светло-бежевый: убирается заливкой от краёв панели; номер панели (тёмные цифры в углу) стирается."""
import sys, os, numpy as np, cv2
from PIL import Image

def panels(img):
    """Находит панели листа по светлым полосам-разделителям (работает и для 5x2, и для 4+4, 3+3 и т.п.);
    если разделителей не видно — делит на 5x2."""
    g = img.astype(int); white = (g.min(-1) > 200)            # разделители — почти белые линии
    H, W = white.shape
    def runs(mask_1d, L, minlen):
        cuts, i = [], 0
        while i < L:
            if mask_1d[i]:
                j = i
                while j < L and mask_1d[j]: j += 1
                if j - i >= 2: cuts.append((i + j) // 2)
                i = j
            else: i += 1
        return cuts
    rows = runs(white.mean(1) > .85, H, 2)
    rows = [r for r in rows if H * .2 < r < H * .8] or [H // 2]
    rb = [0] + rows[:1] + [H]
    out = []
    for r0, r1 in zip(rb[:-1], rb[1:]):
        cols = runs(white[r0 + 5:r1 - 5].mean(0) > .9, W, 2)
        cols = [c for c in cols if W * .05 < c < W * .95]
        if len(cols) < 2: cols = [int(W * k / 5) for k in range(1, 5)]
        cb = [0] + cols + [W]
        out += [(c0, r0, c1, r1) for c0, c1 in zip(cb[:-1], cb[1:]) if c1 - c0 > W * .08]
    return out

def cut(p, tol=26):
    h, w, _ = p.shape
    lab = cv2.cvtColor(p, cv2.COLOR_RGB2LAB).astype(int)
    edge = np.concatenate([lab[2, :], lab[-3, :], lab[:, 2], lab[:, -3]])
    bg = np.median(edge, axis=0)
    d = np.sqrt(((lab - bg) ** 2).sum(-1))
    if bg[1] < 100:                                # зелёный фон (хромакей): ключ по цвету + убрать зелёный отсвет
        r, g_, b = [p[..., i].astype(int) for i in range(3)]
        green = (g_ > r + 40) & (g_ > b + 40)
        fg = (~green).astype(np.uint8)
        fg = cv2.morphologyEx(fg, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        sp = np.minimum(g_, np.maximum(r, b)); p = p.copy(); p[..., 1] = np.where(fg > 0, sp, g_).astype(np.uint8)
        return finish(p, fg, h, w)
    def border_cc(mask):
        n, cc = cv2.connectedComponents(mask.astype(np.uint8), connectivity=4)
        b = set(np.unique(np.concatenate([cc[0], cc[-1], cc[:, 0], cc[:, -1]]))) - {0}
        return np.isin(cc, list(b)) & mask
    sure_bg = border_cc(d < 9)                     # точно фон: очень близко к цвету фона и связан с краем
    maybe_bg = border_cc(d < tol)
    gc = np.full((h, w), cv2.GC_PR_FGD, np.uint8)
    gc[maybe_bg] = cv2.GC_PR_BGD; gc[sure_bg] = cv2.GC_BGD
    gc[:3, :] = gc[-3:, :] = cv2.GC_BGD; gc[:, :3] = gc[:, -3:] = cv2.GC_BGD
    bm, fm = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
    cv2.grabCut(p, gc, None, bm, fm, 4, cv2.GC_INIT_WITH_MASK)
    fg = np.isin(gc, (cv2.GC_FGD, cv2.GC_PR_FGD)).astype(np.uint8)
    # дыры внутри фигуры (белый хиджаб, светлая обувь) — заполнить
    inv = (1 - fg); n3, cc3 = cv2.connectedComponents(inv, connectivity=4)
    b3 = set(np.unique(np.concatenate([cc3[0], cc3[-1], cc3[:, 0], cc3[:, -1]])))
    fg = (~np.isin(cc3, list(b3))).astype(np.uint8)
    return finish(p, fg, h, w)

def finish(p, fg, h, w):
    # номер панели: маленькие компоненты в верхнем левом углу
    n2, cc2, st, _ = cv2.connectedComponentsWithStats(fg, 8)
    keep = np.zeros_like(fg)
    if n2 <= 1: return None
    big = max(range(1, n2), key=lambda i: st[i, 4]); bx, by, bw, bh, ba = st[big]
    for i in range(1, n2):
        x, y, ww, hh, a = st[i]
        inter = not (x > bx + bw or x + ww < bx or y > by + bh or y + hh < by)
        thin = ww < 6 or hh < 6 or ww / max(hh, 1) > 12 or hh / max(ww, 1) > 12   # линии сетки
        if i != big and (thin or a < .02 * ba or (not inter and a < .25 * ba)): continue   # цифры, линии, мусор
        keep[cc2 == i] = 1
    keep = cv2.morphologyEx(keep, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    a = cv2.GaussianBlur(keep.astype(np.float32), (3, 3), 0)               # мягкий край
    a = (a * 255).astype(np.uint8)
    ys, xs = np.where(keep)
    if not len(xs): return None
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    rgba = np.dstack([p, a])[y0:y1, x0:x1]
    return Image.fromarray(rgba, 'RGBA')

if __name__ == '__main__':
    src, out = sys.argv[1], sys.argv[2]; pre = sys.argv[3] if len(sys.argv) > 3 else os.path.splitext(os.path.basename(src))[0]
    os.makedirs(out, exist_ok=True)
    img = np.asarray(Image.open(src).convert('RGB'))
    for i, (x0, y0, x1, y1) in enumerate(panels(img)):
        m = 10; s = cut(img[y0 + m:y1 - m, x0 + m:x1 - m])
        if s: s.save(f'{out}/{pre}_{i + 1:02d}.png')
    print(src, '->', out)


def items(img, n_rows=2):
    """Предметы на зелёном листе, даже если Leonardo не провёл белые линии между ними:
    каждый отдельный предмет = связное пятно не-зелёного; порядок — по рядам, слева направо (как номера в заказе)."""
    import numpy as np, cv2
    g = img.astype(int); r, gr, b = g[..., 0], g[..., 1], g[..., 2]
    green = (gr > 150) & (gr > r + 50) & (gr > b + 50); white = (g.min(-1) > 200) & (g.max(-1) - g.min(-1) < 30)
    m = (~green & ~white).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    k, lab, st, cen = cv2.connectedComponentsWithStats(m)
    H, W = m.shape; out = []
    for j in range(1, k):
        x, y, w, h, a = st[j]
        if a < H * W * .004 or w > W * (.45 if n_rows > 1 else .99): continue
        out.append((cen[j][1], x, (x, y, x + w, y + h), lab == j))
    out.sort(key=lambda t: t[0]); row, last = 0, None; rows = []        # ряды — по разрывам по высоте (2 или 3 ряда — неважно)
    for o in out:
        if last is not None and o[0] - last > H * .18: row += 1
        last = o[0]; rows.append((row,) + o[1:])
    out = sorted(rows, key=lambda t: (t[0], t[1])); res = []
    for _, _, (x0, y0, x1, y1), msk in out:
        rgb = img.copy(); rb = np.maximum(rgb[..., 0], rgb[..., 2]); sp = rgb[..., 1] > rb      # убрать зелёную кайму
        rgb[..., 1] = np.where(sp, rb, rgb[..., 1])
        a8 = cv2.erode((msk * 255).astype(np.uint8), np.ones((3, 3), np.uint8))
        rgba = np.dstack([rgb, a8])[y0:y1, x0:x1]
        from PIL import Image
        res.append(Image.fromarray(rgba, 'RGBA'))
    return res


def all_items(img):
    """Сначала ячейки по белым линиям, внутри ячейки — отдельные предметы (если два предмета попали в одну ячейку)."""
    out = []
    for (x0, y0, x1, y1) in panels(img):
        out += items(img[y0 + 8:y1 - 8, x0 + 8:x1 - 8], n_rows=1)
    return out


def best_items(img, expect=10):
    """Пробует оба способа и берёт тот, что дал ровно заказанное число предметов (иначе — ближайшее, не больше)."""
    a, b = items(img), all_items(img)
    for r in (a, b):
        if len(r) == expect: return r
    return min((r for r in (a, b) if len(r) <= expect), key=lambda r: expect - len(r), default=a)
