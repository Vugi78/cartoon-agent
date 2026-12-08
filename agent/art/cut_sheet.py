"""Режет лист 5x2 (Leonardo) на 10 отдельных PNG с прозрачным фоном.
python3 agent/art/cut_sheet.py <лист.jpg> <папка_выхода> [префикс]
Фон — однотонный светло-бежевый: убирается заливкой от краёв панели; номер панели (тёмные цифры в углу) стирается."""
import sys, os, numpy as np, cv2
from PIL import Image

def panels(img):
    """Находит 10 панелей: светлые полосы-промежутки между ними."""
    g = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY).astype(float)
    H, W = g.shape
    def gaps(prof, n, L):
        # n-1 разрезов около равных долей, ищем самые светлые/ровные линии рядом
        cuts = []
        for k in range(1, n):
            c = int(L * k / n); r = int(L * .06)
            seg = prof[c - r:c + r]; cuts.append(c - r + int(np.argmax(seg)))
        return [0] + cuts + [L]
    col = gaps(-np.std(g, axis=0) + g.mean(axis=0) * .01, 5, W)
    row = gaps(-np.std(g, axis=1) + g.mean(axis=1) * .01, 2, H)
    return [(col[i], row[j], col[i + 1], row[j + 1]) for j in range(2) for i in range(5)]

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
