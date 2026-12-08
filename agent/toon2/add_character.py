"""Добавить героя в toon2 по рисунку Gemini — без программирования.
python3 agent/toon2/add_character.py <имя> <анфас.png> [--side <голова_сбоку.png|поза_сбоку.png>] --kind kid_boy|kid_girl|man|woman|elder_man|elder_woman
Что делает: вырезает голову (анфас и сбоку), берёт цвета одежды/кожи/обуви с рисунка, выбирает пропорции по типу,
записывает героя в agent/toon2/chars/catalog.json. После этого герой умеет все движения и намаз."""
import json, os, sys
import numpy as np
from PIL import Image

D = 'agent/toon2/chars'
PRESET = {   # пропорции (доли роста), длина одежды, доля кадра
    'kid_boy':     dict(body=dict(head_r=0.115, neck=0.025, torso=0.31, upper_arm=0.17, forearm=0.155, hand=0.05, thigh=0.20, shin=0.20, foot=0.07, w_torso=0.155, w_arm=0.046, w_leg=0.07), top_len=0.6, sleeve=0.42, height=0.40, female=False, head_frac=0.265, side_frac=0.26),
    'kid_girl':    dict(body=dict(head_r=0.12, neck=0.02, torso=0.30, upper_arm=0.165, forearm=0.15, hand=0.048, thigh=0.205, shin=0.205, foot=0.065, w_torso=0.16, w_arm=0.05, w_leg=0.065), top_len=2.0, sleeve=0.97, height=0.36, female=True, head_frac=0.30, side_frac=0.30),
    'man':         dict(body=dict(head_r=0.075, neck=0.02, torso=0.31, upper_arm=0.18, forearm=0.16, hand=0.04, thigh=0.235, shin=0.235, foot=0.06, w_torso=0.13, w_arm=0.04, w_leg=0.055), top_len=0.95, sleeve=0.97, height=0.56, female=False, head_frac=0.205, side_frac=0.21),
    'woman':       dict(body=dict(head_r=0.085, neck=0.02, torso=0.31, upper_arm=0.18, forearm=0.16, hand=0.04, thigh=0.235, shin=0.235, foot=0.06, w_torso=0.14, w_arm=0.045, w_leg=0.055), top_len=2.0, sleeve=0.97, height=0.53, female=True, head_frac=0.25, side_frac=0.25),
    'elder_man':   dict(body=dict(head_r=0.085, neck=0.02, torso=0.31, upper_arm=0.18, forearm=0.16, hand=0.04, thigh=0.235, shin=0.235, foot=0.06, w_torso=0.14, w_arm=0.045, w_leg=0.055), top_len=2.0, sleeve=0.97, height=0.53, female=False, head_frac=0.24, side_frac=0.24),
    'elder_woman': dict(body=dict(head_r=0.085, neck=0.02, torso=0.31, upper_arm=0.18, forearm=0.16, hand=0.04, thigh=0.235, shin=0.235, foot=0.06, w_torso=0.14, w_arm=0.045, w_leg=0.055), top_len=2.0, sleeve=0.97, height=0.50, female=True, head_frac=0.255, side_frac=0.255),
}


def find_neck(a, frac):
    """Шея = самая узкая строка силуэта под головой (между 12% и frac*1.4 высоты); ширина считается у центра фигуры."""
    h, w = a.shape; cx = int(np.where(a.any(0))[0].mean())
    widths = []
    for y in range(h):
        row = a[y]; xs = np.where(row)[0]
        if not len(xs): widths.append(1e9); continue
        # непрерывный отрезок вокруг центра (без посторонних предметов сбоку)
        l = r = cx
        if not row[cx]: widths.append(1e9); continue
        while l > 0 and row[l - 1]: l -= 1
        while r < w - 1 and row[r + 1]: r += 1
        widths.append(r - l)
    top = int(np.where(a.any(1))[0][0]); y0, y1 = int(h * 0.12), int(h * min(0.42, frac * 1.4))
    head_w = max(widths[top:y0] + [1]) if y0 > top else 1
    cand = [(widths[y], y) for y in range(y0, y1) if widths[y] < 1e8]
    if not cand: return int(h * frac), cx, head_w
    wmin = min(c[0] for c in cand); ys = [y for wv, y in cand if wv <= wmin * 1.15]
    return int(np.median(ys)), cx, max(widths[top:int(np.median(ys))])


def crop_head(path, frac, out, squeeze=None):
    im = Image.open(path).convert('RGBA'); A_ = np.asarray(im)[:, :, 3] > 40
    ny, cx, hw = find_neck(A_, frac)
    ny = min(ny + int(im.height * 0.01), im.height)
    x0, x1 = max(0, int(cx - hw * 0.75)), min(im.width, int(cx + hw * 0.75))     # обрезать торчащие предметы (копьё, доска, коромысло)
    c = im.crop((x0, 0, x1, ny))
    if squeeze: c = c.resize((int(c.width * squeeze), c.height), Image.LANCZOS)
    a = np.asarray(c)[:, :, 3] > 40; xs = np.where(a[-3])[0]
    neck = [int((xs[0] + xs[-1]) // 2) if len(xs) else c.width // 2, c.height - 3]
    c.save(f'{D}/{out}.png'); return neck


def colors(path):
    im = np.asarray(Image.open(path).convert('RGBA')).astype(int); h, w = im.shape[:2]
    def samp(y0, y1, x0, x1):
        r = im[int(h * y0):int(h * y1), int(w * x0):int(w * x1)]; m = r[:, :, 3] > 200
        return [int(v) for v in np.median(r[m][:, :3], 0)] if m.any() else [120, 120, 120]
    return dict(top=samp(0.42, 0.55, 0.4, 0.6), bottom=samp(0.80, 0.88, 0.4, 0.6), shoe=samp(0.96, 1.0, 0.3, 0.45),
                skin=samp(0.10, 0.13, 0.45, 0.55), sleeve_col=samp(0.5, 0.55, 0.05, 0.15))


def main():
    a = sys.argv[1:]; name, front = a[0], a[1]
    kind = a[a.index('--kind') + 1]; side = a[a.index('--side') + 1] if '--side' in a else None
    pr = PRESET[kind]; col = colors(front)
    fp = crop_head(front, pr['head_frac'], f'{name}_head_front')
    if side: sp = crop_head(side, pr['side_frac'], f'{name}_head'); approx = False
    else: sp = crop_head(front, pr['head_frac'], f'{name}_head', squeeze=0.78); approx = True    # временно: анфас, сжатая
    sleeve = 0.97 if abs(np.subtract(col['sleeve_col'], col['top'])).sum() < 60 else pr['sleeve']
    cat = json.load(open(f'{D}/catalog.json', encoding='utf-8')) if os.path.exists(f'{D}/catalog.json') else {}
    cat[name] = dict(kind=kind, female=pr['female'], height=pr['height'], top_len=pr['top_len'], sleeve=sleeve,
                     colors=dict(top=col['top'], bottom=col['bottom'], shoe=col['shoe'], skin=col['skin']),
                     head_side=[f'{name}_head.png', sp], head_front=[f'{name}_head_front.png', fp], side_head_approx=approx, body=pr['body'])
    json.dump(cat, open(f'{D}/catalog.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('добавлен', name, kind, 'голова сбоку:', 'временная' if approx else 'есть')


if __name__ == '__main__':
    main()
