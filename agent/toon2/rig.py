"""toon2 — кукольная (cut-out) анимация: герой = части тела на скелете.
Руки и ноги ставятся обратной кинематикой (IK) в целевые точки, поэтому контакт с предметами и землёй
получается по построению, а не подгонкой картинок. Кадр рисуется заново каждый раз — мигания нет.
Вид сбоку, герой смотрит вправо (face=+1) или влево (face=-1). Экранные координаты: y вниз."""
import math
from dataclasses import dataclass, field
from PIL import Image, ImageDraw

SS = 2  # суперсэмплинг для сглаженных линий


def ik2(S, T, L1, L2, bend):
    """Двухзвенная IK: от S к T, длины L1, L2. bend=+1/-1 — в какую сторону сгиб (по часовой/против).
    Возвращает (локоть/колено, конечная точка, достаёт_ли)."""
    dx, dy = T[0] - S[0], T[1] - S[1]
    d = math.hypot(dx, dy); reach = d <= L1 + L2 - 1e-6
    d = max(1e-6, min(d, L1 + L2 - 1e-6), abs(L1 - L2) + 1e-6)
    a = math.atan2(dy, dx)
    c = (L1 * L1 + d * d - L2 * L2) / (2 * L1 * d)
    b = math.acos(max(-1, min(1, c)))
    ang = a - bend * b
    J = (S[0] + L1 * math.cos(ang), S[1] + L1 * math.sin(ang))
    ang2 = math.atan2(T[1] - J[1], T[0] - J[0]) if reach else a
    E = (J[0] + L2 * math.cos(ang2), J[1] + L2 * math.sin(ang2)) if not reach else T
    if not reach:
        J = (S[0] + L1 * math.cos(a), S[1] + L1 * math.sin(a)); E = (S[0] + (L1 + L2) * math.cos(a), S[1] + (L1 + L2) * math.sin(a))
    return J, E, reach


@dataclass
class Style:
    skin: tuple = (214, 152, 108)
    line: tuple = (48, 36, 30)
    top: tuple = (46, 128, 82)          # рубаха
    bottom: tuple = (32, 48, 38)        # брюки
    shoe: tuple = (38, 32, 28)
    head: str = 'keffiyeh'              # keffiyeh | hijab | turban | cap | none
    headcol: tuple = (244, 244, 238)
    band: tuple = (28, 28, 28)
    top_len: float = 0.62               # подол рубахи: доля бедра (1 = до колена, 2 = до пят — длинное платье)
    sleeve: float = 0.75                # рукав: доля всей руки
    beard: bool = False
    beardcol: tuple = (40, 30, 26)
    head_sprite: object = None          # (PIL RGBA, (x_шеи, y_шеи)) — голова из рисунка Gemini, смотрит вправо
    head_front: object = None           # (PIL RGBA, (x_шеи, y_шеи)) — голова анфас
    vest: tuple = None                  # жилет поверх рубахи (цвет) или None
    head_scale: float = 2.2             # высота спрайта головы в радиусах головы
    parts: object = None                # «кожа» из рисунка Gemini: {часть: (RGBA, точка_A, точка_B)} — рисованные части вместо векторных


@dataclass
class Body:
    """Пропорции в долях роста H (ребёнок: крупная голова)."""
    H: float
    head_r: float = 0.115
    neck: float = 0.025
    torso: float = 0.29
    upper_arm: float = 0.16
    forearm: float = 0.15
    hand: float = 0.045
    thigh: float = 0.215
    shin: float = 0.205
    foot: float = 0.085
    w_torso: float = 0.15
    w_arm: float = 0.052
    w_leg: float = 0.07

    def L(self, k): return getattr(self, k) * self.H


@dataclass
class Pose:
    """Всё в мировых координатах кадра (пиксели). Цели рук/ног — точки; остальное — углы."""
    pelvis: tuple
    lean: float = 0.0            # наклон корпуса вперёд, рад (+ — вперёд по направлению взгляда)
    head_tilt: float = 0.0
    foot_n: tuple = None         # ближняя нога — точка пятки/щиколотки
    foot_f: tuple = None         # дальняя нога
    hand_n: tuple = None         # ближняя рука — точка ладони
    hand_f: tuple = None
    toe_n: float = 0.0           # наклон стопы (рад), 0 — стопа горизонтальна
    toe_f: float = 0.0
    face: int = 1


def lerp(a, b, u): return a + (b - a) * u
def lerp2(a, b, u): return (lerp(a[0], b[0], u), lerp(a[1], b[1], u))


class Character:
    def __init__(self, name, height_px, style=None, body=None):
        self.name, self.st = name, style or Style()
        self.b = body or Body(height_px); self.b.H = height_px
        self.last = None   # последний рассчитанный скелет — для проверки контакта

    # ---------- скелет ----------
    def solve(self, p: Pose):
        b, f = self.b, p.face
        P = p.pelvis
        # ограничение «ноги стоят на земле»: если стопа дальше длины ноги — таз опускается (как у живого человека)
        Lg = (b.L('thigh') + b.L('shin')) * 0.985
        for ft, hx in ((p.foot_n, P[0] + f * b.H * 0.012), (p.foot_f, P[0] - f * b.H * 0.012)):
            if ft is None: continue
            dx = abs(ft[0] - hx)
            if dx < Lg:
                need_y = ft[1] - math.sqrt(Lg * Lg - dx * dx)
                if P[1] < need_y: P = (P[0], need_y)
        p.pelvis = P
        ang = -math.pi / 2 + f * p.lean                       # вверх с наклоном вперёд
        sh = (P[0] + b.L('torso') * math.cos(ang), P[1] + b.L('torso') * math.sin(ang))
        nk = (sh[0] + b.L('neck') * math.cos(ang), sh[1] + b.L('neck') * math.sin(ang))
        ha_ = -math.pi / 2 + f * (p.lean * 0.6 + p.head_tilt)          # как при рисовании головы
        hd = (nk[0] + b.L('head_r') * 0.95 * math.cos(ha_), nk[1] + b.L('head_r') * 0.95 * math.sin(ha_))
        hip_n = (P[0] + f * b.H * 0.012, P[1]); hip_f = (P[0] - f * b.H * 0.012, P[1])
        sh_n = (sh[0] + f * b.H * 0.01, sh[1] + b.H * 0.012); sh_f = (sh[0] - f * b.H * 0.02, sh[1] + b.H * 0.012)
        sk = {'pelvis': P, 'shoulder': sh, 'neck': nk, 'head': hd, 'ang': ang}
        ok = {}
        for side, hip, ft in (('n', hip_n, p.foot_n), ('f', hip_f, p.foot_f)):
            ft = ft or (hip[0], hip[1] + b.L('thigh') + b.L('shin'))
            kn, an, r = ik2(hip, ft, b.L('thigh'), b.L('shin'), bend=f)        # колено вперёд
            sk['hip_' + side], sk['knee_' + side], sk['ankle_' + side] = hip, kn, an; ok['leg_' + side] = r
        for side, s0, hd_ in (('n', sh_n, p.hand_n), ('f', sh_f, p.hand_f)):
            hd_ = hd_ or (s0[0] + f * b.H * 0.02, s0[1] + b.L('upper_arm') + b.L('forearm'))
            el, wr, r = ik2(s0, hd_, b.L('upper_arm'), b.L('forearm'), bend=(f if getattr(p, 'elbow_up', False) else -f))  # локоть назад/вниз; в суджуде — вверх
            sk['sh_' + side], sk['elbow_' + side], sk['wrist_' + side] = s0, el, wr; ok['arm_' + side] = r
        # ограничение «колено не уходит в землю»: поднимаем таз, пока колено над землёй
        g = getattr(p, 'ground', None)
        if g is not None and not getattr(p, '_knee_fixed', False):
            low = max(sk['knee_n'][1], sk['knee_f'][1]) - (g - b.H * 0.02)
            if low > 0.5:
                p.pelvis = (p.pelvis[0], p.pelvis[1] - low); p._knee_fixed = True
                r = self.solve(p); p._knee_fixed = False; return r
        sk['ok'] = ok; sk['pose'] = p
        self.last = sk
        return sk

    # ---------- рисование ----------
    def draw(self, cv: Image.Image, p: Pose, depth_tint=0.82):
        # вторичное движение: подол отстаёт от движения таза и догоняет (пружина)
        px_prev = getattr(self, '_px', None); vx = 0.0 if px_prev is None else p.pelvis[0] - px_prev
        self._px = p.pelvis[0]
        self._sway = getattr(self, '_sway', 0.0) * 0.82 + (-vx * 1.6) * 0.18
        self._sway = max(-self.b.H * 0.05, min(self.b.H * 0.05, self._sway))
        if getattr(p, 'view', 'side') == 'front':
            return self.draw_front(cv, p)
        sk = self.solve(p); b, st, f = self.b, self.st, p.face
        xs = [v[0] for k, v in sk.items() if isinstance(v, tuple) and len(v) == 2 and isinstance(v[0], float)]
        ys = [v[1] for k, v in sk.items() if isinstance(v, tuple) and len(v) == 2 and isinstance(v[0], float)]
        pad = b.H * 0.35
        x0, y0 = int(min(xs) - pad), int(min(ys) - pad); x1, y1 = int(max(xs) + pad), int(max(ys) + pad)
        lay = Image.new('RGBA', ((x1 - x0) * SS, (y1 - y0) * SS)); d = ImageDraw.Draw(lay)
        T = lambda q: ((q[0] - x0) * SS, (q[1] - y0) * SS)
        lw = max(2, int(b.H * 0.0075 * SS))
        dark = lambda c: tuple(int(v * depth_tint) for v in c)

        def capsule(a, c, w, fill, line=True):
            a, c = T(a), T(c); w = w * SS
            if line: _cap(d, a, c, w + lw * 2, st.line)
            _cap(d, a, c, w, fill)

        def chain(pts, w, fill):                      # конечность одним «шлангом»: сначала контур, потом заливка — без швов в суставах
            for i in range(len(pts) - 1): _cap(d, T(pts[i]), T(pts[i + 1]), (w[i] + 0) * SS + lw * 2, st.line)
            for i in range(len(pts) - 1): _cap(d, T(pts[i]), T(pts[i + 1]), w[i] * SS, fill[i])

        def hand_shape(side, el, wr, skin):
            shape = getattr(p, 'hand_' + side + '_shape', None) or 'fist'
            L_ = max(1e-6, math.dist(el, wr)); ux, uy = (wr[0] - el[0]) / L_, (wr[1] - el[1]) / L_
            hl = b.L('hand'); wa = b.L('w_arm')
            if shape == 'open':                                     # открытая ладонь + большой палец
                tip = (wr[0] + ux * hl * 1.25, wr[1] + uy * hl * 1.25)
                chain([wr, tip], [wa * 1.05], [skin])
                th = (wr[0] + ux * hl * 0.45 - f * uy * hl * 0.55, wr[1] + uy * hl * 0.45 + f * ux * hl * 0.55)
                chain([lerp2(wr, tip, 0.2), th], [wa * 0.42], [skin])
            else:
                hc = (wr[0] + ux * hl * 0.45, wr[1] + uy * hl * 0.45)
                chain([wr, hc], [wa * 1.1], [skin])
                if shape == 'point':                                # указательный палец
                    dirx, diry = getattr(p, 'point_dir', (ux, uy))
                    tip = (hc[0] + dirx * hl * 1.15, hc[1] + diry * hl * 1.15)
                    chain([hc, tip], [wa * 0.36], [skin])

        def limb_arm(side):
            sh, el, wr = sk['sh_' + side], sk['elbow_' + side], sk['wrist_' + side]
            top = st.top if side == 'n' else dark(st.top); skin = st.skin if side == 'n' else dark(st.skin)
            wa = b.L('w_arm')
            chain([sh, el, wr], [wa, wa * 0.88], [skin, skin])
            if st.sleeve > 0:
                cut = lerp2(sh, el, min(1, st.sleeve / 0.5)) if st.sleeve <= 0.5 else lerp2(el, wr, min(1, (st.sleeve - 0.5) / 0.5))
                pts = [sh, cut] if st.sleeve <= 0.5 else [sh, el, cut]
                chain(pts, [wa * 1.3] * (len(pts) - 1), [top] * (len(pts) - 1))
                a_, c_ = pts[-2], pts[-1]; L_ = max(1, math.dist(a_, c_)); nx_, ny_ = -(c_[1] - a_[1]) / L_, (c_[0] - a_[0]) / L_
                r_ = wa * 0.65
                d.line([T((c_[0] + nx_ * r_, c_[1] + ny_ * r_)), T((c_[0] - nx_ * r_, c_[1] - ny_ * r_))], fill=st.line, width=lw)
            hand_shape(side, el, wr, skin)
            cane = getattr(p, 'cane', None)
            if cane and side == 'n':                                # трость в ближней руке
                d.line([T(cane[0]), T(cane[1])], fill=st.line, width=int(b.H * 0.022 * SS) + lw * 2)
                d.line([T(cane[0]), T(cane[1])], fill=(120, 82, 46), width=int(b.H * 0.022 * SS))

        def limb_leg(side):
            hip, kn, an = sk['hip_' + side], sk['knee_' + side], sk['ankle_' + side]
            col = st.bottom if side == 'n' else dark(st.bottom); shoe = st.shoe if side == 'n' else dark(st.shoe)
            toe = getattr(p, 'toe_' + side); wl = b.L('w_leg')
            tip = (an[0] + f * b.L('foot') * math.cos(toe), an[1] + b.H * 0.012 - b.L('foot') * math.sin(toe) * 0.7)
            heel = (an[0] - f * b.L('foot') * 0.2, an[1] + b.H * 0.014)
            chain([hip, kn, an], [wl, wl * 0.9], [col, col])
            chain([heel, tip], [wl * 0.44], [shoe])

        def torso():
            P, sh, ang = sk['pelvis'], sk['shoulder'], sk['ang']
            ax, ay = math.cos(ang), math.sin(ang); nx, ny = -ay, ax
            w = b.L('w_torso') / 2
            hem_len = st.top_len * b.L('thigh')
            if st.top_len <= 1.0:                       # туника лежит на бёдрах: подол идёт вдоль ближнего бедра
                kn = sk['knee_n']; hip = sk['hip_n']; u_ = min(1.0, st.top_len)
                hem_c = lerp2(hip, kn, u_)
                hem_c = ((hem_c[0] + P[0]) / 2, max(hem_c[1], P[1] + b.H * 0.03))
            else:                                       # длинное платье: подол у земли
                ground = max(sk['ankle_n'][1], sk['ankle_f'][1]); hem_c = (P[0] + f * b.H * 0.01, ground - b.H * 0.015)
            hem_c = (hem_c[0] + getattr(self, '_sway', 0.0), hem_c[1])
            front_k = 0.25 + 0.6 * max(0.0, (sk['knee_n'][0] - P[0]) * f / b.H)   # присед: перед подола уходит вперёд с коленями
            flare = 1.08 if st.top_len <= 1.0 else 1.5
            # силуэт туники: скруглённые плечи, прямые бока, подол
            sp = lambda c, k, t: (c[0] + nx * w * k + ax * t, c[1] + ny * w * k + ay * t)
            pts = [sp(sh, 0.55, -b.H * 0.01), sp(sh, 0.9, -b.H * 0.035), sp(sh, 1.0, -b.H * 0.07),
                   (hem_c[0] + f * w * flare * (1 + front_k), hem_c[1]), (P[0] - f * w * flare * 1.05 * max(0.0, math.cos(min(abs(p.lean), 1.57))), hem_c[1]),
                   sp(sh, -1.0, -b.H * 0.07), sp(sh, -0.9, -b.H * 0.035), sp(sh, -0.55, -b.H * 0.01)]
            if st.top_len > 1:
                pts[3] = (hem_c[0] + w * flare, hem_c[1]); pts[4] = (hem_c[0] - w * flare, hem_c[1])
            d.polygon([T(q) for q in pts], fill=st.top, outline=st.line, width=lw)
            # светотень как у рисунков Gemini: задняя часть туники темнее, планка ворота, складка
            shade = tuple(int(v * 0.86) for v in st.top)
            back = [pts[5], pts[6], pts[7], sp(sh, -0.25, -b.H * 0.01), (lerp2(pts[4], pts[3], 0.28)), pts[4]] if True else []
            d.polygon([T(q) for q in back], fill=shade)
            d.line([T(q) for q in pts[3:6]], fill=st.line, width=lw)
            d.line([T(q) for q in pts[5:8]], fill=st.line, width=lw)
            col = sp(sh, 0.25, b.H * 0.005); col2 = sp(sh, 0.25, b.H * 0.075)
            d.line([T(col), T(col2)], fill=st.line, width=max(1, lw // 2 + 1))
            fold = lerp2(pts[3], pts[4], 0.45); d.line([T(lerp2(fold, P, 0.55)), T(fold)], fill=shade, width=lw)
            if st.vest:                                       # жилет: от плеч до пояса, открыт спереди
                vt = [sp(sh, -1.0, -b.H * 0.03), sp(sh, 0.62, -b.H * 0.012), sp(P, 0.78, b.H * 0.025), sp(P, -1.0, b.H * 0.025)]
                d.polygon([T(q) for q in vt], fill=st.vest, outline=st.line, width=lw)

        def head():
            if st.head_sprite is not None:
                im, (nx_, ny_) = st.head_sprite
                k = b.L('head_r') * st.head_scale * SS / im.height
                hs = im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)
                px, py = nx_ * k, ny_ * k
                turn = getattr(p, 'turn', 0.0)
                if abs(turn) > 0.02:                      # салям: поворот головы — сужение по ширине
                    k2 = 1 - 0.38 * abs(turn); hs = hs.resize((max(1, int(hs.width * k2)), hs.height), Image.LANCZOS); px *= k2
                if f < 0: hs = hs.transpose(Image.FLIP_LEFT_RIGHT); px = hs.width - px
                rot = -math.degrees(f * (p.lean * 0.6 + p.head_tilt))
                big = Image.new('RGBA', (hs.width * 3, hs.height * 3)); big.alpha_composite(hs, (hs.width, hs.height))
                big = big.rotate(rot, resample=Image.BICUBIC, center=(hs.width + px, hs.height + py))
                nk = T(sk['neck']); lay.alpha_composite(big, (int(nk[0] - hs.width - px), int(nk[1] - hs.height - py)))
                return
            c = T(sk['head']); r = b.L('head_r') * SS
            if st.head in ('keffiyeh', 'hijab'):            # платок сзади до плеч
                back = [(c[0] - f * r * 0.2, c[1] - r * 1.05), (c[0] - f * r * 1.15, c[1] - r * 0.2), (c[0] - f * r * 1.25, c[1] + r * 1.55),
                        (c[0] - f * r * 0.1, c[1] + r * 1.35), (c[0] + f * r * 0.35, c[1] + r * 0.6)]
                d.polygon(back, fill=st.headcol, outline=st.line, width=lw)
            d.ellipse([c[0] - r - lw, c[1] - r - lw, c[0] + r + lw, c[1] + r + lw], fill=st.line)
            d.ellipse([c[0] - r, c[1] - r, c[0] + r, c[1] + r], fill=st.skin)
            # нос, ухо
            nose = [(c[0] + f * r * 0.92, c[1] - r * 0.05), (c[0] + f * r * 1.12, c[1] + r * 0.18), (c[0] + f * r * 0.9, c[1] + r * 0.25)]
            d.polygon(nose, fill=st.skin, outline=st.line); d.line(nose, fill=st.line, width=lw)
            ex, ey = c[0] + f * r * 0.52, c[1] - r * 0.05; er = r * 0.09
            d.ellipse([ex - er, ey - er * 1.3, ex + er, ey + er * 1.3], fill=(30, 22, 18))
            d.line([(ex - f * r * 0.15, ey - r * 0.28), (ex + f * r * 0.15, ey - r * 0.3)], fill=st.line, width=lw)
            d.arc([c[0] + f * r * 0.35 - r * 0.2, c[1] + r * 0.3, c[0] + f * r * 0.35 + r * 0.2, c[1] + r * 0.55], 20 if f > 0 else 0, 160 if f > 0 else 180, fill=st.line, width=lw)
            if st.beard:
                d.chord([c[0] - r * 0.6, c[1] - r * 0.2, c[0] + r * 1.0 * f if f > 0 else c[0] + r * 0.6, c[1] + r * 1.15], 0, 180, fill=st.beardcol)
            if st.head == 'keffiyeh':                       # платок сверху + чёрный обруч
                top = [(c[0] + f * r * 0.75, c[1] - r * 0.55), (c[0] + f * r * 0.3, c[1] - r * 1.12), (c[0] - f * r * 0.6, c[1] - r * 1.05),
                       (c[0] - f * r * 1.08, c[1] - r * 0.25), (c[0] - f * r * 0.55, c[1] + r * 0.1), (c[0] - f * r * 0.1, c[1] - r * 0.4)]
                d.polygon(top, fill=st.headcol, outline=st.line, width=lw)
                d.line([(c[0] + f * r * 0.72, c[1] - r * 0.62), (c[0] - f * r * 1.02, c[1] - r * 0.5)], fill=st.band, width=int(r * 0.2))
            elif st.head == 'hijab':
                d.chord([c[0] - r * 1.12, c[1] - r * 1.15, c[0] + r * 1.12, c[1] + r * 0.9], 180, 360, fill=st.headcol, outline=st.line, width=lw)

        # порядок: дальние конечности, корпус, ближние
        P_ = st.parts or {}

        def skin(part, A_, B_, tint=1.0):
            """Рисованная часть: картинка натягивается так, чтобы её точки A,B совпали с суставами A_,B_ (поворот+масштаб)."""
            im, pa, pb = P_[part]
            if f < 0: im = im.transpose(Image.FLIP_LEFT_RIGHT); pa = (im.width - pa[0], pa[1]); pb = (im.width - pb[0], pb[1])
            if tint < 1: im = Image.eval(im.convert('RGBA'), lambda v: v).copy(); im = Image.merge('RGBA', [c.point(lambda v, t=tint: int(v * t)) for c in im.split()[:3]] + [im.split()[3]])
            ax_, ay_ = T(A_); bx_, by_ = T(B_)
            sv = math.hypot(pb[0] - pa[0], pb[1] - pa[1]) or 1; dv = math.hypot(bx_ - ax_, by_ - ay_) or 1
            k = dv / sv; ang = math.atan2(by_ - ay_, bx_ - ax_) - math.atan2(pb[1] - pa[1], pb[0] - pa[0])
            ca, sa = math.cos(ang) * k, math.sin(ang) * k
            # обратное аффинное: точка холста → точка картинки
            det = ca * ca + sa * sa
            ia, ib = ca / det, sa / det
            c0 = pa[0] - (ia * ax_ + ib * ay_); c1 = pa[1] - (-ib * ax_ + ia * ay_)
            tr = im.transform(lay.size, Image.AFFINE, (ia, ib, c0, -ib, ia, c1), resample=Image.BICUBIC)
            lay.alpha_composite(tr)

        if P_:
            dk = depth_tint
            skin('upper_arm', sk['sh_f'], sk['elbow_f'], dk); skin('forearm', sk['elbow_f'], sk['wrist_f'], dk)
            skin('thigh', sk['hip_f'], sk['knee_f'], dk); skin('shin', sk['knee_f'], sk['ankle_f'], dk)
            skin('thigh', sk['hip_n'], sk['knee_n']); skin('shin', sk['knee_n'], sk['ankle_n'])
            if 'skirt' in P_:                                          # подол висит от таза: между осью корпуса и вертикалью
                im_s, sa, sb = P_['skirt']; L_s = math.hypot(sb[0] - sa[0], sb[1] - sa[1]) * (math.dist(sk['neck'], sk['pelvis']) / max(1, math.hypot(P_['torso'][2][0] - P_['torso'][1][0], P_['torso'][2][1] - P_['torso'][1][1])))
                ax_, ay_ = math.cos(sk['ang']), math.sin(sk['ang'])
                hx_, hy_ = -ax_ * 0.35, -ay_ * 0.35 + 0.65; hn_ = math.hypot(hx_, hy_) or 1
                kn_ = sk['knee_n']; fwd = max(0.0, (kn_[0] - sk['pelvis'][0]) * f) / b.H     # в приседе подол ложится на колени
                hx_ += f * fwd * 1.2; hn_ = math.hypot(hx_, hy_) or 1
                tip = (sk['pelvis'][0] + hx_ / hn_ * L_s, sk['pelvis'][1] + hy_ / hn_ * L_s)
                skin('skirt', sk['pelvis'], (tip[0] + getattr(self, '_sway', 0.0), tip[1]))
            skin('torso', sk['neck'], sk['pelvis']); head()
            skin('upper_arm', sk['sh_n'], sk['elbow_n']); skin('forearm', sk['elbow_n'], sk['wrist_n'])
        else:
            limb_arm('f'); limb_leg('f'); limb_leg('n'); torso(); head(); limb_arm('n')
        lay = lay.resize((x1 - x0, y1 - y0), Image.LANCZOS)
        _paste_scaled(cv, lay, x0, y0, p)
        return sk

    # ---------- вид анфас ----------
    def draw_front(self, cv, p):
        b, st = self.b, self.st; H = b.H
        P = p.pelvis; g = getattr(p, 'ground', P[1] + (b.L('thigh') + b.L('shin')) + H * 0.012)
        sh = (P[0], P[1] - b.L('torso')); nk = (sh[0], sh[1] - b.L('neck'))
        x0, y0 = int(P[0] - H * 0.4), int(nk[1] - H * 0.35); x1, y1 = int(P[0] + H * 0.4), int(g + H * 0.05)
        lay = Image.new('RGBA', ((x1 - x0) * SS, (y1 - y0) * SS)); d = ImageDraw.Draw(lay)
        T = lambda q: ((q[0] - x0) * SS, (q[1] - y0) * SS); lw = max(2, int(H * 0.0075 * SS))
        def chain(pts, w, fill):
            for i in range(len(pts) - 1): _cap(d, T(pts[i]), T(pts[i + 1]), w[i] * SS + lw * 2, st.line)
            for i in range(len(pts) - 1): _cap(d, T(pts[i]), T(pts[i + 1]), w[i] * SS, fill[i])
        hw = H * 0.045; sw = b.L('w_torso') * 0.62
        sk = {'pelvis': P, 'shoulder': sh, 'neck': nk, 'ok': {}}
        for s_, sg in (('n', -1), ('f', 1)):                           # ноги: колени чуть наружу
            hip = (P[0] + sg * hw, P[1]); ft = getattr(p, 'foot_' + s_) or (hip[0], g - H * 0.012)
            kn, an, r = ik2(hip, ft, b.L('thigh'), b.L('shin'), bend=-sg)
            chain([hip, kn, an], [b.L('w_leg'), b.L('w_leg') * 0.9], [st.bottom, st.bottom])
            chain([(an[0], an[1] + H * 0.01), (an[0] + sg * H * 0.02, an[1] + H * 0.014)], [b.L('w_leg') * 0.55], [st.shoe])
            sk['ankle_' + s_], sk['knee_' + s_] = an, kn; sk['ok']['leg_' + s_] = r
        hem = g - H * 0.015 if st.top_len > 1 else P[1] + st.top_len * b.L('thigh')
        flare = 1.0 if st.top_len <= 1 else 1.35
        body = [(sh[0] - sw, sh[1] + H * 0.02), (sh[0] - sw * 0.75, sh[1]), (sh[0] + sw * 0.75, sh[1]), (sh[0] + sw, sh[1] + H * 0.02),
                (P[0] + sw * flare, hem), (P[0] - sw * flare, hem)]
        d.polygon([T(q) for q in body], fill=st.top, outline=st.line, width=lw)
        if st.vest:                                                     # жилет анфас: две полы, рубаха видна посередине
            for sg in (-1, 1):
                pnl = [(sh[0] + sg * sw * 0.18, sh[1] + H * 0.005), (sh[0] + sg * sw * 0.98, sh[1] + H * 0.02),
                       (P[0] + sg * sw * 1.0, P[1] + H * 0.03), (P[0] + sg * sw * 0.22, P[1] + H * 0.03)]
                d.polygon([T(q) for q in pnl], fill=st.vest, outline=st.line, width=lw)
        for s_, sg in (('n', -1), ('f', 1)):                           # руки
            s0 = (sh[0] + sg * sw * 0.9, sh[1] + H * 0.03)
            hd_ = getattr(p, 'hand_' + s_) or (s0[0] + sg * H * 0.03, s0[1] + b.L('upper_arm') + b.L('forearm'))
            el, wr, r = ik2(s0, hd_, b.L('upper_arm'), b.L('forearm'), bend=sg)
            chain([s0, el, wr], [b.L('w_arm'), b.L('w_arm') * 0.88], [st.skin, st.skin])
            if st.sleeve > 0:
                pts_ = [s0, lerp2(s0, el, min(1, st.sleeve / 0.5))] if st.sleeve <= 0.5 else [s0, el, lerp2(el, wr, min(1, (st.sleeve - 0.5) / 0.5))]
                chain(pts_, [b.L('w_arm') * 1.3] * (len(pts_) - 1), [st.top] * (len(pts_) - 1))
            c = T(lerp2(el, wr, 1.08)); rr = b.L('hand') * 0.55 * SS
            d.ellipse([c[0] - rr - lw, c[1] - rr - lw, c[0] + rr + lw, c[1] + rr + lw], fill=st.line); d.ellipse([c[0] - rr, c[1] - rr, c[0] + rr, c[1] + rr], fill=st.skin)
            sk['wrist_' + s_] = wr; sk['ok']['arm_' + s_] = r
        if st.head_front is not None:
            im, (hx, hy) = st.head_front; k = b.L('head_r') * 2.35 * SS / im.height
            hs = im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)
            c = T(nk); lay.alpha_composite(hs, (int(c[0] - hx * k), int(c[1] - hy * k)))
        lay = lay.resize((x1 - x0, y1 - y0), Image.LANCZOS)
        _paste_scaled(cv, lay, x0, y0, p)
        sk['pose'] = p; self.last = sk
        return sk


def _paste_scaled(cv, lay, x0, y0, p):
    """Разворот: персонаж сжимается по ширине вокруг таза (xscale<1) — классический приём поворота в 2D."""
    xs = getattr(p, 'xscale', 1.0)
    if abs(xs - 1.0) < 1e-3:
        cv.alpha_composite(lay, (x0, y0)); return
    w = max(1, int(lay.width * xs)); sc = lay.resize((w, lay.height), Image.LANCZOS)
    cx = p.pelvis[0]; nx0 = int(cx - (cx - x0) * xs)
    cv.alpha_composite(sc, (nx0, y0))


def _cap(d, a, c, w, fill):
    """Капсула: отрезок a–c толщины w со скруглёнными концами."""
    r = w / 2
    dx, dy = c[0] - a[0], c[1] - a[1]; L = math.hypot(dx, dy) or 1e-6
    nx, ny = -dy / L * r, dx / L * r
    d.polygon([(a[0] + nx, a[1] + ny), (c[0] + nx, c[1] + ny), (c[0] - nx, c[1] - ny), (a[0] - nx, a[1] - ny)], fill=fill)
    for q in (a, c): d.ellipse([q[0] - r, q[1] - r, q[0] + r, q[1] + r], fill=fill)
