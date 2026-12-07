"""Библиотека поз нового стиля для рендера.
Правила (agent/rules/realism.yaml → contact, pose_animation):
- героя ставим по центру корпуса (anchor_x), а не по краю рисунка — тогда при смене кадров тело не «прыгает»;
- кадры меняются целиком, без полупрозрачного наплыва (наплыв = мигание и «прозрачные» люди);
- предмет, с которым герой действует, привязан к точке рук (hand) этого кадра: толкаемый предмет — передней
  гранью к ладоням и высотой не ниже ладоней; несомый — в руках; верёвка — от рук.
- contact_qa() проверяет каждый кадр; при ошибке серия не собирается."""
import json, os
from PIL import Image, ImageDraw, ImageFilter

NS = 'agent/assets/new_style'
META = json.load(open(f'{NS}/poses_meta.json', encoding='utf-8'))
QA = []

# длительность одного кадра в последовательностях (с): быстро — как живое движение, а не слайды
SEQ_FRAME = 0.22
CYCLE_FPS = {'run': 10, 'push': 3, 'pull': 3}


class Poses:
    def __init__(self, ch, height_px):
        self.ch, self.m, self.fr = ch, META[ch], {}
        ref = self.m.get('crouch_0') or self.m.get('kneel_0') or next(iter(self.m.values()))
        self.k = height_px / (ref['foot_y'] - ref['top'] + 1)
        for n, mm in self.m.items():
            im = Image.open(f'{NS}/poses/{ch}/{n}.png').convert('RGBA')
            im = im.resize((max(1, round(im.width * self.k)), max(1, round(im.height * self.k))), Image.LANCZOS)
            self.fr[n] = dict(im=im, flip=im.transpose(Image.FLIP_LEFT_RIGHT), ax=mm['anchor_x'] * self.k,
                              fy=mm['foot_y'] * self.k, hand=(mm['hand'][0] * self.k, mm['hand'][1] * self.k))
        self.fr['stand'] = self.fr.get('crouch_0') or self.fr.get('kneel_0')
        self.height = height_px

    def hand(self, name, x, y, face=1):
        f = self.fr[name]; hx, hy = f['hand']
        dx = (hx - f['ax']) * face
        return x + dx, y - (f['fy'] - hy)

    def draw(self, cv, name, x, y, face=1, lift=0):
        f = self.fr[name]; im = f['im'] if face > 0 else f['flip']
        ax = f['ax'] if face > 0 else im.width - f['ax']
        sh = Image.new('RGBA', cv.size); d = ImageDraw.Draw(sh); w = self.height * 0.32
        d.ellipse([x - w / 2, y - w * 0.07, x + w / 2, y + w * 0.07], fill=(60, 40, 20, int(70 * max(0.3, 1 - lift / 120))))
        cv.alpha_composite(sh.filter(ImageFilter.GaussianBlur(4)))
        cv.alpha_composite(im, (round(x - ax), round(y - f['fy'] - lift)))
        return self.hand(name, x, y - lift, face)


def push_object_size(p, name='push_0'):
    """Высота толкаемого предмета: ладони должны лежать на его боку, не выше верха."""
    f = p.fr[name]; return (f['fy'] - f['hand'][1]) * 1.15


def contact_qa(tag, hand, target, tol=10):
    """hand=(x,y); target=(x,y) — точка предмета, где должны быть руки."""
    dx, dy = abs(hand[0] - target[0]), abs(hand[1] - target[1])
    if dx > tol or dy > tol:
        QA.append(f'{tag}: руки не касаются предмета (dx={dx:.0f}, dy={dy:.0f})')
        return False
    return True
