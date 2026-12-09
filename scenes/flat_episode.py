"""Простой стиль (решение владельца 09.12): плоские яркие герои, которых рисует код (куклы на шарнирах),
фоны — из библиотеки Leonardo. Без слов, без музыки: понятно по действиям; звуки — только мира (синтез/библиотека sfx).
Серия 1: «Котёнок и вода» — хадис: в доброте к каждому живому существу есть награда (Сахих аль-Бухари, 2363).

Запуск: python3 scenes/flat_episode.py  → out/kitten60.mp4
"""
import math, os, subprocess, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS, SS = 1280, 720, 24, 2          # SS — рисуем в 2 раза крупнее и уменьшаем: гладкие края
BG = 'agent/assets/clay/bg/bg_{}.jpg'
FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
OUT = 'out'

SKIN, CHEEK, INK = (247, 205, 160), (244, 140, 130), (60, 40, 35)
STYLE = {  # уникальные простые герои: круглое лицо, глаза-точки, румянец
    'zaid': dict(shirt=(46, 134, 222), pants=(52, 58, 94), shoes=(250, 250, 250), cap=(255, 255, 255), h=.50),
    'dada': dict(robe=(150, 160, 175), shoes=(140, 90, 50), cap=(255, 255, 255), beard=(250, 250, 250), h=.58),
}


def lerp(a, b, t): return a + (b - a) * t
def ease(t): t = min(1, max(0, t)); return t * t * (3 - 2 * t)
def seg(t, t0, t1): return ease((t - t0) / max(1e-6, t1 - t0))


def ik(hip, foot, L1, L2, bend):
    """Колено по двум отрезкам (бедро, голень); bend = +1 колено вперёд по направлению взгляда."""
    dx, dy = foot[0] - hip[0], foot[1] - hip[1]; d = min(math.hypot(dx, dy), L1 + L2 - 1e-3)
    a = math.atan2(dy, dx); c = (L1 * L1 + d * d - L2 * L2) / (2 * L1 * d); c = max(-1, min(1, c))
    k = a - bend * math.acos(c)
    return (hip[0] + L1 * math.cos(k), hip[1] + L1 * math.sin(k))


def line(d, pts, w, col):
    d.line(pts, fill=col, width=int(w), joint='curve')
    for p in (pts[0], pts[-1]): d.ellipse([p[0] - w / 2, p[1] - w / 2, p[0] + w / 2, p[1] + w / 2], fill=col)


def person(d, who, x, fy, f=1, walk=None, crouch=0., arms=None, mouth='smile', blink=False, look=0., carry=None, hop=0.):
    """x, fy — точка между ступнями (px, уже в SS); f — смотрит вправо(1)/влево(-1);
    walk — фаза шага (рад) или None; crouch 0..1 — присесть; arms — ((плечо,локоть) правая, левая) в градусах от вертикали вниз."""
    st = STYLE[who]; Hh = st['h'] * H * SS
    d.ellipse([x - .16 * Hh, fy - .02 * Hh, x + .16 * Hh, fy + .03 * Hh], fill=(150, 95, 60))      # тень — стоит на земле
    fy -= hop * Hh * .25
    r = .16 * Hh; L = .19 * Hh; hipy = fy - 2 * L * (1 - .42 * crouch) + .02 * Hh * crouch
    stride = .11 * Hh
    feet = []
    for k, ph in ((0, 0), (1, math.pi)):
        if walk is None: fx = x + f * (-.045 + .09 * k) * Hh * (1 + crouch); lift = 0
        else:
            s = math.sin(walk + ph); fx = x + f * s * stride; lift = max(0, math.cos(walk + ph)) * .06 * Hh
        feet.append((fx, fy - lift))
    bob = 0 if walk is None else abs(math.sin(walk)) * .015 * Hh
    hip = (x, hipy - bob); neck_y = hip[1] - .30 * Hh
    # ноги (дальняя — темнее)
    for i, ft in enumerate(feet):
        hp = (hip[0] + f * (.02 if i else -.02) * Hh, hip[1])
        kn = ik(hp, ft, L, L, -f)
        col = st.get('pants', st.get('robe'))
        if who == 'dada': col = tuple(int(c * .7) for c in col)
        line(d, [hp, kn, ft], .085 * Hh, tuple(int(c * (.85 if i == 0 else 1)) for c in col))
        d.ellipse([ft[0] - .055 * Hh + f * .02 * Hh, ft[1] - .045 * Hh, ft[0] + .055 * Hh + f * .02 * Hh, ft[1] + .01 * Hh], fill=st['shoes'], outline=INK, width=2)
    # тело
    if who == 'dada':
        tw, bw = .13 * Hh, .19 * Hh; by = min(fy - .07 * Hh, hip[1] + .22 * Hh)
        d.polygon([(x - tw, neck_y), (x + tw, neck_y), (x + bw, by), (x - bw, by)], fill=st['robe'], outline=INK)
        d.rounded_rectangle([x - tw, neck_y, x + tw, neck_y + .1 * Hh], .05 * Hh, fill=st['robe'])
    else:
        d.rounded_rectangle([x - .13 * Hh, neck_y, x + .13 * Hh, hip[1] + .04 * Hh], .07 * Hh, fill=st['shirt'], outline=INK, width=2)
    # руки
    arms = arms or ((10 + (25 * math.sin(walk) if walk is not None else 0), 15), (10 - (25 * math.sin(walk) if walk is not None else 0), 15))
    hands = []
    for i, (sa, ea) in enumerate(arms):
        side = 1 if i == 0 else -1                      # руки чуть в стороны от тела — видны, не сливаются с рубашкой
        sh = (x + f * side * .14 * Hh, neck_y + .05 * Hh)
        a1 = math.radians(sa); a2 = math.radians(sa + ea); out = f * side * .045 * Hh
        el = (sh[0] + f * math.sin(a1) * .14 * Hh + out, sh[1] + math.cos(a1) * .14 * Hh)
        hd = (el[0] + f * math.sin(a2) * .13 * Hh + out * .6, el[1] + math.cos(a2) * .13 * Hh)
        col = st.get('shirt', st.get('robe')); col = tuple(int(c * (1 if i == 0 else .8)) for c in col)
        line(d, [sh, el, hd], .095 * Hh, INK)                       # контур
        line(d, [sh, el, hd], .07 * Hh, col)
        d.ellipse([hd[0] - .045 * Hh, hd[1] - .045 * Hh, hd[0] + .045 * Hh, hd[1] + .045 * Hh], fill=SKIN, outline=INK, width=3)
        hands.append(hd)
    if carry: carry(d, ((hands[0][0] + hands[1][0]) / 2, (hands[0][1] + hands[1][1]) / 2), Hh)
    # голова
    hx, hy = x + f * .01 * Hh, neck_y - r * .95
    if who == 'dada':
        d.ellipse([hx - r * .95, hy - r * .2, hx + r * .95, hy + r * 1.25], fill=st['beard'], outline=INK, width=2)
    d.ellipse([hx - r, hy - r, hx + r, hy + r], fill=SKIN, outline=INK, width=3)
    d.chord([hx - r * .82, hy - r * 1.12, hx + r * .82, hy - r * .1], 180, 360, fill=st['cap'], outline=INK, width=2)
    ex = hx + f * r * (.18 + .15 * look)
    for dx in (-.33, .33):
        cx, cy = ex + dx * r, hy + r * .05
        if blink: d.line([cx - r * .1, cy, cx + r * .1, cy], fill=INK, width=4)
        else: d.ellipse([cx - r * .09, cy - r * .12, cx + r * .09, cy + r * .12], fill=INK)
        d.ellipse([cx - r * .2 + f * r * .05, cy + r * .2, cx + r * .02 + f * r * .05, cy + r * .33], fill=CHEEK)
    mx, my = ex, hy + r * .45
    if who == 'dada': my = hy + r * .55
    if mouth == 'smile': d.arc([mx - r * .25, my - r * .2, mx + r * .25, my + r * .12], 15, 165, fill=INK, width=4)
    elif mouth == 'big': d.chord([mx - r * .28, my - r * .18, mx + r * .28, my + r * .22], 0, 180, fill=(170, 60, 60), outline=INK, width=3)
    elif mouth == 'o': d.ellipse([mx - r * .09, my - r * .08, mx + r * .09, my + r * .12], fill=(120, 40, 40))
    elif mouth == 'sad': d.arc([mx - r * .2, my, mx + r * .2, my + r * .25], 200, 340, fill=INK, width=4)
    return {'head': (hx, hy - r), 'hands': hands, 'r': r}


def kitten(d, x, fy, f=1, state='stand', t=0., s=1.7):
    """Котёнок: lie — лежит без сил; stand; drink — лакает; rub — трётся, хвост трубой; walk."""
    u = .1 * H * SS * s; O = (255, 166, 77); D = (230, 130, 50)
    d.ellipse([x - u * .8, fy - u * .06, x + u * .7, fy + u * .08], fill=(150, 95, 60))
    if state == 'lie':
        d.ellipse([x - u * .9, fy - u * .45, x + u * .7, fy], fill=O, outline=INK, width=2)
        d.arc([x - u * 1.5, fy - u * .5, x - u * .6, fy + u * .1], 200, 340, fill=D, width=int(u * .15))
        hx, hy = x + f * u * .75, fy - u * .3
    else:
        lift = u * .05 * abs(math.sin(t * 8)) if state == 'walk' else 0
        by = fy - u * .35 - lift
        d.ellipse([x - u * .7, by - u * .35, x + u * .55, by + u * .25], fill=O, outline=INK, width=2)
        for lx in (-.45, -.2, .2, .4):
            sw = math.sin(t * 8 + lx * 5) * u * .08 if state == 'walk' else 0
            line(d, [(x + lx * u, by + u * .1), (x + lx * u + sw, fy)], u * .14, D)
        ta = (-1.2 if state == 'rub' else -.6) + .25 * math.sin(t * 3)
        tx, ty = x - f * u * .65, by - u * .1
        d.line([(tx, ty), (tx - f * u * .3, ty + u * .5 * math.sin(ta)), (tx - f * u * .35, ty + u * .9 * math.sin(ta))], fill=D, width=int(u * .14), joint='curve')
        hx = x + f * u * .65; hy = by - u * .35 + (u * .45 + u * .03 * math.sin(t * 14) if state == 'drink' else 0)
    hr = u * .38
    for e in (-1, 1):
        d.polygon([(hx + e * hr * .8, hy - hr * .4), (hx + e * hr * .55, hy - hr * 1.25), (hx + e * hr * .1, hy - hr * .8)], fill=O, outline=INK)
    d.ellipse([hx - hr, hy - hr, hx + hr, hy + hr * .9], fill=O, outline=INK, width=2)
    if state == 'lie':
        for e in (-.35, .35): d.arc([hx + e * hr - hr * .2, hy - hr * .1, hx + e * hr + hr * .2, hy + hr * .2], 200, 340, fill=INK, width=3)
        d.ellipse([hx + f * hr * .1 - hr * .1, hy + hr * .35, hx + f * hr * .1 + hr * .1, hy + hr * .7], fill=(240, 110, 120))   # язычок от жары
    else:
        closed = state == 'drink' or (state == 'rub')
        for e in (-.35, .35):
            cx = hx + f * hr * .15 + e * hr
            if closed: d.arc([cx - hr * .18, hy - hr * .1, cx + hr * .18, hy + hr * .2], 200, 340, fill=INK, width=3)
            else: d.ellipse([cx - hr * .1, hy - hr * .15, cx + hr * .1, hy + hr * .12], fill=INK)
        d.ellipse([hx + f * hr * .15 - hr * .08, hy + hr * .2, hx + f * hr * .15 + hr * .08, hy + hr * .32], fill=(220, 100, 110))
        if state == 'drink' and math.sin(t * 14) > .3:
            d.ellipse([hx + f * hr * .2 - hr * .1, hy + hr * .5, hx + f * hr * .2 + hr * .1, hy + hr * .8], fill=(240, 110, 120))
    return (hx, hy - hr)


def bowl(d, x, fy, Hh, water=1.):
    w = .1 * Hh
    d.chord([x - w, fy - w * .9, x + w, fy + w * .5], 0, 180, fill=(90, 160, 230), outline=INK, width=2)
    if water > 0: d.ellipse([x - w * .85, fy - w * .35, x + w * .85, fy - w * .05], fill=(150, 215, 255))


def heart(d, x, y, s, col=(240, 70, 100)):
    d.ellipse([x - s, y - s * .6, x, y + s * .3], fill=col); d.ellipse([x, y - s * .6, x + s, y + s * .3], fill=col)
    d.polygon([(x - s * .97, y), (x + s * .97, y), (x, y + s * 1.05)], fill=col)


def drop(d, x, y, s, col=(90, 180, 255)):
    d.ellipse([x - s, y - s * .2, x + s, y + s * 1.6], fill=col, outline=INK, width=2)
    d.polygon([(x - s * .85, y + s * .3), (x + s * .85, y + s * .3), (x, y - s * 1.2)], fill=col)


def star(d, x, y, s, col=(255, 230, 90)):
    p = [(x + s * (1 if k % 2 == 0 else .4) * math.cos(k * math.pi / 5 - math.pi / 2), y + s * (1 if k % 2 == 0 else .4) * math.sin(k * math.pi / 5 - math.pi / 2)) for k in range(10)]
    d.polygon(p, fill=col, outline=(200, 150, 40))


def bubble(d, x, y, s, draw_in):
    d.ellipse([x - s, y - s * .8, x + s, y + s * .8], fill=(255, 255, 255), outline=INK, width=3)
    for k, rr in ((1, .18), (2, .11)): d.ellipse([x - s * .6 - k * s * .25 - rr * s, y + s * .8 + k * s * .25 - rr * s, x - s * .6 - k * s * .25 + rr * s, y + s * .8 + k * s * .25 + rr * s], fill=(255, 255, 255), outline=INK, width=2)
    draw_in(d, x, y, s)


def heat(d, x, y, t, s):
    for k in range(3):
        pts = [(x + (k - 1) * s * .5 + math.sin(t * 6 + j * .8 + k) * s * .08, y - j * s * .12) for j in range(9)]
        d.line(pts, fill=(255, 140, 40), width=5, joint='curve')


# ---------------- сюжет: (фон, длительность, функция кадра) ----------------
def sh_walk_in(d, t, T):              # 1. Заид идёт по жаркой улице, весело
    q = t / T; x = lerp(-.1, .45, q) * W * SS
    person(d, 'zaid', x, .92 * H * SS, 1, walk=t * 7.5, look=.3)
    sx, sy = .9 * W * SS, .12 * H * SS
    d.ellipse([sx - 60, sy - 60, sx + 60, sy + 60], fill=(255, 215, 60))
    for k in range(10): a = k * math.pi / 5 + t; d.line([(sx + 75 * math.cos(a), sy + 75 * math.sin(a)), (sx + 105 * math.cos(a), sy + 105 * math.sin(a))], fill=(255, 200, 40), width=10)


def sh_notice(d, t, T):               # 2. замечает котёнка, которому жарко
    kx = .82 * W * SS; fy = .92 * H * SS
    kitten(d, kx, fy, -1, 'lie', t); heat(d, kx, fy - .12 * H * SS, t, 160)
    x = lerp(.45, .55, seg(t, 0, 2)) * W * SS
    walking = t < 2
    m = 'smile' if t < 2.5 else ('o' if t < 5 else 'sad')
    p = person(d, 'zaid', x, fy, 1, walk=t * 7.5 if walking else None, mouth=m, look=1, blink=(int(t * 10) % 40 == 0))
    if t > 2.5: bubble(d, p['head'][0] + 40, p['head'][1] - 120, 70, lambda d, x, y, s: d.text((x, y), '?', fill=INK, font=ImageFont.truetype(FONT, 90), anchor='mm'))
    if t > 5.5: bubble(d, p['head'][0] - 220, p['head'][1] - 140, 80, lambda d, x, y, s: drop(d, x, y - 20, 28))


def well_scene(d, t, T):               # 3. бежит к колодцу, достаёт воду, наливает в миску
    fy = .9 * H * SS; wx = .5 * W * SS; bx = .63 * W * SS
    run = t < 2.5
    x = lerp(1.1, .64, seg(t, 0, 2.5)) * W * SS
    if run:
        person(d, 'zaid', x, fy, -1, walk=t * 11, look=.5); return
    pull = (t - 2.5)
    if pull < 4:                       # тянет верёвку: руки вверх-вниз, ведро поднимается
        k = math.sin(pull * 4)
        by = lerp(.68, .55, pull / 4) * H * SS; beam = (wx, .52 * H * SS)
        p = person(d, 'zaid', x, fy, -1, arms=((150 + 20 * k, 20), (130 - 20 * k, 20)), mouth='smile', look=.2)
        hd = p['hands'][0]
        d.line([beam, (wx, by - 40)], fill=(240, 215, 150), width=8); d.line([beam, hd], fill=(240, 215, 150), width=8)
        d.polygon([(wx - 40, by - 40), (wx + 40, by - 40), (wx + 32, by + 25), (wx - 32, by + 25)], fill=(110, 140, 190), outline=INK, width=3)
        d.ellipse([wx - 40, by - 50, wx + 40, by - 30], fill=(150, 215, 255), outline=INK, width=2)
    elif pull < 7.5:                    # переливает из ведра в миску
        q = (pull - 4) / 3.5; tilt = min(1, q * 2)
        bowl(d, bx - 120, fy, STYLE['zaid']['h'] * H * SS, water=q)
        def bucket(d, c, Hh):
            cx, cy = c; a = -tilt * 1.0
            pts = [(-35, -30), (35, -30), (28, 30), (-28, 30)]
            pts = [(cx + px * math.cos(a) - py * math.sin(a) - 30, cy + px * math.sin(a) + py * math.cos(a)) for px, py in pts]
            d.polygon(pts, fill=(110, 140, 190), outline=INK)
            if tilt > .6:
                for j in range(4): drop(d, bx - 120 + 10 * math.sin(t * 9 + j), cy + 40 + ((t * 300 + j * 50) % 160), 10)
        person(d, 'zaid', x, fy, -1, arms=((70, 30), (60, 30)), carry=bucket, mouth='big')
    else:                                # поднимает миску и бежит обратно
        q = seg(pull, 7.5, 8.3); xx = lerp(x, -.15 * W * SS, seg(pull, 8.3, T - 2.5))
        def carry_bowl(d, c, Hh): bowl(d, c[0], c[1] + 10, Hh)
        person(d, 'zaid', xx if pull > 8.3 else x, fy, -1, crouch=1 - q if pull < 8.3 else 0, walk=t * 9 if pull > 8.3 else None,
               arms=((40, 50), (35, 50)), carry=carry_bowl, mouth='smile')


def give(d, t, T):                     # 4. несёт воду, ставит, котёнок пьёт и оживает
    kx = .8 * W * SS; fy = .92 * H * SS; Hh = STYLE['zaid']['h'] * H * SS; bx = kx - .1 * W * SS
    x = lerp(-.1, .55, seg(t, 0, 3.5)) * W * SS
    if t < 3.5:
        kitten(d, kx, fy, -1, 'lie', t); heat(d, kx, fy - .12 * H * SS, t, 160)
        person(d, 'zaid', x, fy, 1, walk=t * 6, arms=((40, 50), (35, 50)), carry=lambda d, c, Hh: bowl(d, c[0], c[1] + 10, Hh), mouth='smile'); return
    if t < 5:                           # присел, поставил
        q = seg(t, 3.5, 4.5)
        if q >= 1: bowl(d, bx, fy, Hh)
        kitten(d, kx, fy, -1, 'lie', t)
        person(d, 'zaid', x, fy, 1, crouch=q if t < 4.5 else 1 - seg(t, 4.5, 5), arms=((40 + 20 * q, 50), (35 + 20 * q, 50)),
               carry=(lambda d, c, Hh: bowl(d, c[0], c[1] + 10, Hh)) if q < 1 else None, mouth='smile'); return
    bowl(d, bx, fy, Hh, water=max(0, 1 - (t - 6.5) / 5))
    if t < 6.5: st, kxx = 'lie', kx
    elif t < 7.5: st, kxx = 'walk', lerp(kx, bx + .07 * W * SS, seg(t, 6.5, 7.5))
    else: st, kxx = 'drink', bx + .07 * W * SS
    kitten(d, kxx, fy, -1, st, t)
    p = person(d, 'zaid', x, fy, 1, mouth='big' if t > 8 else 'smile', blink=(int(t * 10) % 37 == 0), look=1)
    if t > 9:
        for j in range(3):
            k = (t - 9 + j * .7) % 2.1; heart(d, kxx + 20 * math.sin(k * 4 + j), fy - .15 * H * SS - k * 120, 26 * (1 - k / 3))


def friends(d, t, T):                  # 5. котёнок благодарит, дедушка видит и радуется, свет награды
    fy = .92 * H * SS; x = .5 * W * SS; Hh = STYLE['zaid']['h'] * H * SS
    kx = lerp(.72, .56, seg(t, 0, 1.5)) * W * SS
    bowl(d, .7 * W * SS, fy, Hh, water=0)
    crouch = seg(t, 2, 3) * (1 - seg(t, 6, 6.8))
    p = person(d, 'zaid', x, fy, 1, crouch=crouch, arms=((10 + 60 * crouch, 30 + 20 * math.sin(t * 6) * crouch), (10, 15)), mouth='big', blink=(int(t * 10) % 31 == 0))
    kitten(d, kx, fy, -1, 'walk' if t < 1.5 else 'rub', t)
    gx = lerp(-.12, .28, seg(t, 3.5, 6.5)) * W * SS
    person(d, 'dada', gx, fy, 1, walk=t * 5.5 if 3.5 < t < 6.5 else None, mouth='big' if t > 6.5 else 'smile',
           arms=((10, 15), (10, 15)) if t < 7 else ((60, 60), (10, 15)), blink=(int(t * 10) % 43 == 0))
    if t > 7.5:                          # свет награды поднимается к небу
        for j in range(6):
            k = (t - 7.5 + j * .5) % 3
            star(d, x + (j - 2.5) * 90 + 30 * math.sin(k * 3), fy - Hh - k * 160, 22 * (1 - k / 4))
    for j in range(2):
        k = (t + j) % 2; heart(d, kx + 30, fy - .18 * H * SS - k * 100, 22 * (1 - k / 3))


def ending(d, t, T):                   # 6. вместе уходят, котёнок следом
    fy = .92 * H * SS
    x = lerp(.35, 1.15, t / T) * W * SS
    person(d, 'dada', x - .12 * W * SS, fy, 1, walk=t * 6, mouth='smile')
    person(d, 'zaid', x, fy, 1, walk=t * 7, mouth='smile')
    kitten(d, x - .25 * W * SS, fy, 1, 'walk', t)
    d.ellipse([.9 * W * SS - 60, .12 * H * SS - 60, .9 * W * SS + 60, .12 * H * SS + 60], fill=(255, 215, 60))


SHOTS = [('street_sand', 8, sh_walk_in), ('street_sand', 9, sh_notice), ('well_square', 13.5, well_scene),
         ('street_sand', 13, give), ('street_sand', 9.5, friends), ('street_sand', 5, ending)]
CARD = 7.0   # финальная карточка с хадисом


def card(t):
    img = Image.new('RGB', (W, H)); a = np.linspace(0, 1, H)[:, None]
    top, bot = np.array([255, 214, 120]), np.array([255, 150, 120])
    img = Image.fromarray(((top * (1 - a) + bot * a)[:, None, :].repeat(W, 1)).astype(np.uint8).reshape(H, W, 3))
    d = ImageDraw.Draw(img); f1 = ImageFont.truetype(FONT, 50); f2 = ImageFont.truetype(FONT, 30)
    al = min(1, t / .8)
    c = tuple(int(255 * (1 - al) * 0 + v * al + 255 * (1 - al)) for v in (90, 40, 30))
    d.text((W / 2, H * .36), 'За доброту к каждому', fill=c, font=f1, anchor='mm')
    d.text((W / 2, H * .46), 'живому существу — награда', fill=c, font=f1, anchor='mm')
    d.text((W / 2, H * .6), 'Сахих аль-Бухари, 2363', fill=c, font=f2, anchor='mm')
    for j in range(5): heart(d, W / 2 + (j - 2) * 70, H * .76 + 8 * math.sin(t * 3 + j), 18)
    return img


def sound(total):
    """Звуки мира синтезом (без музыки): ветерок, шаги, хлопок пузыря, вода, лакание, мурлыканье, искорки.
    Когда скачаются звуки Freesound — заменить на agent/assets/sfx."""
    sr = 44100; n = int(total * sr); a = np.zeros(n); rng = np.random.default_rng(1)
    wind = np.convolve(rng.standard_normal(n), np.ones(400) / 400, 'same'); a += wind * .25 * (1 + .5 * np.sin(np.arange(n) / sr * .7))
    def put(t, x, g=1.):
        i = int(t * sr); a[i:i + len(x)] += g * x[:max(0, n - i)]
    def tick(f=180, d=.05):
        k = np.arange(int(d * sr)); return np.sin(2 * np.pi * f * k / sr) * np.exp(-k / (d * sr / 5))
    def noise(d, lp=20):
        x = np.convolve(rng.standard_normal(int(d * sr)), np.ones(lp) / lp, 'same'); return x * np.hanning(len(x))
    def chirp(f0, f1, d):
        k = np.arange(int(d * sr)); return np.sin(2 * np.pi * (f0 + (f1 - f0) * k / len(k) / 2) * k / sr) * np.hanning(len(k))
    t0 = 0
    for bg, T, fn in SHOTS:
        for j in range(int(T * 1.3)):          # птички вдали
            if rng.random() < .25: put(t0 + rng.random() * T, chirp(2500, 3600, .12) * .15)
        name = fn.__name__
        if name in ('sh_walk_in', 'ending'):
            for k in np.arange(.2, T, 60 / 7.5 / 8 * 4): put(t0 + k, tick(120, .06), .5)
        if name == 'sh_notice': put(t0 + 2.5, chirp(500, 900, .12), .6); put(t0 + 5.5, chirp(500, 900, .12), .6)
        if name == 'well_scene':
            for k in np.arange(0, 2.5, .2): put(t0 + k, tick(140, .05), .6)
            for k in np.arange(2.5, 6.5, .4): put(t0 + k, noise(.25, 60), .6)
            put(t0 + 7.3, noise(2.6, 6) * 1.2)
        if name == 'give':
            for k in np.arange(7.5, 12.5, .28): put(t0 + k, chirp(700, 400, .06), .5)
        if name == 'friends':
            k = np.arange(int(4 * sr)); put(t0 + 1.8, np.sin(2 * np.pi * 45 * k / sr) * (.5 + .5 * np.sin(2 * np.pi * 22 * k / sr)) * np.hanning(len(k)) * .5)
            for j in range(10): put(t0 + 7.5 + j * .25, chirp(3000 + 200 * j, 4200, .08), .25)
        t0 += T
    for j in range(8): put(t0 + .3 + j * .2, chirp(2500 + 150 * j, 3800, .1), .2)
    a = a / (np.abs(a).max() + 1e-6) * .6
    with wave.open(f'{OUT}/kitten.wav', 'w') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes((a * 32767).astype(np.int16).tobytes())


def render():
    os.makedirs(OUT, exist_ok=True)
    total = sum(T for _, T, _ in SHOTS) + CARD
    sound(total)
    p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                          '-i', f'{OUT}/kitten.wav', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-shortest',
                          f'{OUT}/kitten60.mp4'], stdin=subprocess.PIPE)
    bgs = {}
    for bg, T, fn in SHOTS:
        if bg not in bgs: bgs[bg] = Image.open(BG.format(bg)).convert('RGB').resize((W * SS, H * SS))
        for i in range(int(T * FPS)):
            t = i / FPS; fr = bgs[bg].copy(); d = ImageDraw.Draw(fr)
            fn(d, t, T)
            fr = fr.resize((W, H), Image.LANCZOS)
            fade = min(1, t * 3, (T - t) * 3)                # мягкая смена кадров
            if fade < 1: fr = Image.blend(Image.new('RGB', (W, H)), fr, max(0, fade))
            p.stdin.write(fr.tobytes())
    for i in range(int(CARD * FPS)): p.stdin.write(card(i / FPS).tobytes())
    p.stdin.close(); p.wait(); print(f'{OUT}/kitten60.mp4', round(total, 1), 'с')


if __name__ == '__main__':
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == 'still':          # кадры-проверка без видео
        for k, (bg, T, fn) in enumerate(SHOTS):
            fr = Image.open(BG.format(bg)).convert('RGB').resize((W * SS, H * SS)); d = ImageDraw.Draw(fr)
            fn(d, float(sys.argv[2]) if len(sys.argv) > 2 else T * .7, T); fr.resize((W // 2, H // 2), Image.LANCZOS).save(f'/tmp/s{k}.jpg')
    else: render()
