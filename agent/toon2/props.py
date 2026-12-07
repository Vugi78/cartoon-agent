"""Предметы toon2 с «ручками» — точками, за которые берутся руки. Каждый предмет знает своё основание (base_y)
для порядка глубины и рисует себя непрозрачно. Состояние: где стоит, кто держит, как повёрнут."""
import math
from PIL import Image, ImageDraw, ImageFilter


def _shadow(cv, x, y, w, a=80):
    sh = Image.new('RGBA', cv.size); ImageDraw.Draw(sh).ellipse([x - w / 2, y - w * 0.08, x + w / 2, y + w * 0.08], fill=(60, 40, 20, a))
    cv.alpha_composite(sh.filter(ImageFilter.GaussianBlur(4)))


class Prop:
    kind = 'prop'
    def __init__(self, pid, x, ground, size):
        self.id, self.x, self.ground, self.size = pid, x, ground, size
        self.holder = None          # (персонаж, 'n'|'f'|'both') — тогда рисуется в руках
        self.pos = (x, ground)      # точка хвата в мире, если в руках
        self.visible = True
    def base(self): return self.ground if self.holder is None else self.pos[1] + 9999   # в руках — рисуется вместе с героем (поверх)
    def handles(self): return {}
    def draw(self, cv): pass


class Stone(Prop):
    """Камень катится: поворот = путь / радиус. Ручки — точки на верхнем боку (с той стороны, откуда толкают)."""
    kind = 'stone'
    def __init__(self, pid, x, ground, size):
        super().__init__(pid, x, ground, size); self.x0 = x
    @property
    def r(self): return self.size / 2
    def handles(self, side=-1):
        """side=-1: толкают слева (катят вправо); +1 — справа."""
        cx, cy = self.x, self.ground - self.r; m = 1 if side < 0 else -1
        pt = lambda deg: (cx + m * self.r * math.cos(math.radians(deg)), cy - self.r * math.sin(math.radians(deg)))
        return {'n': pt(150), 'f': pt(165)}
    def draw(self, cv):
        r = int(self.r); s = Image.new('RGBA', (2 * r + 8, 2 * r + 8)); d = ImageDraw.Draw(s)
        d.ellipse([4, 4, 2 * r + 2, 2 * r + 2], fill=(142, 132, 120), outline=(70, 62, 55), width=max(2, r // 14))
        d.arc([r // 3, r // 3, 2 * r - r // 4, 2 * r - r // 5], 200, 330, fill=(178, 168, 152), width=max(2, r // 9))
        d.ellipse([r - r // 5, r + r // 4, r + r // 8, r + r // 2], fill=(112, 102, 92))
        s = s.rotate(-math.degrees((self.x - self.x0) / max(1, self.r)), resample=Image.BICUBIC)
        _shadow(cv, self.x, self.ground, self.r * 2.2)
        cv.alpha_composite(s, (int(self.x - s.width / 2), int(self.ground - self.r - s.height / 2 + 4)))


class Box(Prop):
    """Ящик: тянут за кольцо с верёвкой (ручка 'ring'), несут двумя руками за бока."""
    kind = 'box'
    def handles(self, side=-1):
        h = self.size * 0.8; w = self.size
        return {'ring': (self.x + (-w / 2 if side < 0 else w / 2), self.ground - h * 0.5),
                'n': (self.x - w / 2 * 0.9, self.ground - h * 0.6), 'f': (self.x + w / 2 * 0.9, self.ground - h * 0.6)}
    def draw(self, cv):
        w, h = self.size, self.size * 0.8
        if self.holder: x, y = self.pos[0], self.pos[1] + h * 0.5
        else: x, y = self.x, self.ground; _shadow(cv, x, y, w * 1.1)
        d = ImageDraw.Draw(cv)
        d.rectangle([x - w / 2, y - h, x + w / 2, y], fill=(160, 110, 60), outline=(90, 60, 30), width=max(2, int(w / 30)))
        d.line([(x - w / 2, y - h / 2), (x + w / 2, y - h / 2)], fill=(90, 60, 30), width=max(2, int(w / 40)))


class Basket(Prop):
    """Корзина с фруктами: ручка 'grip' — край корзины; в руках — следует за точкой рук каждый кадр."""
    kind = 'basket'
    def handles(self, side=-1): return {'grip': (self.x, self.ground - self.size * 0.72)}     # край корзины
    def draw(self, cv):
        s = self.size
        if self.holder: x, y = self.pos[0], self.pos[1] + s * 0.35
        else: x, y = self.x, self.ground; _shadow(cv, x, y, s * 1.1)
        d = ImageDraw.Draw(cv)
        d.pieslice([x - s / 2, y - s * 0.8, x + s / 2, y + s * 0.2], 0, 180, fill=(190, 140, 70), outline=(110, 70, 30), width=3)
        for k in range(3): d.ellipse([x - s * 0.34 + k * s * 0.22, y - s * 0.62, x - s * 0.12 + k * s * 0.22, y - s * 0.40], fill=(245, 150, 40), outline=(150, 80, 20))


class Cup(Prop):
    kind = 'cup'
    def handles(self, side=-1): return {'grip': (self.x, self.ground - self.size * 0.5)}
    def draw(self, cv):
        s = self.size; x, y = (self.pos[0], self.pos[1] + s * 0.5) if self.holder else (self.x, self.ground)
        ImageDraw.Draw(cv).rounded_rectangle([x - s * 0.35, y - s, x + s * 0.35, y], radius=int(s * 0.15), fill=(200, 120, 70), outline=(110, 60, 30), width=2)


class Book(Prop):
    kind = 'book'
    def handles(self, side=-1): return {'grip': (self.x, self.ground - self.size * 0.1)}
    def draw(self, cv):
        s = self.size; x, y = (self.pos[0], self.pos[1]) if self.holder else (self.x, self.ground - s * 0.1)
        d = ImageDraw.Draw(cv); d.polygon([(x - s * 0.5, y - s * 0.3), (x, y - s * 0.22), (x + s * 0.5, y - s * 0.3), (x + s * 0.5, y + s * 0.1), (x, y + s * 0.18), (x - s * 0.5, y + s * 0.1)],
                                          fill=(40, 90, 70), outline=(20, 40, 30)); d.line([(x, y - s * 0.22), (x, y + s * 0.18)], fill=(240, 230, 200), width=2)


class Broom(Prop):
    kind = 'broom'
    def handles(self, side=-1): return {'n': (self.x, self.ground - self.size * 0.55), 'f': (self.x, self.ground - self.size * 0.9)}
    def draw(self, cv, top=None, bottom=None):
        d = ImageDraw.Draw(cv); s = self.size
        top = top or (self.x, self.ground - s); bottom = bottom or (self.x, self.ground - s * 0.18)
        d.line([top, bottom], fill=(130, 90, 50), width=max(3, int(s / 40)))
        bx, by = bottom; d.polygon([(bx - s * 0.12, self.ground), (bx + s * 0.12, self.ground), (bx + s * 0.04, by), (bx - s * 0.04, by)], fill=(200, 170, 90), outline=(120, 90, 40))


class FruitTree(Prop):
    """Дерево из библиотеки + фрукты в точках досягаемости. pick(i) — фрукт сорван (дальше его держит герой)."""
    kind = 'fruit_tree'
    def __init__(self, pid, x, ground, size, sprite, fruits):
        super().__init__(pid, x, ground, size); self.sp = sprite; self.fruits = list(fruits); self.picked = set()
    def base(self): return self.ground
    def handles(self, side=-1): return {f'fruit{i}': f for i, f in enumerate(self.fruits)}
    def draw(self, cv, t=0.0):
        sp = self.sp; left, top = int(self.x - sp.width / 2), int(self.ground - sp.height)
        _shadow(cv, self.x, self.ground, sp.width * 0.6); cv.alpha_composite(sp, (left, top))
        d = ImageDraw.Draw(cv)
        for i, (fx, fy) in enumerate(self.fruits):
            if i not in self.picked: d.ellipse([fx - 8, fy - 8, fx + 8, fy + 8], fill=(245, 150, 40), outline=(150, 80, 20))


KINDS = {'stone': Stone, 'box': Box, 'basket': Basket, 'cup': Cup, 'book': Book, 'broom': Broom}
