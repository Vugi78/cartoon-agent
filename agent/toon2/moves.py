"""Библиотека движений toon2 на ключевых позах (keyframes).
Ключ задаётся в долях роста H относительно точки, где герой стоит (x — вперёд по взгляду, y — вверх от земли):
  pel=(dx, высота таза), lean (рад, + вперёд), head (наклон головы), hn/hf — ладони ближней/дальней руки,
  fn/ff — щиколотки, tn/tf — наклон стоп. hn/hf = None → свободные руки висят.
Между ключами — плавная интерполяция; стопы переносятся шагом (дугой), если меняют место.
Флаги действия ослабляют проверки там, где поза законна: суджуд (голова на земле), руку (корпус горизонтален).
Намаз — по позам: такбир, кыям, руку, и'тидаль, суджуд, джальса, ташаххуд, салям."""
import math
from .rig import Pose, lerp, lerp2
from .actions import smooth, _step, free_arms, leg_len, ensure_reach

# ---------- ключевые позы ----------
STAND = dict(pel=(0, 0.405), lean=0.0, head=0.0, hn=None, hf=None, fn=(0.045, 0.012), ff=(-0.04, 0.012))


def K(**kw):
    k = dict(STAND); k.update(kw); return k


# ---- намаз по сунне, ханбалитский мазхаб (вид сбоку; герой смотрит в сторону кыблы) ----
# Зритель видит левый бок героя: ближняя рука/нога = левая, дальняя = правая.
# Такбир: ладони до уровня плеч, пальцы сомкнуты, ладони к кыбле (поднятие рук — при открывающем такбире,
#   перед руку и при подъёме из руку). Кыям: правая на левой на груди (выбор владельца), взгляд на место суджуда.
# Руку: спина ровная, голова на уровне спины, ладони обхватывают колени, локти в стороны.
# И'тидаль: выпрямиться полностью (руки — на выбор: опустить или положить; здесь кладёт, как в кыяме).
# Суджуд: сначала колени, потом ладони, потом лоб и нос. Семь частей: лоб+нос, две ладони, два колена, пальцы обеих ног
#   (стопы вертикально, пальцы к кыбле); локти подняты и отведены, живот не касается бёдер, ладони на уровне плеч.
# Сидение между суджудами и первый ташаххуд — ифтираш: сидит на левой стопе, правая стопа вертикально, пальцы к кыбле.
# Подъём на следующий ракаат — на передней части стоп, с упором на колени, без «сидения для отдыха».
# Последний ташаххуд в намазе с двумя ташаххудами — таваррук: сидит на левом бедре, левая стопа выведена вправо, правая вертикально.
# Ташаххуд: левая ладонь на левом бедре; правая на правом, указательный палец поднят. Салям: голова вправо, затем влево.
NAVEL = 0.50
TAKBIR = K(hn=(0.06, 0.74), hf=(0.04, 0.735), head=0.12, hs_n='open', hs_f='open')
CHEST = 0.62
QIYAM = K(hn=(0.10, CHEST - 0.01), hf=(0.105, CHEST + 0.005), head=0.22)                # руки на груди (решение владельца)
RUKU = K(pel=(-0.05, 0.40), lean=math.pi / 2, head=0.72, hn=(0.035, 0.205), hf=(0.025, 0.20))
ITIDAL = K(hn=(0.10, CHEST - 0.01), hf=(0.105, CHEST + 0.005), head=0.18)
KNEES_DOWN = K(pel=(-0.03, 0.215), lean=0.25, head=0.25, hn=(0.12, 0.30), hf=(0.10, 0.30),
               fn=(-0.16, 0.075), ff=(-0.18, 0.075), tn=-1.25, tf=-1.25)                    # сначала колени
HANDS_DOWN = K(pel=(-0.05, 0.215), lean=1.2, head=0.4, hn=(0.25, 0.012), hf=(0.23, 0.012), elbow_up=True,
               fn=(-0.16, 0.075), ff=(-0.18, 0.075), tn=-1.25, tf=-1.25)                    # потом ладони
SUJUD = K(pel=(-0.05, 0.25), lean=1.95, head=0.58, hn=(0.255, 0.012), hf=(0.235, 0.012), elbow_up=True,
          fn=(-0.16, 0.075), ff=(-0.18, 0.075), tn=-1.25, tf=-1.25)                         # потом лоб и нос
IFTIRASH = dict(pel=(-0.11, 0.16), fn=(-0.15, 0.022), ff=(-0.19, 0.075), tn=math.pi, tf=-1.25)   # левая стопа под собой, правая вертикально
JALSA = K(lean=0.05, head=0.2, hn=(0.0, 0.172), hf=(-0.01, 0.168), **IFTIRASH)
TASHAHHUD = K(lean=0.05, head=0.2, hn=(0.0, 0.172), hf=(0.02, 0.185), hs_f='point', hs_n='open', **IFTIRASH)        # правая: указательный палец поднят
TAWARRUK = K(pel=(-0.10, 0.10), lean=0.05, head=0.2, hn=(0.0, 0.12), hf=(0.02, 0.13), hs_f='point', hs_n='open',
             fn=(-0.11, 0.02), ff=(-0.125, 0.07), tn=math.pi, tf=-1.25)
RISE_KNEES = K(pel=(-0.03, 0.26), lean=0.55, head=0.2, hn=(0.07, 0.24), hf=(0.06, 0.235),
               fn=(-0.10, 0.04), ff=(-0.12, 0.04), tn=-0.9, tf=-0.9)                         # встаёт с упором на колени
KNEEL_UP = KNEES_DOWN
# женщина по мазхабу: собранность (тадамму') — локти прижаты, живот близко к бёдрам; сидит садль — ноги выведены вправо
RUKU_W = K(pel=(-0.04, 0.40), lean=1.35, head=0.55, hn=(0.04, 0.215), hf=(0.03, 0.21))
SUJUD_W = K(pel=(-0.07, 0.24), lean=1.92, head=0.62, hn=(0.22, 0.012), hf=(0.20, 0.012),
            fn=(-0.17, 0.06), ff=(-0.19, 0.06), tn=-1.25, tf=-1.25)
HANDS_DOWN_W = K(pel=(-0.06, 0.205), lean=1.3, head=0.35, hn=(0.22, 0.012), hf=(0.20, 0.012),
                 fn=(-0.17, 0.06), ff=(-0.19, 0.06), tn=-1.25, tf=-1.25)
SADL = dict(pel=(-0.08, 0.09), fn=(-0.085, 0.02), ff=(-0.095, 0.02), tn=math.pi, tf=math.pi)
JALSA_W = K(lean=0.05, head=0.2, hn=(0.0, 0.11), hf=(-0.01, 0.108), **SADL)
TASHAHHUD_W = K(lean=0.05, head=0.2, hn=(0.0, 0.11), hf=(0.02, 0.12), hs_f='point', hs_n='open', **SADL)
# сунна в быту
EAT_SIT_A = K(lean=0.30, head=0.30, hn=(0.0, 0.172), hf=(0.12, 0.17), **IFTIRASH)            # сидя, правой рукой из блюда
EAT_SIT_B = K(lean=0.05, head=0.05, hn=(0.0, 0.172), hf=(0.06, 0.40), **IFTIRASH)           # правая рука ко рту
SLEEP_RIGHT = K(pel=(0.0, 0.06), lean=-math.pi / 2, head=0.15, hn=None, hf=None,
                fn=(-0.30, 0.04), ff=(-0.32, 0.03), tn=-0.4, tf=-0.4)                           # на правом боку, ладонь под щекой
# быт
WAVE_A = K(hn=(0.10, 0.92), head=0.0, hs_n='open'); WAVE_B = K(hn=(0.18, 0.88), hs_n='open')
POINT = K(hn=(0.30, 0.70), head=-0.05, hs_n='point')
SALAM_HAND = K(hn=(0.04, 0.62), head=0.12, lean=0.05, hs_n='open')                         # рука на сердце
CLAP_A = K(hn=(0.20, 0.60), hf=(0.20, 0.62)); CLAP_B = K(hn=(0.25, 0.62), hf=(0.15, 0.64))
THINK = K(hn=(0.10, 0.80), hf=(0.06, 0.55), head=0.12)                         # рука у подбородка
EAT_A = K(hn=(0.16, 0.55), hf=(0.14, 0.50), head=0.15); EAT_B = K(hn=(0.10, 0.81), hf=(0.14, 0.50), head=0.0)
DRINK_A = K(hn=(0.16, 0.62)); DRINK_B = K(hn=(0.09, 0.82), head=-0.25, lean=-0.05)
READ = K(hn=(0.20, 0.55), hf=(0.17, 0.53), head=0.35)
WASH_A = K(hn=(0.20, 0.46), hf=(0.17, 0.44), head=0.3, lean=0.12); WASH_B = K(hn=(0.16, 0.44), hf=(0.21, 0.46), head=0.3, lean=0.12)
FACE_WASH = K(hn=(0.10, 0.80), hf=(0.09, 0.78), head=0.1, lean=0.15)
KNOCK_A = K(hn=(0.26, 0.70)); KNOCK_B = K(hn=(0.31, 0.70))
SHAKE = K(hn=(0.30, 0.50), lean=0.08, hs_n='open')
HUG = K(hn=(0.24, 0.62), hf=(0.24, 0.64), lean=0.06, hs_n='open', hs_f='open')
CRY = K(hn=(0.10, 0.80), hf=(0.09, 0.79), head=0.35, lean=0.10)
LAUGH = K(hn=(0.08, 0.45), lean=-0.15, head=-0.25)
LOOK_UP = K(head=-0.45); LOOK_DOWN = K(head=0.35)
SWEEP_A = K(pel=(-0.01, 0.39), hn=(0.20, 0.32), hf=(0.10, 0.52), lean=0.35); SWEEP_B = K(pel=(-0.02, 0.38), hn=(0.30, 0.26), hf=(0.18, 0.46), lean=0.45)
DIG_A = K(hn=(0.20, 0.55), hf=(0.10, 0.70), lean=0.10); DIG_B = K(pel=(0, 0.37), hn=(0.36, 0.20), hf=(0.24, 0.35), lean=0.55)
POUR = K(hn=(0.30, 0.40), hf=(0.24, 0.43), lean=0.25, head=0.3)                 # полить растение
STIR_A = K(hn=(0.24, 0.45), hf=(0.16, 0.48), lean=0.15, head=0.25); STIR_B = K(hn=(0.30, 0.42), hf=(0.16, 0.48), lean=0.18, head=0.25)
THROW_A = K(hn=(-0.20, 0.80), lean=-0.15, ff=(-0.12, 0.012)); THROW_B = K(hn=(0.38, 0.75), lean=0.25, ff=(-0.12, 0.012))
CATCH = K(hn=(0.24, 0.72), hf=(0.21, 0.70), head=-0.15, hs_n='open', hs_f='open')
LIFT_LOW = K(pel=(-0.08, 0.22), lean=0.55, hn=(0.20, 0.10), hf=(0.17, 0.10), fn=(0.07, 0.012), ff=(-0.06, 0.012))
LIFT_UP = K(hn=(0.18, 0.55), hf=(0.15, 0.55), fn=(0.07, 0.012), ff=(-0.06, 0.012))
OVERHEAD = K(hn=(0.07, 0.99), hf=(0.05, 0.98), fn=(0.07, 0.012), ff=(-0.06, 0.012))        # нести на голове/поднять над головой
OPEN_DOOR_A = K(hn=(0.30, 0.50)); OPEN_DOOR_B = K(pel=(-0.06, 0.405), hn=(0.20, 0.50), lean=-0.05)
CHAIR = K(pel=(-0.06, 0.24), lean=0.0, hn=(0.12, 0.27), hf=(0.10, 0.26), fn=(0.15, 0.012), ff=(0.12, 0.012))   # сидит на стуле высотой 0.24H
LIE = K(pel=(0.0, 0.05), lean=-math.pi / 2, head=0.0, hn=None, hf=None, fn=(-0.38, 0.03), ff=(-0.40, 0.025), tn=-0.4, tf=-0.4)
SIT_FLOOR = K(pel=(-0.08, 0.07), lean=-0.15, head=0.1, hn=(-0.02, 0.14), hf=(-0.15, 0.012), fn=(0.24, 0.012), ff=(0.20, 0.012))
CROSS_LEG = K(pel=(-0.02, 0.07), lean=0.02, head=0.1, hn=(0.12, 0.13), hf=(0.10, 0.12), fn=(0.10, 0.02), ff=(0.05, 0.03), tn=0.0, tf=0.0)
HELP_UP = K(pel=(-0.06, 0.33), lean=0.45, hn=(0.32, 0.30), hf=(0.30, 0.32))
CARRY_SHOULDER = K(hn=(0.02, 0.80), hf=(-0.02, 0.78))
TIPTOE = K(pel=(0, 0.425), hn=(0.10, 1.03), fn=(0.045, 0.03), ff=(-0.04, 0.03), tn=0.9, tf=0.9, head=-0.4)

# ---------- действия: последовательность (время 0..1, ключ) ----------
ACTIONS = {
    # намаз (ханбалитский мазхаб)
    'takbir': dict(keys=[(0, STAND), (0.5, TAKBIR), (1, TAKBIR)]),
    'qiyam': dict(keys=[(0, TAKBIR), (0.35, QIYAM), (1, QIYAM)]),
    'ruku': dict(keys=[(0, QIYAM), (0.25, TAKBIR), (0.65, RUKU), (1, RUKU)], flags=dict(lean_ok=True)),      # поднятие рук перед руку
    'itidal': dict(keys=[(0, RUKU), (0.4, TAKBIR), (0.7, ITIDAL), (1, ITIDAL)], flags=dict(lean_ok=True)),   # и при подъёме
    'sujud': dict(keys=[(0, ITIDAL), (0.3, KNEES_DOWN), (0.55, HANDS_DOWN), (0.8, SUJUD), (1, SUJUD)], flags=dict(lean_ok=True, head_ground=True, kneeling=True)),
    'jalsa': dict(keys=[(0, SUJUD), (0.5, JALSA), (1, JALSA)], flags=dict(lean_ok=True, head_ground=True, kneeling=True)),
    'sujud2': dict(keys=[(0, JALSA), (0.3, HANDS_DOWN), (0.6, SUJUD), (1, SUJUD)], flags=dict(lean_ok=True, head_ground=True, kneeling=True)),
    'rise': dict(keys=[(0, SUJUD), (0.35, RISE_KNEES), (1, QIYAM)], flags=dict(lean_ok=True, head_ground=True, kneeling=True)),
    'tashahhud': dict(keys=[(0, SUJUD), (0.5, TASHAHHUD), (1, TASHAHHUD)], flags=dict(lean_ok=True, head_ground=True, kneeling=True)),
    'tashahhud_rise': dict(keys=[(0, TASHAHHUD), (0.4, RISE_KNEES), (1, QIYAM)], flags=dict(lean_ok=True, kneeling=True)),
    'tawarruk': dict(keys=[(0, SUJUD), (0.5, TAWARRUK), (1, TAWARRUK)], flags=dict(lean_ok=True, head_ground=True, kneeling=True)),
    'salam': dict(keys=[(0, TASHAHHUD), (0.25, dict(TASHAHHUD, turn=1.0)), (0.5, TASHAHHUD), (0.75, dict(TASHAHHUD, turn=-1.0)), (1, TASHAHHUD)], flags=dict(kneeling=True)),
    'ruku_w': dict(keys=[(0, QIYAM), (0.25, TAKBIR), (0.65, RUKU_W), (1, RUKU_W)], flags=dict(lean_ok=True)),
    'itidal_w': dict(keys=[(0, RUKU_W), (0.4, TAKBIR), (0.7, ITIDAL), (1, ITIDAL)], flags=dict(lean_ok=True)),
    'sujud_w': dict(keys=[(0, ITIDAL), (0.3, KNEES_DOWN), (0.55, HANDS_DOWN_W), (0.8, SUJUD_W), (1, SUJUD_W)], flags=dict(lean_ok=True, head_ground=True, kneeling=True)),
    'jalsa_w': dict(keys=[(0, SUJUD_W), (0.5, JALSA_W), (1, JALSA_W)], flags=dict(lean_ok=True, head_ground=True, kneeling=True)),
    'sujud2_w': dict(keys=[(0, JALSA_W), (0.3, HANDS_DOWN_W), (0.6, SUJUD_W), (1, SUJUD_W)], flags=dict(lean_ok=True, head_ground=True, kneeling=True)),
    'rise_w': dict(keys=[(0, SUJUD_W), (0.35, RISE_KNEES), (1, QIYAM)], flags=dict(lean_ok=True, head_ground=True, kneeling=True)),
    'tashahhud_w': dict(keys=[(0, SUJUD_W), (0.5, TASHAHHUD_W), (1, TASHAHHUD_W)], flags=dict(lean_ok=True, head_ground=True, kneeling=True)),
    'tashahhud_rise_w': dict(keys=[(0, TASHAHHUD_W), (0.4, RISE_KNEES), (1, QIYAM)], flags=dict(lean_ok=True, kneeling=True)),
    'salam_w': dict(keys=[(0, TASHAHHUD_W), (0.25, dict(TASHAHHUD_W, turn=1.0)), (0.5, TASHAHHUD_W), (0.75, dict(TASHAHHUD_W, turn=-1.0)), (1, TASHAHHUD_W)], flags=dict(kneeling=True)),
    'eat_sitting': dict(keys=[(0, EAT_SIT_A), (0.5, EAT_SIT_B), (1, EAT_SIT_A)], loop=True, flags=dict(kneeling=True)),
    'sleep_right': dict(keys=[(0, SIT_FLOOR), (1, SLEEP_RIGHT)], flags=dict(lean_ok=True, head_ground=True, lying=True)),
    'salam_tawarruk': dict(keys=[(0, TAWARRUK), (0.25, dict(TAWARRUK, turn=1.0)), (0.5, TAWARRUK), (0.75, dict(TAWARRUK, turn=-1.0)), (1, TAWARRUK)], flags=dict(kneeling=True)),
    # жесты
    'wave': dict(keys=[(0, WAVE_A), (0.5, WAVE_B), (1, WAVE_A)], loop=True),
    'point': dict(keys=[(0, STAND), (0.4, POINT), (1, POINT)]),
    'salam_hand': dict(keys=[(0, STAND), (0.4, SALAM_HAND), (1, SALAM_HAND)]),
    'clap': dict(keys=[(0, CLAP_A), (0.5, CLAP_B), (1, CLAP_A)], loop=True),
    'think': dict(keys=[(0, STAND), (0.4, THINK), (1, THINK)]),
    'nod': dict(keys=[(0, STAND), (0.25, K(head=0.3)), (0.5, STAND), (0.75, K(head=0.3)), (1, STAND)], loop=True),
    'look_up': dict(keys=[(0, STAND), (0.5, LOOK_UP), (1, LOOK_UP)]),
    'look_down': dict(keys=[(0, STAND), (0.5, LOOK_DOWN), (1, LOOK_DOWN)]),
    'cry': dict(keys=[(0, STAND), (0.4, CRY), (1, CRY)]),
    'laugh': dict(keys=[(0, STAND), (0.3, LAUGH), (0.6, K(hn=(0.08, 0.45), lean=-0.05, head=-0.1)), (1, LAUGH)]),
    'shake_hands': dict(keys=[(0, STAND), (0.4, SHAKE), (0.7, K(hn=(0.30, 0.46), lean=0.08)), (1, SHAKE)]),
    'hug': dict(keys=[(0, STAND), (0.5, HUG), (1, HUG)]),
    # быт
    'eat': dict(keys=[(0, EAT_A), (0.5, EAT_B), (1, EAT_A)], loop=True),
    'drink': dict(keys=[(0, DRINK_A), (0.4, DRINK_B), (0.8, DRINK_B), (1, DRINK_A)]),
    'read': dict(keys=[(0, STAND), (0.3, READ), (1, READ)]),
    'wudu_hands': dict(keys=[(0, WASH_A), (0.5, WASH_B), (1, WASH_A)], loop=True),
    'wudu_face': dict(keys=[(0, WASH_A), (0.5, FACE_WASH), (1, WASH_A)], loop=True),
    'knock': dict(keys=[(0, KNOCK_A), (0.5, KNOCK_B), (1, KNOCK_A)], loop=True),
    'open_door': dict(keys=[(0, STAND), (0.3, OPEN_DOOR_A), (1, OPEN_DOOR_B)]),
    'sweep': dict(keys=[(0, SWEEP_A), (0.5, SWEEP_B), (1, SWEEP_A)], loop=True),
    'dig': dict(keys=[(0, DIG_A), (0.5, DIG_B), (1, DIG_A)], loop=True),
    'water_plants': dict(keys=[(0, STAND), (0.4, POUR), (1, POUR)]),
    'stir': dict(keys=[(0, STIR_A), (0.5, STIR_B), (1, STIR_A)], loop=True),
    'throw': dict(keys=[(0, STAND), (0.4, THROW_A), (0.65, THROW_B), (1, STAND)]),
    'catch': dict(keys=[(0, STAND), (0.5, CATCH), (1, CATCH)]),
    'lift_heavy': dict(keys=[(0, STAND), (0.35, LIFT_LOW), (0.55, LIFT_LOW), (1, LIFT_UP)], flags=dict(lean_ok=True)),
    'lift_overhead': dict(keys=[(0, LIFT_UP), (0.5, OVERHEAD), (1, OVERHEAD)]),
    'carry_shoulder': dict(keys=[(0, STAND), (0.5, CARRY_SHOULDER), (1, CARRY_SHOULDER)]),
    'reach_up': dict(keys=[(0, STAND), (0.6, TIPTOE), (1, TIPTOE)]),
    'sit_chair': dict(keys=[(0, STAND), (0.5, K(pel=(-0.04, 0.32), lean=0.35, fn=(0.15, 0.012), ff=(0.12, 0.012))), (1, CHAIR)], flags=dict(lean_ok=True)),
    'stand_from_chair': dict(keys=[(0, CHAIR), (0.5, K(pel=(-0.04, 0.32), lean=0.35, fn=(0.15, 0.012), ff=(0.12, 0.012))), (1, STAND)]),
    'sit_floor': dict(keys=[(0, STAND), (0.5, K(pel=(-0.06, 0.20), lean=0.35)), (1, SIT_FLOOR)], flags=dict(lean_ok=True)),
    'stand_from_floor': dict(keys=[(0, SIT_FLOOR), (0.5, K(pel=(-0.06, 0.20), lean=0.35)), (1, STAND)], flags=dict(lean_ok=True)),
    'sit_cross': dict(keys=[(0, STAND), (0.5, K(pel=(-0.03, 0.22), lean=0.35)), (1, CROSS_LEG)], flags=dict(lean_ok=True, kneeling=True)),
    'lie_down': dict(keys=[(0, SIT_FLOOR), (1, LIE)], flags=dict(lean_ok=True, head_ground=True, lying=True)),
    'get_up': dict(keys=[(0, LIE), (0.5, SIT_FLOOR), (1, STAND)], flags=dict(lean_ok=True, head_ground=True, lying=True)),
    'help_up': dict(keys=[(0, STAND), (0.4, HELP_UP), (1, STAND)], flags=dict(lean_ok=True)),
}

# составные: намаз — один ракаат и завершение
SEQUENCES = {
    # ракаат: такбир (только в первом) → кыям → руку → и'тидаль → суджуд → джальса → суджуд → подъём
    'namaz_rakah1': ['takbir', 'qiyam', 'ruku', 'itidal', 'sujud', 'jalsa', 'sujud2', 'rise'],
    'namaz_rakah': ['qiyam', 'ruku', 'itidal', 'sujud', 'jalsa', 'sujud2', 'rise'],
    'namaz_rakah_tashahhud1': ['qiyam', 'ruku', 'itidal', 'sujud', 'jalsa', 'sujud2', 'tashahhud', 'tashahhud_rise'],
    # завершение: намаз из 2 ракаатов (ифтираш) и из 3–4 ракаатов (таваррук)
    'namaz_end_2': ['qiyam', 'ruku', 'itidal', 'sujud', 'jalsa', 'sujud2', 'tashahhud', 'salam'],
    'namaz_end_34': ['qiyam', 'ruku', 'itidal', 'sujud', 'jalsa', 'sujud2', 'tawarruk', 'salam_tawarruk'],
}
SEQ_DUR = {**{k + '_w': v for k, v in {'ruku': 2.6, 'itidal': 1.8, 'sujud': 3.2, 'jalsa': 1.8, 'sujud2': 2.6, 'rise': 2.0, 'tashahhud': 4.0, 'tashahhud_rise': 2.2, 'salam': 3.0}.items()}, 'takbir': 1.4, 'qiyam': 3.5, 'ruku': 2.6, 'itidal': 1.8, 'sujud': 3.2, 'jalsa': 1.8, 'sujud2': 2.6,
           'rise': 2.0, 'tashahhud': 4.0, 'tashahhud_rise': 2.2, 'tawarruk': 4.0, 'salam': 3.0, 'salam_tawarruk': 3.0}


def namaz(rakats):
    """Полный намаз по числу ракаатов (2 — фаджр, 3 — магриб, 4 — зухр/аср/иша): список частей."""
    parts = ['namaz_rakah1']
    if rakats == 2: return parts + ['namaz_end_2']
    parts += ['namaz_rakah_tashahhud1'] if rakats >= 3 else []
    parts += ['namaz_rakah'] * (rakats - 3)
    return parts + ['namaz_end_34']


WOMEN = {'ruku': 'ruku_w', 'itidal': 'itidal_w', 'sujud': 'sujud_w', 'jalsa': 'jalsa_w', 'sujud2': 'sujud2_w', 'rise': 'rise_w',
         'tashahhud': 'tashahhud_w', 'tashahhud_rise': 'tashahhud_rise_w', 'salam': 'salam_w', 'tawarruk': 'tashahhud_w', 'salam_tawarruk': 'salam_w'}


def namaz_steps(rakats, female=False):
    """Плоский список шагов намаза; для женщин — позы по мазхабу (собранность, садль)."""
    steps = [n for part in namaz(rakats) for n in SEQUENCES[part]]
    return [WOMEN.get(n, n) for n in steps] if female else steps


KID_LEG, KID_UP = 0.40, 0.335      # ключи заданы в пропорциях ребёнка; взрослым — пересчёт по длине ног и корпуса


def _yk(ch, y):
    """Высота ключа (доля роста ребёнка) → высота для этого героя: ноги и корпус масштабируются отдельно."""
    rl = (ch.b.thigh + ch.b.shin) / KID_LEG; ru = (ch.b.torso + ch.b.neck) / KID_UP
    return y * rl if y <= 0.405 else 0.405 * rl + (y - 0.405) * ru


def key_pose(ch, key, x, ground, face):
    H = ch.b.H; X = lambda q: None if q is None else (x + face * q[0] * H, ground - _yk(ch, q[1]) * H)
    p = Pose(pelvis=X(key['pel']), lean=key['lean'], head_tilt=key['head'], face=face,
             foot_n=X(key['fn']), foot_f=X(key['ff']), toe_n=key.get('tn', 0.0), toe_f=key.get('tf', 0.0),
             hand_n=X(key['hn']), hand_f=X(key['hf']))
    p.turn = key.get('turn', 0.0); p.ground = ground; p.elbow_up = key.get('elbow_up', False)
    p.hand_n_shape = key.get('hs_n'); p.hand_f_shape = key.get('hs_f')
    return p


def _mix(ch, a, b, u, x, ground, face):
    pa, pb = key_pose(ch, a, x, ground, face), key_pose(ch, b, x, ground, face)
    s = smooth(u); un, uf = smooth(min(1, u * 2)), smooth(max(0, u * 2 - 1))
    lift = ch.b.H * 0.04
    p = Pose(pelvis=lerp2(pa.pelvis, pb.pelvis, s), lean=lerp(pa.lean, pb.lean, s), head_tilt=lerp(pa.head_tilt, pb.head_tilt, s), face=face,
             foot_n=_step(pa.foot_n, pb.foot_n, un, lift), foot_f=_step(pa.foot_f, pb.foot_f, uf, lift),
             toe_n=lerp(pa.toe_n, pb.toe_n, s), toe_f=lerp(pa.toe_f, pb.toe_f, s))
    p.turn = lerp(pa.turn, pb.turn, s); p.ground = ground
    p._planted = (math.dist(pa.foot_n, pb.foot_n) < 3, math.dist(pa.foot_f, pb.foot_f) < 3)
    p.elbow_up = (pa.elbow_up if s < 0.5 else pb.elbow_up) and (pa.elbow_up or pb.elbow_up)
    src = pa if s < 0.5 else pb; p.hand_n_shape, p.hand_f_shape = src.hand_n_shape, src.hand_f_shape
    # руки: обе цели заданы — ведём ладонь по миру (к предмету); иначе — относительно плеча (рука движется вместе с телом)
    fa = free_arms(ch, key_pose(ch, dict(a, hn=None, hf=None), x, ground, face), 0)
    fb = free_arms(ch, key_pose(ch, dict(b, hn=None, hf=None), x, ground, face), 0)
    ska, skb = ch.solve(pa), ch.solve(pb)
    shA = {sd: ska['sh_' + sd] for sd in ('n', 'f')}; shB = {sd: skb['sh_' + sd] for sd in ('n', 'f')}
    q = Pose(pelvis=p.pelvis, lean=p.lean, head_tilt=p.head_tilt, face=face, foot_n=p.foot_n, foot_f=p.foot_f)
    q.ground = ground; skm = ch.solve(q); p.pelvis = q.pelvis
    p._free = set()
    for side in ('n', 'f'):
        ha0, hb0 = getattr(pa, 'hand_' + side), getattr(pb, 'hand_' + side)
        if ha0 is None or hb0 is None: p._free.add(side)
        ha = ha0 or getattr(fa, 'hand_' + side); hb = hb0 or getattr(fb, 'hand_' + side)
        if ha0 is not None and hb0 is not None:
            h = lerp2(ha, hb, s); sm = skm['sh_' + side]
            Lm = (ch.b.L('upper_arm') + ch.b.L('forearm')) * 0.985; r = (h[0] - sm[0], h[1] - sm[1]); rl = math.hypot(*r)
            if 0.02 < s < 0.98 and rl > Lm: h = (sm[0] + r[0] * Lm / rl, sm[1] + r[1] * Lm / rl)   # в пути рука идёт по достижимой дуге
            setattr(p, 'hand_' + side, h)
        else:
            ra = (ha[0] - shA[side][0], ha[1] - shA[side][1]); rb = (hb[0] - shB[side][0], hb[1] - shB[side][1])
            r = lerp2(ra, rb, s); sm = skm['sh_' + side]
            Lm = (ch.b.L('upper_arm') + ch.b.L('forearm')) * 0.97; rl = math.hypot(*r)
            if rl > Lm: r = (r[0] * Lm / rl, r[1] * Lm / rl)
            setattr(p, 'hand_' + side, (sm[0] + r[0], sm[1] + r[1]))
    return p


def play(ch, name, x, ground, face, u):
    """Поза действия name в момент u (0..1). Для циклических — u может быть любым (фаза)."""
    act = ACTIONS[name]; keys = act['keys']
    if act.get('loop'): u = u % 1.0
    u = max(0.0, min(1.0, u))
    for (t0, k0), (t1, k1) in zip(keys, keys[1:]):
        if u <= t1:
            return ensure_reach(ch, _mix(ch, k0, k1, (u - t0) / max(1e-6, t1 - t0), x, ground, face), ground)
    return ensure_reach(ch, _mix(ch, keys[-1][1], keys[-1][1], 1, x, ground, face), ground)


def play_sequence(ch, seq, x, ground, face, t):
    """Составное действие (например, ракаат намаза) в момент t (секунды). Возвращает (поза, имя_текущего)."""
    names = SEQUENCES[seq]; acc = 0.0
    for n in names:
        d = SEQ_DUR.get(n, 1.5)
        if t < acc + d: return play(ch, n, x, ground, face, (t - acc) / d), n
        acc += d
    return play(ch, names[-1], x, ground, face, 1.0), names[-1]


def sequence_duration(seq): return sum(SEQ_DUR.get(n, 1.5) for n in SEQUENCES[seq])


# движения, в которых можно добавить дыхание (в намазе — нет: там герой неподвижен)
STATIC_IDLE = {'think', 'read', 'look_up', 'look_down', 'salam_hand', 'point', 'hug', 'cry', 'water_plants', 'catch'}
