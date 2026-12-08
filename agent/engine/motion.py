"""Законы анимации: плавность, подготовка, инерция (пружины)."""
import math


def clamp01(t):
    return max(0.0, min(1.0, t))


def seg(t, t0, t1):
    """Прогресс 0..1 участка [t0, t1]."""
    return clamp01((t - t0) / (t1 - t0)) if t1 > t0 else float(t >= t1)


def ease_in_out(t):
    t = clamp01(t); return t * t * (3 - 2 * t)


def ease_out_back(t, s=1.4):
    t = clamp01(t) - 1; return t * t * ((s + 1) * t + s) + 1


def keyframes(t, keys, ease=ease_in_out):
    """keys: [(время, значение), ...] — плавная интерполяция между ключами."""
    if t <= keys[0][0]:
        return keys[0][1]
    for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
        if t <= t1:
            return v0 + (v1 - v0) * ease(seg(t, t0, t1))
    return keys[-1][1]


class Spring:
    """Затухающая пружина: даёт отставание и «докачивание» (follow-through)."""
    def __init__(self, k=70.0, damping=7.0, x=0.0):
        self.k, self.c, self.x, self.v = k, damping, x, 0.0

    def step(self, target, dt, substeps=4):
        h = dt / substeps
        for _ in range(substeps):
            a = self.k * (target - self.x) - self.c * self.v
            self.v += a * h; self.x += self.v * h
        return self.x


def breathe(t, phase=0.0, amp=1.0):
    return amp * math.sin(2 * math.pi * (t / 3.6) + phase)
