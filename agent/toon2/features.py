"""Оживление и характер героев toon2 (без мимики — лицо не анимируем).
- idle: дыхание и лёгкое покачивание, когда герой стоит;
- mood: настроение через позу (грусть, радость, удивление, стыд, задумчивость);
- turn: разворот сбоку ↔ анфас (сжатие по ширине и смена вида);
- elderly_walk (трость), skip (вприпрыжку), sunnah: шаг с правой ноги;
- взаимодействие двоих: держаться за руки, нести ребёнка, помочь пожилому.
- кисти: hand_*_shape = fist | open | point."""
import math
from .rig import Pose, lerp, lerp2
from .actions import gait_pose, free_arms, stand_pose, smooth, ensure_reach, foot_rel, leg_len


def idle(ch, p, t, amp=1.0, seed=0.0):
    """Дыхание (~3.5 с цикл) и перенос веса — герой никогда не стоит статуей."""
    H = ch.b.H; br = math.sin(2 * math.pi * (t / 3.6 + seed))
    p.pelvis = (p.pelvis[0] + math.sin(2 * math.pi * (t / 7.0 + seed)) * H * 0.004 * amp, p.pelvis[1] + br * H * 0.0035 * amp)
    p.lean += br * 0.012 * amp
    p.head_tilt += math.sin(2 * math.pi * (t / 5.3 + seed)) * 0.03 * amp
    for side in ('n', 'f'):
        h = getattr(p, 'hand_' + side)
        if h is not None and side in getattr(p, '_free', {'n', 'f'}):
            setattr(p, 'hand_' + side, (h[0], h[1] - br * H * 0.004 * amp))
    return p


MOODS = {
    #            наклон  голова  руки (смещение ладоней в долях H: dx, dy вверх)  подпрыгивание
    'neutral':  (0.00,   0.00,   None,               0.0),
    'sad':      (0.10,   0.35,   (0.00, -0.02),      0.0),     # плечи опущены, голова вниз
    'happy':    (-0.04, -0.12,   None,               1.0),     # лёгкие подскоки
    'surprised': (-0.12, -0.20,  (0.10, 0.25),       0.0),     # отпрянул, руки к груди
    'ashamed':  (0.06,   0.45,   (0.10, 0.12),       0.0),     # голова низко, руки сложены
    'thinking': (0.02,   0.15,   None,               0.0),
    'tired':    (0.18,   0.25,   (0.0, -0.03),       0.0),
}


def mood(ch, p, name, t=0.0, k=1.0):
    lean, head, hands, bounce = MOODS[name]; H = ch.b.H
    p.lean += lean * k; p.head_tilt += head * k
    if hands:
        sk = ch.solve(p)
        for side in ('n', 'f'):
            s0 = sk['sh_' + side]; base = getattr(p, 'hand_' + side) or (s0[0], s0[1] + H * 0.30)
            setattr(p, 'hand_' + side, (base[0] + p.face * hands[0] * H * k, base[1] - hands[1] * H * k))
    if bounce:
        p.pelvis = (p.pelvis[0], p.pelvis[1] - abs(math.sin(math.pi * t * 2.2)) * H * 0.02 * k)
    return ensure_reach(ch, p, getattr(p, 'ground', p.pelvis[1] + leg_len(ch)))


def turn(ch, p, from_view, to_view, u):
    """u 0..1: сжатие по ширине до узкого силуэта, смена вида в середине, раскрытие."""
    p.xscale = max(0.12, abs(math.cos(math.pi * smooth(u))))
    p.view = from_view if u < 0.5 else to_view
    return p


def front_stand(ch, x, ground):
    H = ch.b.H
    p = Pose(pelvis=(x, ground - leg_len(ch) * 0.985 - H * 0.012), face=1,
             foot_n=(x - H * 0.05, ground - H * 0.012), foot_f=(x + H * 0.05, ground - H * 0.012))
    p.view = 'front'; p.ground = ground
    return p


def right_first_dist(dist, face, stride):
    """Сунна: начинать шаг с правой ноги. Сбоку при взгляде вправо правая нога — дальняя, она и шагает первой;
    при взгляде влево правая — ближняя: сдвигаем фазу на полшага."""
    return dist if face > 0 else dist + stride * 0.5


def walk(ch, x, dist, ground, face, sunnah=True, stride_k=0.36):
    d = right_first_dist(dist, face, stride_k * ch.b.H) if sunnah else dist
    p, pl = gait_pose(ch, x, d, ground, face, stride_k=stride_k)
    p = free_arms(ch, p, p._arm_swing); p.ground = ground
    return p, pl


def skip(ch, x, dist, ground, face):
    """Вприпрыжку (дети): шаг + подскок на каждой ноге."""
    H = ch.b.H; stride = 0.46 * H
    p, pl = gait_pose(ch, x, dist, ground, face, stride_k=0.46, lift_k=0.10, lean=0.10)
    hop = abs(math.sin(2 * math.pi * dist / stride)) * H * 0.05
    p.pelvis = (p.pelvis[0], p.pelvis[1] - hop)
    p.foot_n = (p.foot_n[0], min(p.foot_n[1], p.foot_n[1] - (hop if not pl[0] else 0)))
    p = free_arms(ch, p, p._arm_swing * 1.4); p.ground = ground
    return p, pl


def elderly_walk(ch, x, dist, ground, face):
    """Пожилой: короткий шаг, сутулость, присогнутые колени, трость ставится вперёд вместе с дальней ногой."""
    H = ch.b.H; stride = 0.24 * H
    p, pl = gait_pose(ch, x, dist, ground, face, stride_k=0.24, lean=0.30, lift_k=0.035, crouch=0.08)
    p.head_tilt = -0.15
    p = free_arms(ch, p, p._arm_swing * 0.3)
    rf, lf = foot_rel(dist / stride + 0.5, stride, 0.04 * H)        # трость движется как дальняя нога
    tip = (x + face * (rf + H * 0.16), ground - lf * 0.8)
    top = (tip[0] - face * H * 0.03, tip[1] - H * 0.42)
    p.hand_n = top; p.cane = (top, tip); p.ground = ground
    return ensure_reach(ch, p, ground), pl


def hold_hands(ch_a, p_a, ch_b, p_b):
    """Держатся за руки: ближняя рука A и дальняя рука B встречаются посередине между их свободными ладонями."""
    fa = free_arms(ch_a, Pose(**{k: getattr(p_a, k) for k in ('pelvis', 'lean', 'face', 'foot_n', 'foot_f')}), 0)
    fb = free_arms(ch_b, Pose(**{k: getattr(p_b, k) for k in ('pelvis', 'lean', 'face', 'foot_n', 'foot_f')}), 0)
    m = lerp2(fa.hand_n, fb.hand_f, 0.5)
    p_a.hand_n = m; p_b.hand_f = m; p_a.hand_n_shape = 'open'; p_b.hand_f_shape = 'open'
    return ensure_reach(ch_a, p_a, p_a.foot_n[1]), ensure_reach(ch_b, p_b, p_b.foot_f[1]), m


def carry_child(ch_adult, p_adult, ch_child):
    """Взрослый держит ребёнка на руках у груди: таз ребёнка у груди взрослого, руки взрослого под ним."""
    sk = ch_adult.solve(p_adult); H = ch_adult.b.H; f = p_adult.face
    seat = (sk['shoulder'][0] + f * H * 0.10, sk['shoulder'][1] + H * 0.20)
    c = Pose(pelvis=seat, lean=-0.10, face=f, head_tilt=0.05,
             foot_n=(seat[0] + f * ch_child.b.H * 0.30, seat[1] + ch_child.b.H * 0.22),
             foot_f=(seat[0] + f * ch_child.b.H * 0.26, seat[1] + ch_child.b.H * 0.24))
    c = free_arms(ch_child, c, 0)
    p_adult.hand_n = (seat[0] + f * H * 0.02, seat[1] + H * 0.02); p_adult.hand_f = (seat[0] - f * H * 0.04, seat[1] - H * 0.08)
    return ensure_reach(ch_adult, p_adult, p_adult.foot_n[1]), c


def help_elderly(ch_young, p_young, elder_sk):
    """Помогает пожилому: ладонь молодого — под локтем старшего, вторая — у его спины."""
    el = elder_sk['elbow_n']; sh = elder_sk['shoulder']
    p_young.hand_n = (el[0], el[1] + 4); p_young.hand_f = (sh[0] - p_young.face * 10, sh[1] + 20)
    p_young.hand_n_shape = 'open'; p_young.hand_f_shape = 'open'
    return ensure_reach(ch_young, p_young, p_young.foot_n[1])
