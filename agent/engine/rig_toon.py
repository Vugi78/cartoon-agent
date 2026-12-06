"""Персонажи в стиле владельца канала: большая круглая голова, ровный толстый контур, плоские цвета,
руки-«трубочки», круглые кисти, отдельные ноги, округлая обувь. Лицо — только две точки.
Интерфейс draw() совпадает с rig.Character, поэтому сцены работают с любым стилем."""
import math
from PIL import ImageDraw
from .rig import ik2
from .paint import shade, ip, ellipse_pts, star4, patch_blend
from .motion import Spring

NAVY = (36, 40, 62)


class ToonCharacter:
    def __init__(self, name, height, skin, robe, head='kufi', head_col=(245, 242, 235), child=False, sash=None,
                 springs=None, garment=None, pants=(52, 58, 84), shoes=(44, 40, 52)):
        self.name, self.h, self.skin, self.robe = name, height, skin, robe
        self.head, self.head_col, self.child, self.sash = head, head_col, child, sash
        self.garment = garment or ('dress' if head == 'hijab' else ('tunic' if child else 'thobe'))
        self.pants, self.shoes = pants, shoes
        h = height
        self.head_r = h * 0.16
        self.L1 = self.L2 = h * 0.15
        self.lw = max(4, int(h * 0.011))
        sp = springs or {}
        self.hem = Spring(**sp.get('hem', {'k': 70, 'damping': 7}))
        self.scarf = Spring(**sp.get('scarf', {'k': 40, 'damping': 5}))
        self.signature = (name, height, skin, robe, head, head_col, self.garment)

    # ---------- части ----------
    def _capsule(self, d, a, b, w, fill):
        d.line(ip([a, b]), fill=NAVY, width=int(w + 2 * self.lw))
        for p in (a, b):
            r = w / 2 + self.lw
            d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=NAVY)
        d.line(ip([a, b]), fill=fill, width=int(w))
        for p in (a, b):
            r = w / 2
            d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=fill)

    def _arm(self, d, S, E, W, front):
        col = self.robe if front else shade(self.robe, 0.9)
        w = self.h * 0.075
        for color, extra in ((NAVY, 2 * self.lw), (col, 0)):
            d.line(ip([S, E, W]), fill=color, width=int(w + extra), joint='curve')
            for p in (S, E, W):
                r = (w + extra) / 2
                d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=color)
        hr = self.h * 0.042
        d.ellipse([W[0] - hr, W[1] - hr, W[0] + hr, W[1] + hr], fill=self.skin, outline=NAVY, width=self.lw)
        return W

    def _arm_points(self, S, spec, facing):
        if spec[0] == 'ik':
            E, W, ok = ik2(S, spec[1], self.L1, self.L2, facing=facing)
        else:
            a1, a2 = math.radians(spec[1]) * facing, math.radians(max(spec[2], spec[1] + 4)) * facing   # локоть не гнётся назад
            E = (S[0] + math.sin(a1) * self.L1, S[1] + math.cos(a1) * self.L1)
            W = (E[0] + math.sin(a2) * self.L2, E[1] + math.cos(a2) * self.L2); ok = True
        cross = (E[0] - S[0]) * (W[1] - S[1]) - (E[1] - S[1]) * (W[0] - S[0])
        bend_ok = facing * cross <= 1e-6 or math.hypot(W[0] - S[0], W[1] - S[1]) > (self.L1 + self.L2) * 0.97
        # локоть не задирается вбок, когда кисть ниже плеча (рука висит естественно)
        up_ang = math.degrees(math.atan2(abs(E[0] - S[0]), max(1e-6, E[1] - S[1]))) if E[1] > S[1] else 90.0
        if W[1] > S[1] + 0.05 * self.h and up_ang > 60 and spec[0] == 'ik':
            bend_ok = False
        self._elbow_ok = getattr(self, '_elbow_ok', True) and bend_ok
        return S, E, W, ok

    # ---------- кадр ----------
    def draw(self, canvas, d, light, t, dt, x, feet_y, facing=1, lean=0.0, arms=None, look=(0, 0),
             wind=0.0, emote=None, emote_amt=0.0, before_front=None, walk=None, crouch=0.0):
        h, lw, f = self.h, self.lw, facing
        bob = math.sin(2 * math.pi * t / 3.6 + x * 0.01) * h * 0.004
        if walk is not None:
            bob -= abs(math.sin(walk)) * h * 0.014
        drop = crouch * h
        hip_y = feet_y - 0.36 * h + drop + bob
        a = lean * f

        def up(px, py):                                    # наклон корпуса вокруг таза
            dx, dy = px - x, py - hip_y
            return (x + dx * math.cos(a) - dy * math.sin(a), hip_y + dx * math.sin(a) + dy * math.cos(a))
        hc = up(x, feet_y - h + self.head_r + drop + bob)
        sy = feet_y - 0.70 * h + drop + bob
        shL, shR = up(x - 0.17 * h, sy), up(x + 0.17 * h, sy)
        sh_front = up(x + f * 0.15 * h, sy + 0.05 * h); sh_back = up(x - f * 0.15 * h, sy + 0.05 * h)
        arms = dict(arms or {'front': ('fk', 8, 12), 'back': ('fk', 6, 10)})
        if walk is not None:
            for side, sg in (('front', 1), ('back', -1)):
                if arms[side][0] == 'fk':
                    sw = sg * f * math.sin(walk)      # рука качается против ноги своей стороны
                    arms[side] = ('fk', arms[side][1] + 20 * sw, arms[side][2] + 20 * sw + 16 * max(0.0, sw))
        self._elbow_ok = True
        info = {'name': self.name, 'feet_y': feet_y, 'reach_ok': True, 'signature': self.signature, 'walking': walk is not None}
        # тени: от солнца и контактная
        hr = self.head_r
        sil = [(x - 0.17 * h, feet_y), shL, (hc[0] - hr, hc[1]), (hc[0], hc[1] - hr), (hc[0] + hr, hc[1]), shR, (x + 0.17 * h, feet_y)]
        light.cast(canvas, sil, feet_y, blur=12, owner=self.name)
        patch_blend(canvas, ellipse_pts(x, feet_y + 4, 0.2 * h, 0.028 * h), (60, 40, 35), 0.35, blur=4)
        # ноги и обувь
        legs = []
        for s in (-1, 1):
            off = lift = 0.0
            if walk is not None:
                ph = walk + (0 if s < 0 else math.pi)
                off = f * math.sin(ph) * h * 0.07; lift = max(0.0, math.cos(ph)) * h * 0.03
            fx = x + s * 0.07 * h + off
            legs.append((fx, lift, s))
        hem_dx = self.hem.step(-lean * h * 0.3 + wind * 0.6, dt) + (f * 5 * math.sin(walk * 2) if walk is not None else 0)
        for fx, lift, s in sorted(legs, key=lambda l: -l[2] * f):
            if self.garment == 'tunic':
                knee_y = hip_y + (feet_y - hip_y) * 0.5 - drop * 0.5
                self._capsule(d, (x + s * 0.06 * h, hip_y), (fx, feet_y - 0.05 * h - lift), h * 0.085, self.pants)
            sw, shh = 0.065 * h, 0.032 * h
            d.rounded_rectangle([fx - sw + f * 0.02 * h, feet_y - 2 * shh - lift, fx + sw + f * 0.02 * h, feet_y - lift],
                                radius=int(shh), fill=self.shoes, outline=NAVY, width=lw)
        # задняя рука
        S, E, W, ok = self._arm_points(sh_back, arms['back'], f); info['reach_ok'] &= ok
        info['back'] = self._arm(d, S, E, W, False)
        # одежда: округлое тело
        hem_y = hip_y + 0.16 * h if self.garment == 'tunic' else feet_y - 0.06 * h
        HL, HR = (x - 0.19 * h + hem_dx, hem_y), (x + 0.19 * h + hem_dx, hem_y)
        r_sh = 0.07 * h
        arcL = [(shL[0] + r_sh - r_sh * math.cos(k * math.pi / 16), shL[1] + r_sh - r_sh * math.sin(k * math.pi / 16)) for k in range(9)]
        arcR = [(shR[0] - r_sh + r_sh * math.cos((8 - k) * math.pi / 16), shR[1] + r_sh - r_sh * math.sin((8 - k) * math.pi / 16)) for k in range(9)]
        body = [HL] + arcL + arcR + [HR]
        d.polygon(ip(body), fill=self.robe, outline=NAVY, width=lw)
        # детали одежды: планка, пояс, кайма
        mid_top = up(x, sy + 0.02 * h)
        d.line(ip([mid_top, (mid_top[0], mid_top[1] + 0.14 * h)]), fill=shade(self.robe, 0.82), width=max(3, lw - 1))
        if self.sash:
            by = hip_y - 0.02 * h
            d.rounded_rectangle([x - 0.185 * h, by - 0.022 * h, x + 0.185 * h, by + 0.022 * h], radius=int(0.01 * h), fill=self.sash, outline=NAVY, width=lw)
        d.line(ip([(HL[0] + lw, hem_y - 0.03 * h), (HR[0] - lw, hem_y - 0.03 * h)]), fill=shade(self.robe, 0.85), width=max(3, lw - 1))
        # шея скрыта головой; хвост хиджаба — за головой
        if self.head == 'hijab':
            sway = self.scarf.step(wind * 1.4 - lean * 40, dt)
            tail = [(hc[0] - f * hr * 0.8, hc[1]), (hc[0] - f * hr * 1.05 + sway * .6, hc[1] + hr * 1.3), (hc[0] - f * hr * 0.55 + sway, hc[1] + hr * 1.5)]
            d.polygon(ip(tail + [(hc[0] - f * hr * 0.3, hc[1] + hr * 0.6)]), fill=shade(self.head_col, 0.92), outline=NAVY, width=lw)
            d.ellipse([hc[0] - hr * 1.12, hc[1] - hr * 1.12, hc[0] + hr * 1.12, hc[1] + hr * 1.08], fill=self.head_col, outline=NAVY, width=lw)
            d.pieslice([hc[0] - hr * 1.12, hc[1] - hr * 0.2, hc[0] + hr * 1.12, hc[1] + hr * 1.35], 0, 180, fill=self.head_col)
            fr = hr * 0.78
            d.ellipse([hc[0] - fr + f * hr * 0.08, hc[1] - fr * 0.92, hc[0] + fr + f * hr * 0.08, hc[1] + fr * 1.0], fill=self.skin, outline=NAVY, width=max(3, lw - 2))
        else:
            d.ellipse([hc[0] - hr, hc[1] - hr, hc[0] + hr, hc[1] + hr], fill=self.skin, outline=NAVY, width=lw)
            if self.head == 'kufi':
                d.chord([hc[0] - hr * 0.96, hc[1] - hr * 1.06, hc[0] + hr * 0.96, hc[1] + hr * 0.15], 180, 360, fill=self.head_col, outline=NAVY, width=lw)
                for k in range(-3, 4):
                    d.ellipse([hc[0] + k * hr * 0.22 - 3, hc[1] - hr * 0.52 - 3, hc[0] + k * hr * 0.22 + 3, hc[1] - hr * 0.52 + 3], fill=shade(self.head_col, 0.82))
        # лицо: только две точки
        fx_ = hc[0] + f * hr * 0.22 + look[0] * hr * 0.1
        fy_ = hc[1] + hr * 0.05 + look[1] * hr * 0.1
        dr = max(5, hr * 0.07)
        for s in (-1, 1):
            px = fx_ + s * hr * 0.19
            d.ellipse([px - dr, fy_ - dr, px + dr, fy_ + dr], fill=NAVY)
        info['head_bbox'] = (hc[0] - hr * 1.15, hc[1] - hr * 1.15, hc[0] + hr * 1.15, hc[1] + hr)
        if before_front:
            before_front(canvas, d)
        S, E, W, ok = self._arm_points(sh_front, arms['front'], f); info['reach_ok'] &= ok
        info['front'] = self._arm(d, S, E, W, True)
        info['elbow_ok'] = self._elbow_ok
        if emote and emote_amt > 0.02:
            r = hr * 0.3 * emote_amt; bx = hc[0] + f * hr * 1.3; by = hc[1] - hr * 1.0
            if emote == 'joy':
                for ox, oy, k in ((0, 0, 1.0), (f * hr * 0.45, hr * 0.38, 0.65), (-f * hr * 0.15, -hr * 0.5, 0.55)):
                    star4(d, bx + ox, by + oy, r * k * 1.4, (255, 214, 90))
        return info, d
