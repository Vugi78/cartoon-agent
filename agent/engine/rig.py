"""Скелетные персонажи без черт лица (только две точки).
Части: голова, туловище-одеяние, плечо, предплечье, кисть. Руки ставятся по IK — к предмету."""
import math
from .paint import (OUTLINE, shade, mix, bezier, thick_path, ip, ink_poly, ink_ellipse,
                    ellipse_pts, crescent, star4, patch_blend)
from .motion import Spring


class ReachError(Exception):
    pass


def ik2(S, T, L1, L2, prefer_down=True, facing=None):
    """Двухзвенная IK: плечо S, цель T. Возвращает (локоть, кисть, достаёт ли рука)."""
    dx, dy = T[0] - S[0], T[1] - S[1]
    d0 = math.hypot(dx, dy)
    d = max(abs(L1 - L2) + 1e-3, min(d0, L1 + L2 - 0.5))
    a = math.atan2(dy, dx)
    cb = max(-1.0, min(1.0, (L1 * L1 + d * d - L2 * L2) / (2 * L1 * d)))
    b = math.acos(cb)
    cands = []
    for s in (1, -1):
        e = (S[0] + L1 * math.cos(a + s * b), S[1] + L1 * math.sin(a + s * b))
        cands.append(e)
    if facing is not None:      # анатомия: локоть смотрит назад-вниз, рука сгибается только вперёд
        E = min(cands, key=lambda e: facing * ((e[0] - S[0]) * (T[1] - S[1]) - (e[1] - S[1]) * (T[0] - S[0])))
    else:
        E = max(cands, key=lambda e: e[1]) if prefer_down else min(cands, key=lambda e: e[1])
    H = (S[0] + d * math.cos(a), S[1] + d * math.sin(a))
    return E, H, d0 <= L1 + L2 + 2


class Character:
    def __init__(self, name, height, skin, robe, head='kufi', head_col=(245, 242, 235), child=False, sash=None,
                 springs=None):
        self.name, self.h, self.skin, self.robe = name, height, skin, robe
        self.head, self.head_col, self.child, self.sash = head, head_col, child, sash
        h = height
        self.head_r = h * (0.105 if child else 0.085)
        self.sh_w = h * (0.20 if child else 0.23)
        self.hem_w = h * (0.27 if child else 0.31)
        self.L1, self.L2 = h * 0.17, h * 0.16
        self.sleeve_w = h * 0.075
        sp = springs or {}
        self.hem = Spring(**sp.get('hem', {'k': 70, 'damping': 7}))
        self.scarf = Spring(**sp.get('scarf', {'k': 40, 'damping': 5}))
        self.signature = (name, height, skin, robe, head, head_col, child, sash)

    # ---------- скелет ----------
    def layout(self, x, feet_y, facing, lean, bob, crouch=0.0):
        h = self.h
        bob = bob + crouch * h
        hip = (x, feet_y - 0.45 * h + crouch * h)
        a = lean * facing

        def up(p):
            dx, dy = p[0] - hip[0], p[1] - hip[1]
            return (hip[0] + dx * math.cos(a) - dy * math.sin(a), hip[1] + dx * math.sin(a) + dy * math.cos(a))
        neck_y = feet_y - h + self.head_r * 2.05 + bob
        J = {'hip': hip, 'feet_y': feet_y, 'x': x, 'facing': facing, 'up': up}
        J['neck'] = up((x, neck_y))
        J['head'] = up((x, feet_y - h + self.head_r + bob))
        J['sh_front'] = up((x + facing * self.sh_w * 0.42, neck_y + h * 0.05))
        J['sh_back'] = up((x - facing * self.sh_w * 0.42, neck_y + h * 0.05))
        J['SL'] = up((x - self.sh_w / 2, neck_y + 10)); J['SR'] = up((x + self.sh_w / 2, neck_y + 10))
        return J

    def arm_points(self, J, side, spec):
        S = J['sh_front'] if side == 'front' else J['sh_back']
        f = J['facing']
        if spec[0] == 'ik':
            E, W, ok = ik2(S, spec[1], self.L1, self.L2, facing=f)
        else:
            a1 = math.radians(spec[1]) * f; a2 = math.radians(max(spec[2], spec[1] + 4)) * f   # локоть не гнётся назад
            E = (S[0] + math.sin(a1) * self.L1, S[1] + math.cos(a1) * self.L1)
            W = (E[0] + math.sin(a2) * self.L2, E[1] + math.cos(a2) * self.L2); ok = True
        return S, E, W, ok

    # ---------- части ----------
    def draw_arm(self, d, S, E, W, light_dir, front):
        sw = self.sleeve_w
        col = shade(self.robe, 1.0 if front else 0.84)
        pts = [S] + [(S[0] + (E[0] - S[0]) * k / 6, S[1] + (E[1] - S[1]) * k / 6) for k in range(1, 7)] + \
              [(E[0] + (W[0] - E[0]) * k / 6, E[1] + (W[1] - E[1]) * k / 6) for k in range(1, 7)]
        widths = [sw * (1.05 - 0.15 * i / (len(pts) - 1)) for i in range(len(pts))]
        ink_poly(d, thick_path(pts, widths), col, light_dir, w=6)
        # объём рукава: свет со стороны солнца, тень с другой
        d.line(ip([(x - light_dir * sw * 0.26, y - 2) for x, y in pts[1:-1]]), fill=shade(col, 1.14), width=max(2, int(sw * 0.16)))
        d.line(ip([(x + light_dir * sw * 0.27, y + 2) for x, y in pts[1:-1]]), fill=shade(col, 0.82), width=max(2, int(sw * 0.2)))
        # манжета
        ux, uy = W[0] - E[0], W[1] - E[1]; L = math.hypot(ux, uy) or 1; ux, uy = ux / L, uy / L
        c0 = (W[0] - ux * sw * 0.5, W[1] - uy * sw * 0.5)
        d.polygon(ip(thick_path([c0, W], sw * 0.92)), fill=shade(col, 0.86))
        # кисть: ладонь + большой палец, по направлению предплечья
        hl = self.h * 0.06
        hc = (W[0] + ux * hl * 0.42, W[1] + uy * hl * 0.42)
        ang = math.atan2(uy, ux)
        ink_poly(d, ellipse_pts(hc[0], hc[1], hl * 0.55, hl * 0.4, ang, 18), self.skin, light_dir, w=5)
        nx, ny = -uy, ux
        if ny > 0: nx, ny = -nx, -ny   # большой палец сверху
        th = (hc[0] + nx * hl * 0.32 - ux * hl * 0.05, hc[1] + ny * hl * 0.32 - uy * hl * 0.05)
        ink_poly(d, ellipse_pts(th[0], th[1], hl * 0.28, hl * 0.15, ang - 0.5, 12), shade(self.skin, 1.04), light_dir, w=3)
        d.line(ip([(hc[0] + ux * hl * 0.1 - nx * hl * 0.05, hc[1] + uy * hl * 0.1 - ny * hl * 0.05),
                   (hc[0] + ux * hl * 0.45, hc[1] + uy * hl * 0.45)]), fill=shade(self.skin, 0.8), width=2)  # пальцы
        return hc

    def robe_shape(self, J, hem_dx, t):
        x, feet_y, h = J['x'], J['feet_y'], self.h
        SL, SR = J['SL'], J['SR']
        hem_y = feet_y - h * 0.035
        HL = (x - self.hem_w / 2 + hem_dx, hem_y); HR = (x + self.hem_w / 2 + hem_dx, hem_y)
        n = 14
        Lside = bezier(SL, (SL[0] - self.sh_w * 0.06, SL[1] + h * 0.14), (HL[0] - hem_dx * 0.3, HL[1] - h * 0.22), HL, n)
        Rside = bezier(SR, (SR[0] + self.sh_w * 0.06, SR[1] + h * 0.14), (HR[0] - hem_dx * 0.3, HR[1] - h * 0.22), HR, n)
        topc = bezier(SL, (SL[0] + 6, SL[1] - h * 0.035), (SR[0] - 6, SR[1] - h * 0.035), SR, 8)
        hem = [(HR[0] + (HL[0] - HR[0]) * i / 10, hem_y + 5 * math.sin(i * 1.3 + t * 2.0 + hem_dx * 0.05)) for i in range(11)]
        return topc + Rside[1:] + hem[1:] + Lside[::-1][1:-1], Lside, Rside

    # ---------- кадр ----------
    def draw(self, canvas, d, light, t, dt, x, feet_y, facing=1, lean=0.0, arms=None, look=(0, 0),
             wind=0.0, emote=None, emote_amt=0.0, before_front=None, walk=None, crouch=0.0):
        h = self.h; ld = light.dir
        bob = math.sin(2 * math.pi * t / 3.6 + x * 0.01) * h * 0.004            # дыхание
        if walk is not None:
            bob -= abs(math.sin(walk)) * h * 0.012                               # подъём на каждом шаге
        J = self.layout(x, feet_y, facing, lean, bob, crouch)
        hem_dx_walk = facing * 6 * math.sin(walk * 2) if walk is not None else 0.0
        hem_dx = self.hem.step(-lean * h * 0.35 + wind * 0.6, dt) + hem_dx_walk                 # подол отстаёт и докачивается
        arms = dict(arms or {'front': ('fk', 10, 15), 'back': ('fk', 8, 10)})
        if walk is not None:                                                       # руки качаются в такт шагам
            for side, sg in (('front', 1), ('back', -1)):
                a = arms[side]
                if a[0] == 'fk':
                    sw = sg * facing * math.sin(walk)       # рука качается против ноги своей стороны
                    arms[side] = ('fk', a[1] + 16 * sw, a[2] + 16 * sw + 14 * max(0.0, sw))
            hem_dx_walk = facing * 6 * math.sin(walk * 2)
        else:
            hem_dx_walk = 0.0
        info = {'name': self.name, 'feet_y': feet_y, 'reach_ok': True, 'signature': self.signature,
                'walking': walk is not None}
        # тень на земле
        hr = self.head_r
        sil = [(x - self.hem_w * 0.45, feet_y), (x - self.hem_w / 2, feet_y - h * 0.05), J['SL'],
               (J['head'][0] - hr, J['head'][1]), (J['head'][0], J['head'][1] - hr), (J['head'][0] + hr, J['head'][1]),
               J['SR'], (x + self.hem_w / 2, feet_y - h * 0.05), (x + self.hem_w * 0.45, feet_y)]
        light.cast(canvas, sil, feet_y, blur=12, owner=self.name)
        patch_blend(canvas, ellipse_pts(x + ld * 10, feet_y + 2, self.hem_w * 0.5, 14), (50, 30, 28), 0.45, blur=6)
        # задняя рука
        S, E, W, ok = self.arm_points(J, 'back', arms['back']); info['reach_ok'] &= ok
        info['back'] = self.draw_arm(d, S, E, W, ld, False)
        # сандалии
        for s_ in (-1, 1):
            off = lift = 0.0
            if walk is not None:                                                   # шаг: нога вперёд и вверх
                ph = walk + (0 if s_ < 0 else math.pi)
                off = facing * math.sin(ph) * h * 0.06
                lift = max(0.0, math.cos(ph)) * h * 0.022
            cx_ = x + s_ * self.hem_w * 0.18 + facing * 8 + off
            ink_ellipse(d, [cx_ - h * 0.034, feet_y - h * 0.02 - lift, cx_ + h * 0.034, feet_y + h * 0.007 - lift], (90, 58, 36), ld, w=4)
        # одеяние
        poly, Ls, Rs = self.robe_shape(J, hem_dx, t)
        ink_poly(d, poly, self.robe, ld, w=8)
        shadow_side, lit_side = (Rs, Ls) if ld > 0 else (Ls, Rs)
        inner = [(p[0] - ld * 0.34 * abs(Rs[i][0] - Ls[i][0]), p[1]) for i, p in enumerate(shadow_side)]
        d.polygon(ip(shadow_side + inner[::-1]), fill=shade(self.robe, 0.85))
        d.line(ip([(p[0] + ld * 7, p[1]) for p in lit_side[1:-1]]), fill=shade(self.robe, 1.12), width=6)   # контровой свет
        for k in (-0.22, 0.04, 0.27):                                              # складки ткани
            i0 = 3
            top = (Ls[i0][0] + (Rs[i0][0] - Ls[i0][0]) * (0.5 + k), Ls[i0][1])
            bot = (Ls[-1][0] + (Rs[-1][0] - Ls[-1][0]) * (0.5 + k * 1.15), Ls[-1][1] - 8)
            fold = bezier(top, (top[0], top[1] + h * 0.15), (bot[0] - hem_dx * 0.6, bot[1] - h * 0.15), bot, 12)
            d.polygon(ip(thick_path(fold, [1.5 + 4 * i / 12 for i in range(13)])), fill=shade(self.robe, 0.76))
        if self.sash:
            i = 5
            band = [Ls[i], Rs[i], Rs[i + 1], Ls[i + 1]]
            ink_poly(d, band, self.sash, ld, w=3)
        # шея и голова
        hx, hy = J['head']
        nk = J['neck']
        d.polygon(ip([(nk[0] - hr * 0.35, hy + hr * 0.5), (nk[0] + hr * 0.35, hy + hr * 0.5), (nk[0] + hr * 0.38, nk[1] + 14), (nk[0] - hr * 0.38, nk[1] + 14)]),
                  fill=shade(self.skin, 0.82))
        if self.head == 'hijab':
            sway = self.scarf.step(wind * 1.4 - lean * 40, dt)
            tail = [(hx - facing * hr * 0.9, hy - hr * 0.2), (hx - facing * hr * 1.25, hy + hr * 0.9),
                    (hx - facing * hr * 1.35 + sway, hy + hr * 2.4)]
            tp = bezier(tail[0], tail[1], tail[1], tail[2], 10)
            ink_poly(d, thick_path(tp, [hr * (0.55 - 0.35 * i / 10) for i in range(11)]), shade(self.head_col, 0.9), ld, w=5)
        ink_ellipse(d, [hx - hr, hy - hr, hx + hr, hy + hr], self.skin, ld, w=7)
        crescent(canvas, hx, hy, hr, ld * hr * 0.42, shade(self.skin, 0.84), 0.9)
        if self.head == 'kufi':
            d.chord([hx - hr * 0.98, hy - hr * 1.08, hx + hr * 0.98, hy + hr * 0.25], 180, 360, fill=self.head_col, outline=OUTLINE, width=3)
            for k in range(-3, 4):
                d.ellipse([hx + k * hr * 0.22 - 3, hy - hr * 0.48 - 3, hx + k * hr * 0.22 + 3, hy - hr * 0.48 + 3], fill=shade(self.head_col, 0.8))
            d.arc([hx - hr * 0.98, hy - hr * 0.62, hx + hr * 0.98, hy - hr * 0.3], 180, 360, fill=shade(self.head_col, 0.8), width=3)
        elif self.head == 'hijab':
            hp = [(hx - hr * 1.22, hy + hr * 0.25), (hx - hr * 1.12, hy - hr * 0.9), (hx, hy - hr * 1.3),
                  (hx + hr * 1.12, hy - hr * 0.9), (hx + hr * 1.22, hy + hr * 0.25),
                  (J['SR'][0] + 4, J['SR'][1] + h * 0.06), (J['SL'][0] - 4, J['SL'][1] + h * 0.06)]
            ink_poly(d, hp, self.head_col, ld, w=6)
            d.polygon(ip([(p[0] + ld * hr * 0.25, p[1]) for p in hp[3:6]] + [(J['SR'][0] - hr * 0.4, J['SR'][1] + h * 0.06)]), fill=shade(self.head_col, 0.88))
            d.ellipse([hx - hr * 0.76 + facing * hr * 0.12, hy - hr * 0.7, hx + hr * 0.76 + facing * hr * 0.12, hy + hr * 0.8],
                      fill=self.skin, outline=shade(self.head_col, 0.7), width=3)
        # две точки вместо лица (небольшой сдвиг по направлению взгляда)
        fx = hx + facing * hr * 0.28 + look[0] * hr * 0.12
        fy = hy - hr * 0.05 + look[1] * hr * 0.12
        dr = max(5, hr * 0.075)
        for s_ in (-1, 1):
            px = fx + s_ * hr * 0.27
            d.ellipse([px - dr, fy - dr, px + dr, fy + dr], fill=(43, 30, 26))
        info['head_bbox'] = (hx - hr * 1.3, hy - hr * 1.35, hx + hr * 1.3, hy + hr)
        # предмет в руках (рисуется между телом и передней рукой)
        if before_front:
            before_front(canvas, d)
        S, E, W, ok = self.arm_points(J, 'front', arms['front']); info['reach_ok'] &= ok
        info['front'] = self.draw_arm(d, S, E, W, ld, True)
        # значки эмоций вместо мимики
        if emote and emote_amt > 0.02:
            r = hr * 0.32 * emote_amt
            bx = hx + facing * hr * 1.35; by = hy - hr * 1.05
            if emote == 'joy':
                for (ox, oy, k) in ((0, 0, 1.0), (facing * hr * 0.45, hr * 0.38, 0.65), (-facing * hr * 0.15, -hr * 0.5, 0.55)):
                    star4(d, bx + ox, by + oy, r * k * 1.4, (255, 214, 90))
            elif emote == 'drop':
                d.polygon(ip([(bx, by - r * 1.6), (bx + r, by), (bx, by + r), (bx - r, by)]), fill=(150, 205, 240), outline=OUTLINE)
            elif emote == 'think':
                for k, rr in enumerate((0.35, 0.55, 1.0)):
                    cx_, cy_ = bx + facing * k * hr * 0.4, by - k * hr * 0.35
                    d.ellipse([cx_ - r * rr * 1.3, cy_ - r * rr, cx_ + r * rr * 1.3, cy_ + r * rr], fill=(250, 250, 250), outline=OUTLINE, width=3)
        return info, d
