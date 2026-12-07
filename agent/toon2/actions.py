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
    return p, (ln_ == 0, lf == 0)
