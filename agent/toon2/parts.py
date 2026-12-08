"""Рисованные части героя (лист частей из Gemini) → «кожа» для куклы toon2.
Для каждой части: картинка и две точки суставов A (верх) и B (низ). Точки ищутся автоматически по центру силуэта
на заданной высоте; части с лишним (рука с плечом, нога с бедром) обрезаются по суставу."""
import json, os
import numpy as np
from PIL import Image

D = 'agent/toon2/chars/parts'


def center_at(im, fy):
    a = np.asarray(im)[:, :, 3] > 40; y = int(min(im.height - 1, max(0, fy * im.height)))
    for dy in range(0, 12):
        for yy in (y - dy, y + dy):
            if 0 <= yy < im.height and a[yy].any():
                xs = np.where(a[yy])[0]; return float((xs[0] + xs[-1]) / 2), float(yy)
    return im.width / 2, float(y)


def crop_from(im, fy0):
    y0 = int(im.height * fy0); return im.crop((0, y0, im.width, im.height))


def build(name, files, spec):
    """files: {часть: путь}; spec: {часть: dict(src, crop=fy0, a=fy, b=fy, ax=dx_frac)} → parts.json + png."""
    out = {}
    os.makedirs(f'{D}/{name}', exist_ok=True)
    for part, sp in spec.items():
        im = Image.open(files[sp['src']]).convert('RGBA')
        if sp.get('crop'): im = crop_from(im, sp['crop'])
        a = center_at(im, sp['a']); b = center_at(im, sp['b'])
        if 'ax' in sp: a = (im.width * sp['ax'], a[1])
        if 'bx' in sp: b = (im.width * sp['bx'], b[1])
        fn = f'{name}/{part}.png'; im.save(f'{D}/{fn}')
        out[part] = dict(file=fn, a=a, b=b)
    json.dump(out, open(f'{D}/{name}/parts.json', 'w'), indent=1)
    return out


def load(name):
    p = f'{D}/{name}/parts.json'
    if not os.path.exists(p): return None
    J = json.load(open(p))
    return {k: (Image.open(f"{D}/{v['file']}").convert('RGBA'), tuple(v['a']), tuple(v['b'])) for k, v in J.items()}
