"""Персонажи точно по образцу владельца канала (agent/rules/characters.yaml):
анфас, большая круглая голова (r=0.16h), короткая шея, короткое скруглённое тело, тонкие руки из углов плеч,
маленькие круглые кисти, длинные прямые ноги-«трубочки», овальная тёмная обувь, ровный тёмно-синий контур.
Ходьба как в образце: ноги «ножницами» от бедра, рука со стороны движения выносится в сторону.
Меняется только одежда (кафтан/туника/платье, куфия/хиджаб). Лицо — только две точки.
Интерфейс draw() совпадает с rig.Character."""
import math
from .paint import shade, ip, ellipse_pts, star4, patch_blend
from .motion import Spring

NAVY = (34, 38, 60)


def _ik(S, T, L1, L2, pick):
    dx, dy = T[0] - S[0], T[1] - S[1]
    d0 = math.hypot(dx, dy); dd = max(abs(L1 - L2) + 1e-3, min(d0, L1 + L2 - 0.5))
    a = math.atan2(dy, dx); b = math.acos(max(-1, min(1, (L1 * L1 + dd * dd - L2 * L2) / (2 * L1 * dd))))
    cands = [(S[0] + L1 * math.cos(a + k * b), S[1] + L1 * math.sin(a + k * b)) for k in (1, -1)]
    E = pick(cands, dx, dy)
    return E, (S[0] + dd * math.cos(a), S[1] + dd * math.sin(a)), d0 <= L1 + L2 + 2


class ToonCharacter:
    # пропорции образца (доли полного роста h, от низа обуви)
    P = dict(head_r=0.16, head_cy=0.765, neck_w=0.085, torso_top=0.635, torso_bot=0.33, torso_w=0.33, corner=0.06,
             leg_len=0.30, leg_w=0.088, leg_gap=0.052, shoe_w=0.13, shoe_h=0.05, arm_w=0.062, upper=0.13, fore=0.13,
             hand_r=0.044, line=0.015)

    def __init__(self, name, height, skin, robe, head='kufi', head_col=(245, 242, 235), child=False, sash=None,
                 springs=None, garment=None, pants=(40, 46, 74), shoes=(38, 36, 46)):
        self.name, self.h, self.skin, self.robe = name, height, skin, robe
        self.head, self.head_col, self.child, self.sash = head, head_col, child, sash
        self.garment = garment or ('dress' if head == 'hijab' else ('tunic' if child else 'thobe'))
        self.pants, self.shoes = pants, shoes
        P = self.P; h = height
        self.head_r = h * P['head_r']
        self.L1, self.L2 = h * P['upper'], h * P['fore']
        self.lw = max(4, int(h * P['line']))
        sp = springs or {}
        self.hem = Spring(**sp.get('hem', {'k': 70, 'damping': 7}))
        self.scarf = Spring(**sp.get('scarf', {'k': 40, 'damping': 5}))
        self.signature = (name, height, skin, robe, head, head_col, self.garment)

    # ---------- примитивы ----------
    def _tube(self, d, pts, w, fill):
        """трубка с круглыми концами и ровным контуром (руки, ноги)"""
        for color, extra in ((NAVY, 2 * self.lw), (fill, 0)):
            d.line(ip(pts), fill=color, width=int(w + extra), joint='curve')
            for p in (pts[0], pts[-1]):
                r = (w + extra) / 2
                d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=color)

    def _arm(self, d, S, E, W):
        self._tube(d, [S, E, W], self.h * self.P['arm_w'], self.robe)
        r = self.h * self.P['hand_r']
        d.ellipse([W[0] - r, W[1] - r, W[0] + r, W[1] + r], fill=self.skin, outline=NAVY, width=self.lw)
        return W

    def _arm_points(self, S, spec, side):
        """side=-1 левая на экране, +1 правая. fk: (угол плеча наружу от вертикали, угол предплечья);
        ik: кисть в точку, локоть вниз-наружу. Проверка: локоть не выворачивается внутрь, не задран при опущенной кисти."""
        L1, L2 = self.L1, self.L2
        if spec[0] == 'ik':
            def pick(cands, dx, dy):
                def outer(e):
                    return side * ((e[0] - S[0]) * dy - (e[1] - S[1]) * dx) * (1 if dy >= 0 else -1)
                good = [e for e in cands if outer(e) >= 0 and e[1] >= S[1] - 0.02 * self.h]
                return max(good or cands, key=lambda e: (e[1] - S[1]) + 0.6 * side * (e[0] - S[0]))
            E, W, ok = _ik(S, spec[1], L1, L2, pick)
        else:
            a1 = math.radians(spec[1]); a2 = math.radians(max(spec[2], spec[1]))
            E = (S[0] + side * math.sin(a1) * L1, S[1] + math.cos(a1) * L1)
            W = (E[0] + side * math.sin(a2) * L2, E[1] + math.cos(a2) * L2); ok = True
        vx, vy = W[0] - S[0], W[1] - S[1]; n = math.hypot(vx, vy) or 1
        out = side * ((E[0] - S[0]) * vy - (E[1] - S[1]) * vx) / n * (1 if vy >= 0 else -1)
        bend_ok = out >= -0.02 * self.h or n > (L1 + L2) * 0.97 or W[1] < E[1]
        if W[1] > S[1] + 0.05 * self.h and E[1] < S[1] - 0.02 * self.h:
            bend_ok = False
        self._elbow_ok = self._elbow_ok and bend_ok
        return S, E, W, ok

    # ---------- кадр ----------
    def draw(self, canvas, d, light, t, dt, x, feet_y, facing=1, lean=0.0, arms=None, look=(0, 0),
             wind=0.0, emote=None, emote_amt=0.0, before_front=None, walk=None, crouch=0.0):
        P, h, lw, f = self.P, self.h, self.lw, facing
        self._elbow_ok = True
        info = {'name': self.name, 'feet_y': feet_y, 'reach_ok': True, 'signature': self.signature,
                'walking': walk is not None}
        # ноги: «ножницы» от бедра, ступни на земле; приседание сгибает колени наружу
        swing = 0.36 * math.sin(walk) if walk is not None else 0.0
        Lleg = P['leg_len'] * h
        drop = crouch * h * 0.18 + Lleg * (1 - math.cos(swing))
        bob = math.sin(2 * math.pi * t / 3.6 + x * 0.01) * h * 0.004 if walk is None else 0.0
        hip_y = feet_y - P['shoe_h'] * h * 0.55 - Lleg + drop + bob
        a = lean * f

        def up(px, py):                                            # наклон корпуса вокруг таза
            dx, dy = px - x, py - hip_y
            return (x + dx * math.cos(a) - dy * math.sin(a), hip_y + dx * math.sin(a) + dy * math.cos(a))

        top = hip_y - (P['torso_top'] - P['torso_bot']) * h
        hc = up(x, hip_y - (P['head_cy'] - P['torso_bot']) * h)
        hr = self.head_r
        # тени
        sil = [(x - 0.17 * h, feet_y), up(x - 0.17 * h, top), (hc[0] - hr, hc[1]), (hc[0], hc[1] - hr),
               (hc[0] + hr, hc[1]), up(x + 0.17 * h, top), (x + 0.17 * h, feet_y)]
        light.cast(canvas, sil, feet_y, blur=12, owner=self.name)
        patch_blend(canvas, ellipse_pts(x, feet_y + 3, 0.21 * h, 0.03 * h), (60, 40, 35), 0.33, blur=4)
        # ноги и обувь
        lw_leg = P['leg_w'] * h
        for s in (-1, 1):
            hip = (x + s * P['leg_gap'] * h, hip_y)
            th = swing * (1 if s == f else -1)
            foot = (hip[0] + math.sin(th) * Lleg * 0.98 + s * crouch * h * 0.015,
                    feet_y - P['shoe_h'] * h * 0.55)
            knee, _, _ = _ik(hip, foot, Lleg / 2, Lleg / 2, lambda c, dx, dy: max(c, key=lambda e: s * (e[0] - hip[0])))
            self._tube(d, [hip, knee, foot], lw_leg, self.pants)
            sw, shh = P['shoe_w'] * h / 2, P['shoe_h'] * h / 2
            cx = foot[0] + s * 0.012 * h
            d.ellipse([cx - sw, feet_y - 2 * shh, cx + sw, feet_y], fill=self.shoes, outline=NAVY, width=lw)
        # тело и одежда
        w2, cr = P['torso_w'] * h / 2, P['corner'] * h
        hem_dx = self.hem.step(-lean * h * 0.3 + wind * 0.6, dt)
        if self.garment == 'tunic':
            bot = hip_y + 0.05 * h; wb = w2
        else:                                                     # кафтан и платье — до голени
            bot = feet_y - (0.13 if self.garment == 'thobe' else 0.10) * h; wb = w2 * 1.12
        body = []
        for k in range(9):                                        # скруглённые плечи
            ang = math.pi + k * math.pi / 16
            body.append(up(x - w2 + cr + cr * math.cos(ang), top + cr + cr * math.sin(ang)))
        for k in range(9):
            ang = 1.5 * math.pi + k * math.pi / 16
            body.append(up(x + w2 - cr + cr * math.cos(ang), top + cr + cr * math.sin(ang)))
        rb = cr * 0.6                                             # скруглённый низ
        body += [(x + wb + hem_dx, bot - rb), (x + wb - rb + hem_dx, bot), (x - wb + rb + hem_dx, bot), (x - wb + hem_dx, bot - rb)]
        # шея
        nw = P['neck_w'] * h / 2
        neck = [up(x - nw, top - 0.06 * h), up(x + nw, top - 0.06 * h), up(x + nw, top + 0.02 * h), up(x - nw, top + 0.02 * h)]
        d.polygon(ip(neck), fill=self.skin, outline=NAVY, width=lw)
        d.polygon(ip(body), fill=self.robe, outline=NAVY, width=lw)
        # детали одежды
        d.polygon(ip([up(x - nw * 1.1, top), up(x + nw * 1.1, top), up(x, top + 0.05 * h)]), fill=shade(self.robe, 0.8))
        d.line(ip([up(x, top + 0.05 * h), up(x, top + 0.15 * h)]), fill=shade(self.robe, 0.8), width=max(3, lw - 1))
        if self.sash:
            by = hip_y - 0.03 * h
            d.rounded_rectangle([x - w2 - lw / 2, by - 0.02 * h, x + w2 + lw / 2, by + 0.02 * h], radius=int(0.01 * h),
                                fill=self.sash, outline=NAVY, width=lw)
        d.line(ip([(x - wb + lw + hem_dx, bot - 0.028 * h), (x + wb - lw + hem_dx, bot - 0.028 * h)]),
               fill=shade(self.robe, 0.85), width=max(3, lw - 1))
        # руки: как в образце — висят вдоль тела, при ходьбе рука со стороны движения выносится в сторону
        sh_front = up(x + f * (w2 - cr * 0.55), top + cr * 0.75)
        sh_back = up(x - f * (w2 - cr * 0.55), top + cr * 0.75)
        arms = dict(arms or {'front': ('fk', 7, 9), 'back': ('fk', 7, 9)})
        if walk is None:
            sway = 1.5 * math.sin(2 * math.pi * t / 3.6 + x * 0.01)
            for k in arms:
                if arms[k][0] == 'fk':
                    arms[k] = ('fk', arms[k][1] + sway, arms[k][2] + sway)
        else:
            sw = 0.5 + 0.5 * math.sin(walk)
            if arms['front'][0] == 'fk':
                arms['front'] = ('fk', arms['front'][1] + 12 + 50 * sw, arms['front'][2] + 20 + 50 * sw)
            if arms['back'][0] == 'fk':
                arms['back'] = ('fk', arms['back'][1] + 4 * (1 - sw), arms['back'][2] + 4 * (1 - sw))
        S, E, W, ok = self._arm_points(sh_back, arms['back'], -f); info['reach_ok'] &= ok
        info['back'] = self._arm(d, S, E, W)
        # голова
        if self.head == 'hijab':
            sway_s = self.scarf.step(wind * 1.4 - lean * 40, dt)
            cx = hc[0] + sway_s * 0.15
            d.chord([cx - hr * 1.18, hc[1] - hr * 0.1, cx + hr * 1.18, hc[1] + hr * 1.75], 0, 180,
                    fill=shade(self.head_col, 0.92), outline=NAVY, width=lw)
            d.ellipse([hc[0] - hr * 1.13, hc[1] - hr * 1.13, hc[0] + hr * 1.13, hc[1] + hr * 1.13], fill=self.head_col, outline=NAVY, width=lw)
            fr = hr * 0.82
            d.ellipse([hc[0] - fr, hc[1] - fr * 0.9, hc[0] + fr, hc[1] + fr * 1.02], fill=self.skin, outline=NAVY, width=max(3, lw - 2))
        else:
            d.ellipse([hc[0] - hr, hc[1] - hr, hc[0] + hr, hc[1] + hr], fill=self.skin, outline=NAVY, width=lw)
            if self.head == 'kufi':
                d.chord([hc[0] - hr * 1.02, hc[1] - hr * 1.1, hc[0] + hr * 1.02, hc[1] + hr * 0.12], 180, 360,
                        fill=self.head_col, outline=NAVY, width=lw)
                for k in range(-3, 4):
                    px, py = hc[0] + k * hr * 0.24, hc[1] - hr * 0.55
                    d.ellipse([px - 3, py - 3, px + 3, py + 3], fill=shade(self.head_col, 0.82))
        # лицо: только две точки (глаза образца), чуть смещены по взгляду
        fx_ = hc[0] + f * hr * 0.08 + look[0] * hr * 0.08
        fy_ = hc[1] + hr * 0.12 + look[1] * hr * 0.08
        dr = max(5, hr * 0.08)
        for s in (-1, 1):
            px = fx_ + s * hr * 0.3
            d.ellipse([px - dr, fy_ - dr, px + dr, fy_ + dr], fill=NAVY)
        info['head_bbox'] = (hc[0] - hr * 1.15, hc[1] - hr * 1.15, hc[0] + hr * 1.15, hc[1] + hr)
        if before_front:
            before_front(canvas, d)
        S, E, W, ok = self._arm_points(sh_front, arms['front'], f); info['reach_ok'] &= ok
        info['front'] = self._arm(d, S, E, W)
        info['elbow_ok'] = self._elbow_ok
        if emote and emote_amt > 0.02:
            r = hr * 0.3 * emote_amt; bx = hc[0] + f * hr * 1.3; by = hc[1] - hr * 1.0
            if emote == 'joy':
                for ox, oy, k in ((0, 0, 1.0), (f * hr * 0.45, hr * 0.38, 0.65), (-f * hr * 0.15, -hr * 0.5, 0.55)):
                    star4(d, bx + ox, by + oy, r * k * 1.4, (255, 214, 90))
        return info, d
