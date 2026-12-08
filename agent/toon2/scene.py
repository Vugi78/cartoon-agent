"""Сцена toon2: порядок рисования по глубине.
Правило: у каждого объекта есть «основание» base_y — где он касается земли. Кто ниже на экране (ближе к зрителю),
тот рисуется позже и закрывает тех, кто дальше. Объекты рисуются только непрозрачными спрайтами
(agent/assets/rematte.py) — сквозь человека или стену ничего не просвечивает.
Проверка: opacity_qa() — у спрайтов зданий/предметов нет дыр внутри силуэта; у переднего объекта в кадре
нет прозрачных пикселей внутри его контура."""
import numpy as np
from PIL import Image
from scipy import ndimage

QA = []


class Item:
    def __init__(self, name, base_fn, draw_fn):
        self.name, self.base_fn, self.draw_fn = name, base_fn, draw_fn


class Scene:
    def __init__(self, bg_fn, fg_fn=None):
        self.bg_fn, self.fg_fn, self.items = bg_fn, fg_fn, []

    def add(self, name, base, draw):
        self.items.append(Item(name, base if callable(base) else (lambda t, b=base: b), draw)); return self

    def render(self, t):
        cv = self.bg_fn(t)
        order = sorted(self.items, key=lambda it: it.base_fn(t))
        for it in order: it.draw_fn(cv, t)
        if self.fg_fn: self.fg_fn(cv, t)
        return cv, [it.name for it in order]


def sprite_opacity_ok(im, name, solid=True):
    a = np.asarray(im)[:, :, 3] > 40
    f = ndimage.binary_fill_holes(a); holes = (f & ~a).sum() / max(1, f.sum())
    if solid and holes > 0.002: QA.append(f'{name}: дыры внутри силуэта {holes:.1%}')
    return holes
