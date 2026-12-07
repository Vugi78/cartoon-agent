"""Проверки кадра для toon2 (вызывать после Character.draw/solve). Каждая функция добавляет ошибки в список errs."""
import math


def _side(a, b, c):  # знак: c слева/справа от вектора a->b
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def body(sk, ch, ground, errs, tag='', airborne=False, kneeling=False, lean_ok=False, head_ground=False, lying=False):
    f = sk['pose'].face; H = ch.b.H
    for s in ('n', 'f'):
        if not sk['ok']['leg_' + s] and not airborne: errs.append(f'{tag} нога {s} не достаёт')
        a = sk['ankle_' + s]
        if a[1] > ground + 1.5: errs.append(f'{tag} стопа {s} под землёй ({a[1]-ground:.1f})')
        k = sk['knee_' + s]
        if k[1] > ground + 2 and not lying: errs.append(f'{tag} колено {s} под землёй')
        # колено гнётся вперёд (по взгляду), локоть — назад
        if _side(sk['hip_' + s], a, k) * f > 2 and not lying and math.dist(sk['hip_' + s], a) < (ch.b.L('thigh') + ch.b.L('shin')) * 0.97 and not kneeling:
            errs.append(f'{tag} колено {s} вывернуто назад')
        if not getattr(sk['pose'], 'elbow_up', False) and _side(sk['sh_' + s], sk['wrist_' + s], sk['elbow_' + s]) * f < -2 and math.dist(sk['sh_' + s], sk['wrist_' + s]) < (ch.b.L('upper_arm') + ch.b.L('forearm')) * 0.97:
            errs.append(f'{tag} локоть {s} вывернут')
    if sk['pelvis'][1] > ground: errs.append(f'{tag} таз под землёй')
    if hd[1] > ground + 2 if False else sk['head'][1] > ground - H * 0.06: errs.append(f'{tag} голова ушла в землю')
    if sk['pose'].lean > 1.0 and not lean_ok: errs.append(f'{tag} неестественный наклон корпуса ({sk["pose"].lean:.2f})')
    hd = sk['head']
    if hd[1] > ground - H * 0.12 and not head_ground: errs.append(f'{tag} голова почти на земле')


def contact(sk, side, target, errs, tag='', tol=3.0):
    w = sk['wrist_' + side]; d = math.dist(w, target)
    if d > tol: errs.append(f'{tag} рука {side} не на цели ({d:.1f}px)')


class SlideCheck:
    """Стопа, стоящая на земле, не должна ехать между соседними кадрами."""
    def __init__(self, tol=1.5): self.prev, self.tol = {}, tol

    def __call__(self, sk, planted, errs, tag=''):
        for s, pl in zip(('n', 'f'), planted):
            a = sk['ankle_' + s]
            if pl and s in self.prev and self.prev[s][1] and abs(a[0] - self.prev[s][0]) > self.tol:
                errs.append(f'{tag} стопа {s} скользит ({abs(a[0]-self.prev[s][0]):.1f}px)')
            self.prev[s] = (a[0], pl)
