"""Проверки реализма и физически правильная геометрия (жидкости, опора, поверхности).
Агент вызывает эти функции до рендера. Ошибка = RealismError, сцену нужно переставить."""
import math
import os
import yaml

_RULES_PATH = os.path.join(os.path.dirname(__file__), 'rules', 'realism.yaml')
RULES = yaml.safe_load(open(_RULES_PATH, encoding='utf-8'))
G = 2400.0  # «гравитация» в пикселях 2x-кадра на с²


class RealismError(Exception):
    pass


# ---------- поверхности ----------
def check_ground(location_kind, ground):
    g = RULES['ground']
    if location_kind == 'outdoor':
        if ground in g['outdoor_forbidden'] or ground not in g['outdoor_allowed']:
            raise RealismError(f'Земля «{ground}» под открытым небом недопустима: разрешено {g["outdoor_allowed"]}')
    else:
        if ground not in g['indoor_allowed']:
            raise RealismError(f'Пол «{ground}» в помещении недопустим: разрешено {g["indoor_allowed"]}')


# ---------- опора ----------
def check_support(name, feet_y, ground_y, tol=40):
    if feet_y < ground_y - tol:
        raise RealismError(f'{name}: ноги на {ground_y - feet_y:.0f}px выше земли — персонаж висит в воздухе')


# ---------- наливание жидкости ----------
def lip_point(center, tilt_deg, half_w, half_h, toward):
    """Самая низкая точка края наклонённой ёмкости (откуда реально течёт вода).
    toward = -1 (льём влево) или +1 (вправо)."""
    a = math.radians(tilt_deg) * toward
    lx, ly = toward * half_w, -half_h  # угол горлышка со стороны наклона
    return (center[0] + lx * math.cos(a) - ly * math.sin(a),
            center[1] + lx * math.sin(a) + ly * math.cos(a))


def pour_stream(lip, target, tilt_deg, toward, n=28):
    """Возвращает точки параболической струи от края до цели и проверяет физику.
    Струя: x = x0 + vx*t, y = y0 + G*t²/2 (начальная вертикальная скорость ~0)."""
    p = RULES['liquids']['pour']
    x0, y0 = lip; x1, y1 = target
    if tilt_deg < p['min_tilt_deg']:
        return None  # вода ещё не льётся — это нормально
    dy = y1 - y0
    if dy <= 0:
        raise RealismError('Приёмник выше края ёмкости — вода не может течь вверх')
    if dy > p['max_fall_px']:
        raise RealismError(f'Слишком большая высота падения струи ({dy:.0f}px) — поднесите чашу ближе')
    T = math.sqrt(2 * dy / G)
    vx = (x1 - x0) / T
    if vx != 0 and math.copysign(1, vx) != toward:
        raise RealismError('Струя летит в сторону, противоположную наклону ёмкости')
    if abs(vx) > p['max_horizontal_speed']:
        raise RealismError(f'Струя слишком сильно летит вбок (vx={vx:.0f}) — поставьте чашу прямо под край')
    pts, speeds = [], []
    for i in range(n + 1):
        t = T * i / n
        pts.append((x0 + vx * t, y0 + G * t * t / 2))
        speeds.append(math.hypot(vx, G * t))
    return pts, speeds


def check_lands_inside(stream_end, opening_center, opening_half_w):
    if abs(stream_end[0] - opening_center[0]) > opening_half_w * 0.7:
        raise RealismError('Струя падает мимо горлышка приёмника')


def exit_speed_from_tilt(tilt_deg):
    """Чем сильнее наклон, тем быстрее вытекает вода (горизонтальная скорость в px/с)."""
    return 60 + 4.0 * max(0.0, tilt_deg - RULES['liquids']['pour']['min_tilt_deg'])


def physical_pour(lip, receiver_mouth_y, tilt_deg, toward, n=28):
    """Струя по физике: скорость задаёт наклон, точку падения — гравитация.
    Возвращает (точки, скорости, x точки падения) или None, если вода ещё не льётся."""
    p = RULES['liquids']['pour']
    if tilt_deg < p['min_tilt_deg']:
        return None
    x0, y0 = lip
    dy = receiver_mouth_y - y0
    if dy <= 0:
        raise RealismError('Приёмник выше края ёмкости — вода не может течь вверх')
    if dy > p['max_fall_px']:
        raise RealismError(f'Слишком большая высота падения струи ({dy:.0f}px) — поднесите чашу ближе')
    vx = toward * exit_speed_from_tilt(tilt_deg)
    if abs(vx) > p['max_horizontal_speed']:
        raise RealismError('Слишком сильный наклон: струя бьёт вбок')
    T = math.sqrt(2 * dy / G)
    pts, speeds = [], []
    for i in range(n + 1):
        t = T * i / n
        pts.append((x0 + vx * t, y0 + G * t * t / 2))
        speeds.append(math.hypot(vx, G * t))
    return pts, speeds, x0 + vx * T
