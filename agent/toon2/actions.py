"""Действия toon2. Каждое действие возвращает Pose для момента t.
Походка привязана к пройденному пути (фаза = путь / шаг): стопа, стоящая на земле, не скользит — по построению."""
import math
from .rig import Pose, lerp, lerp2

STANCE = 0.6     # доля цикла, когда стопа на земле


def smooth(u):
    u = max(0.0, min(1.0, u)); return u * u * (3 - 2 * u)


def foot_rel(phase, stride, lift_h):
    """Смещение стопы от таза по x и подъём. phase в [0,1)."""
    ph = phase % 1.0
    if ph < STANCE:
        return stride * (0.3 - ph), 0.0
    u = (ph - STANCE) / (1 - STANCE); s = smooth(u)
    return stride * (-0.3 + 0.6 * s), math.sin(math.pi * u) * lift_h


def leg_len(ch): return ch.b.L('thigh') + ch.b.L('shin')


def gait_pose(ch, x, dist, ground, face, stride_k=0.36, lean=0.06, lift_k=0.06, crouch=0.06):
    """Поза идущего: x — таз, dist — пройденный путь (для фазы)."""
    H = ch.b.H; stride = stride_k * H
    ph = dist / stride
    rn, ln_ = foot_rel(ph, stride, lift_k * H)
    rf, lf = foot_rel(ph + 0.5, stride, lift_k * H)
    bob = abs(math.sin(math.pi * 2 * ph)) * H * 0.012
    py = ground - leg_len(ch) * (1 - crouch) - H * 0.015 - bob
    swing = math.sin(2 * math.pi * ph)                           # руки — противофазно ногам
    p = Pose(pelvis=(x, py), lean=lean, face=face,
             foot_n=(x + face * rn, ground - H * 0.012 - ln_), foot_f=(x + face * rf, ground - H * 0.012 - lf),
             toe_n=0.25 * (ln_ > 0) * math.sin(math.pi * min(1, ln_ / (lift_k * H + 1e-6))), toe_f=0.25 * (lf > 0))
    p._arm_swing = swing
    return p, (ln_ == 0, lf == 0)


def free_arms(ch, p, swing):
    """Свободные руки: висят и качаются от плеча (через IK к точке)."""
    sk = ch.solve(p); f = p.face; L = (ch.b.L('upper_arm') + ch.b.L('forearm')) * 0.93
    for side, sgn in (('n', -1), ('f', 1)):
        a = math.pi / 2 - f * (0.10 + sgn * 0.45 * swing)
        s0 = sk['sh_' + side]
        setattr(p, 'hand_' + side, (s0[0] + L * math.cos(a), s0[1] + L * math.sin(a)))
    return p


def stand_pose(ch, x, ground, face, look_down=0.0):
    H = ch.b.H
    p = Pose(pelvis=(x, ground - leg_len(ch) * 0.985 - H * 0.012), face=face, head_tilt=look_down,
             foot_n=(x + face * H * 0.045, ground - H * 0.012), foot_f=(x - face * H * 0.04, ground - H * 0.012))
    return free_arms(ch, p, 0.0)


def _step(a, b, u, lift):
    """Перенос стопы шагом: если стопа должна сдвинуться — поднимаем её дугой, а не тащим по земле.
    Ближняя и дальняя стопа шагают по очереди (первая половина / вторая половина перехода)."""
    if abs(a[0] - b[0]) < 3: return lerp2(a, b, u)
    s = smooth(u); x = lerp(a[0], b[0], s); y = lerp(a[1], b[1], s) - math.sin(math.pi * s) * lift
    return (x, y)


def blend(p1: Pose, p2: Pose, u, lift=12):
    un, uf = smooth(min(1, u * 2)), smooth(max(0, u * 2 - 1))
    u = smooth(u)
    q = Pose(pelvis=lerp2(p1.pelvis, p2.pelvis, u), lean=lerp(p1.lean, p2.lean, u), head_tilt=lerp(p1.head_tilt, p2.head_tilt, u),
             foot_n=_step(p1.foot_n, p2.foot_n, un, lift), foot_f=_step(p1.foot_f, p2.foot_f, uf, lift),
             hand_n=lerp2(p1.hand_n, p2.hand_n, u), hand_f=lerp2(p1.hand_f, p2.hand_f, u),
             toe_n=lerp(p1.toe_n, p2.toe_n, u), toe_f=lerp(p1.toe_f, p2.toe_f, u), face=p2.face)
    # таз не уходит далеко от стоп, пока они переступают (иначе нога «не достаёт»)
    lo, hi = min(q.foot_n[0], q.foot_f[0]), max(q.foot_n[0], q.foot_f[0]); m = (hi - lo) * 0.25 + 12
    q.pelvis = (max(lo - m, min(hi + m, q.pelvis[0])), q.pelvis[1])
    return q


def push_pose(ch, contact_n, contact_f, dist, ground, face, lean=0.62):
    """Толкает: ладони ровно в точках контакта предмета; таз отходит назад так, чтобы руки были почти выпрямлены,
    ноги шагают по пройденному пути предмета."""
    H = ch.b.H; arm = ch.b.L('upper_arm') + ch.b.L('forearm')
    # где должно быть плечо: на расстоянии 0.88 длины руки от точки контакта, позади
    torso = ch.b.L('torso')
    ang = -math.pi / 2 + face * lean
    reach = arm * 0.86
    best = None
    for k in range(40):                                           # подбираем высоту таза (присед) под высоту контакта
        crouch = k * 0.01
        py = ground - leg_len(ch) * (1 - crouch) - H * 0.012
        shy = py + torso * math.sin(ang)
        dy = contact_n[1] - shy
        if abs(dy) < reach:
            dx = math.sqrt(reach * reach - dy * dy)
            shx = contact_n[0] - face * dx
            px = shx - torso * math.cos(ang)
            best = (px, py); break
    if best is None: best = (contact_n[0] - face * arm, ground - leg_len(ch))
    px, py = best
    stride = 0.30 * H; ph = dist / stride
    rn, ln_ = foot_rel(ph, stride, 0.05 * H); rf, lf = foot_rel(ph + 0.5, stride, 0.05 * H)
    back = -face * H * 0.06                                       # ноги чуть позади таза — упор
    p = Pose(pelvis=(px, py), lean=lean, face=face, head_tilt=-0.15,
             foot_n=(px + back + face * rn, ground - H * 0.012 - ln_), foot_f=(px + back + face * rf - face * H * 0.05, ground - H * 0.012 - lf),
             hand_n=contact_n, hand_f=contact_f, toe_n=0.2 * (ln_ > 0), toe_f=0.35)
    return ensure_reach(ch, p, ground), (ln_ == 0, lf == 0)


# ---------------- остальные действия ----------------
# Каждое действие: функция (ch, ..., u или dist) -> Pose. u — ход действия 0..1. Руки, которые чего-то касаются,
# получают точную точку (hand_n/hand_f); свободные — free_arms. Стопы всегда на земле, если не прыжок/шаг.

def run_pose(ch, x, dist, ground, face):
    """Бег: длинный шаг, наклон, короткая опора (есть фаза полёта), руки согнуты и работают сильно."""
    global STANCE
    old = STANCE; STANCE = 0.38
    p, planted = gait_pose(ch, x, dist, ground, face, stride_k=0.62, lean=0.22, lift_k=0.13, crouch=0.10)
    STANCE = old
    sk = ch.solve(p); L = (ch.b.L('upper_arm') + ch.b.L('forearm')) * 0.62     # согнутые руки
    for side, sgn in (('n', -1), ('f', 1)):
        a = math.pi / 2 - face * (0.35 + sgn * 0.9 * p._arm_swing)
        s0 = sk['sh_' + side]; setattr(p, 'hand_' + side, (s0[0] + L * math.cos(a), s0[1] + L * math.sin(a)))
    return p, planted


def crouch_pose(ch, x, ground, face, u):
    """Присед на корточки: стопы на месте, таз опускается, корпус наклоняется, руки к коленям."""
    H = ch.b.H; u = smooth(u)
    p = Pose(pelvis=(x - face * H * 0.06 * u, ground - leg_len(ch) * (1 - 0.55 * u) - H * 0.012), lean=0.08 + 0.42 * u, face=face,
             head_tilt=-0.25 * u, foot_n=(x + face * H * 0.05, ground - H * 0.012), foot_f=(x - face * H * 0.02, ground - H * 0.012))
    sk = ch.solve(p)
    if u < 0.05: return free_arms(ch, p, 0)
    kn, kf = sk['knee_n'], sk['knee_f']
    p.hand_n = (kn[0] + face * H * 0.03, kn[1] - H * 0.01); p.hand_f = (kf[0] + face * H * 0.02, kf[1])
    return p


def kneel_pose(ch, x, ground, face, u):
    """На колени: 0..0.5 — шаг назад и присед, 0.5..1 — оба колена на земле, голени лежат."""
    H = ch.b.H; th, sh = ch.b.L('thigh'), ch.b.L('shin')
    g = ground - H * 0.012
    if u < 0.5:
        v = smooth(u / 0.5)
        p = Pose(pelvis=(x, ground - leg_len(ch) * (1 - 0.35 * v)), lean=0.05 + 0.1 * v, face=face,
                 foot_n=(x + face * H * 0.08 * v, g), foot_f=(x - face * H * 0.14 * v, g), toe_f=0.6 * v)
    else:
        v = smooth((u - 0.5) / 0.5)
        knee_y = ground - H * 0.03
        py = lerp(ground - leg_len(ch) * 0.65, knee_y - th * 0.97, v)
        p = Pose(pelvis=(x, py), lean=0.12 - 0.08 * v, face=face,
                 foot_n=(lerp(x + face * H * 0.08, x - face * sh * 0.85, v), lerp(g, ground - H * 0.025, v)),
                 foot_f=(lerp(x - face * H * 0.14, x - face * sh * 0.95, v), lerp(g, ground - H * 0.025, v)), toe_n=1.2 * v, toe_f=1.2)
    return free_arms(ch, p, 0)


def sit_pose(ch, x, ground, face, u):
    """Садится на землю: присед → опора рукой сзади → сидит, ноги вперёд, колени согнуты."""
    H = ch.b.H
    if u < 0.5:
        p = crouch_pose(ch, x, ground, face, u / 0.5)
        if u > 0.3:                                         # дальняя рука ищет опору сзади
            v = smooth((u - 0.3) / 0.2); p.hand_f = lerp2(p.hand_f, (x - face * H * 0.16, ground - H * 0.01), v)
        return p
    v = smooth((u - 0.5) / 0.5)
    start = crouch_pose(ch, x, ground, face, 1.0)
    end = Pose(pelvis=(x - face * H * 0.08, ground - H * 0.07), lean=-0.15, face=face, head_tilt=0.1,
               foot_n=(x + face * H * 0.24, ground - H * 0.012), foot_f=(x + face * H * 0.20, ground - H * 0.012),
               hand_n=(x - face * H * 0.05, ground - H * 0.12), hand_f=(x - face * H * 0.20, ground - H * 0.01))
    start.hand_f = (x - face * H * 0.16, ground - H * 0.01)
    return blend(start, end, v, lift=0)


def take_pose(ch, x, obj, ground, face, u):
    """Берёт с земли: 0..0.6 — наклон и присед, ладони к предмету; 0.6..1 — поднимает к груди. Возвращает (поза, точка_рук)."""
    H = ch.b.H
    chest = (x + face * H * 0.16, ground - H * 0.58)
    if u < 0.6:
        v = smooth(u / 0.6)
        p = crouch_pose(ch, x, ground, face, 0.75 * v); p.lean = 0.08 + 0.75 * v
        hp = lerp2(free_arms(ch, crouch_pose(ch, x, ground, face, 0), 0).hand_n, obj, v)
    else:
        v = smooth((u - 0.6) / 0.4)
        p = crouch_pose(ch, x, ground, face, 0.75 * (1 - v)); p.lean = 0.83 - 0.75 * v
        hp = lerp2(obj, chest, v)
    p.hand_n = (hp[0] + face * H * 0.025, hp[1]); p.hand_f = (hp[0] - face * H * 0.025, hp[1])
    return ensure_reach(ch, p, ground), hp


def hold_pose(ch, x, ground, face, item_offset=(0.16, 0.58)):
    """Держит предмет у груди двумя руками. Возвращает (поза, точка_предмета)."""
    H = ch.b.H; p = stand_pose(ch, x, ground, face)
    hp = (x + face * H * item_offset[0], ground - H * item_offset[1])
    p.hand_n = (hp[0] + face * H * 0.025, hp[1]); p.hand_f = (hp[0] - face * H * 0.025, hp[1] + H * 0.005)
    return ensure_reach(ch, p, ground), hp


def give_pose(ch, x, target, ground, face, u):
    """Отдаёт: предмет идёт от груди к точке target (руки получателя), корпус чуть наклоняется."""
    H = ch.b.H; p, start = hold_pose(ch, x, ground, face)
    v = smooth(u); hp = lerp2(start, target, v)
    p.lean = 0.18 * v
    p.hand_n = (hp[0] + face * H * 0.025, hp[1]); p.hand_f = (hp[0] - face * H * 0.025, hp[1] + H * 0.005)
    return ensure_reach(ch, p, ground), hp


def pull_pose(ch, rope_pt, dist, ground, face):
    """Тянет за верёвку: выпад — передняя нога впереди (упор), задняя позади, корпус откинут назад,
    руки вытянуты к верёвке; шагает назад по пройденному пути. face — куда смотрит герой (на предмет)."""
    H = ch.b.H; arm = ch.b.L('upper_arm') + ch.b.L('forearm'); torso = ch.b.L('torso')
    lean = -0.24; ang = -math.pi / 2 + face * lean
    py = ground - leg_len(ch) * 0.95 - H * 0.012
    shy = py + torso * math.sin(ang); dy = rope_pt[1] - shy
    dx = math.sqrt(max(1, (arm * 0.88) ** 2 - dy * dy))
    px = rope_pt[0] - face * dx - torso * math.cos(ang)
    stride = 0.24 * H; ph = -dist / stride                       # обратная фаза — шаги назад
    rn, ln_ = foot_rel(ph, stride, 0.04 * H); rf, lf = foot_rel(ph + 0.5, stride, 0.04 * H)
    p = Pose(pelvis=(px, py), lean=lean, face=face, head_tilt=0.05,
             foot_n=(px + face * (H * 0.10 + rn), ground - H * 0.012 - ln_), foot_f=(px + face * (-H * 0.10 + rf), ground - H * 0.012 - lf),
             hand_n=rope_pt, hand_f=(rope_pt[0] - face * H * 0.05, rope_pt[1] + H * 0.008), toe_n=0.15, toe_f=0.0)
    p.hand_n_shape = 'fist'; p.hand_f_shape = 'fist'
    return ensure_reach(ch, p, ground), (ln_ == 0, lf == 0)


def jump_pose(ch, x, ground, face, u, height_k=0.30):
    """Прыжок на месте: 0..0.25 присед-замах, 0.25..0.75 полёт (таз по параболе, ноги поджаты, руки вверх), 0.75..1 приземление."""
    H = ch.b.H
    if u < 0.25:
        p = crouch_pose(ch, x, ground, face, 0.55 * smooth(u / 0.25)); return p, 0.0
    if u > 0.75:
        p = crouch_pose(ch, x, ground, face, 0.55 * (1 - smooth((u - 0.75) / 0.25))); return p, 0.0
    v = (u - 0.25) / 0.5; lift = math.sin(math.pi * v) * H * height_k
    p = stand_pose(ch, x, ground, face)
    p.pelvis = (x, p.pelvis[1] - lift)
    tuck = math.sin(math.pi * v) * H * 0.06
    p.foot_n = (x + face * H * 0.06, ground - H * 0.012 - lift - tuck); p.foot_f = (x - face * H * 0.03, ground - H * 0.012 - lift - tuck * 1.3)
    sk = ch.solve(p); L = (ch.b.L('upper_arm') + ch.b.L('forearm')) * 0.95
    for side, a in (('n', -math.pi / 2 + face * 0.75), ('f', -math.pi / 2 + face * 0.55)):
        s0 = sk['sh_' + side]; setattr(p, 'hand_' + side, (s0[0] + L * math.cos(a), s0[1] + L * math.sin(a)))
    return p, lift


def dua_pose(ch, x, ground, face, u=1.0):
    """Дуа: ладони подняты перед грудью, локти согнуты, голова чуть опущена."""
    H = ch.b.H; p = stand_pose(ch, x, ground, face, look_down=0.12 * smooth(u))
    rest = free_arms(ch, stand_pose(ch, x, ground, face), 0)
    hp = (x + face * H * 0.14, ground - H * 0.62)
    v = smooth(u)
    p.hand_n = lerp2(rest.hand_n, (hp[0] + face * H * 0.02, hp[1]), v)
    p.hand_f = lerp2(rest.hand_f, (hp[0] - face * H * 0.01, hp[1] + H * 0.005), v)
    return ensure_reach(ch, p, ground)


def ensure_reach(ch, p, ground, max_iter=140):
    """Если рука не дотягивается до своей цели — тело помогает, как у живого человека:
    сначала наклон корпуса к цели, потом присед, потом таз сдвигается к цели (стопы остаются на месте)."""
    targets = [t for t in (p.hand_n, p.hand_f) if t is not None]
    if not targets: return p
    f = p.face
    for _ in range(max_iter):
        sk = ch.solve(p)
        if sk['ok']['arm_n'] and sk['ok']['arm_f']: return p
        tx = sum(t[0] for t in targets) / len(targets); ty = sum(t[1] for t in targets) / len(targets)
        sh = sk['shoulder']
        down = ty > sh[1] + ch.b.H * 0.02
        low = ty > p.pelvis[1] - ch.b.H * 0.05                    # цель ниже пояса: сначала присесть, потом наклон
        ahead = (tx - sh[0]) * f > 0
        max_lean = 1.0 if low else 0.45
        if low and p.pelvis[1] < ground - ch.b.H * 0.17: p.pelvis = (p.pelvis[0], p.pelvis[1] + ch.b.H * 0.012)
        elif down and ahead and p.lean < max_lean: p.lean += 0.04
        else:                                                     # таз подаётся к цели; стопы стоят (шаг — отдельной командой)
            dx = (1 if tx > sh[0] else -1) * ch.b.H * 0.01
            mid = (p.foot_n[0] + p.foot_f[0]) / 2
            if abs(p.pelvis[0] + dx - mid) > ch.b.H * 0.14: break
            p.pelvis = (p.pelvis[0] + dx, p.pelvis[1])
    return p


def best_reach_distance(ch, ground, face, obj_h, lo=0.08, hi=0.45):
    """Подбор места: на каком расстоянии от предмета встать, чтобы взять его без лишнего шага и без перегиба.
    obj_h — высота точки хвата над землёй (px). Возвращает расстояние (px) от таза до предмета."""
    H = ch.b.H; best, score = None, 1e9
    for k in range(int(lo * 100), int(hi * 100) + 1, 2):
        dx = k / 100 * H; x = 1000.0
        p, _ = take_pose(ch, x, (x + face * dx, ground - obj_h), ground, face, 0.6)
        sk = ch.solve(p)
        err = math.dist(sk['wrist_n'], p.hand_n)
        sc = err * 10 + abs(p.lean - 0.7) * 30 + (200 if p.lean > 1.0 else 0)
        if sc < score: best, score = dx, sc
    return best
