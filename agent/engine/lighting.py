"""Единая система света: все тени сцены строятся от одного «солнца»."""
import os
import yaml
from .paint import patch_blend

_Q = yaml.safe_load(open(os.path.join(os.path.dirname(__file__), '..', 'rules', 'quality.yaml'), encoding='utf-8'))


class Light:
    def __init__(self, preset='sunset'):
        p = _Q['lighting']['presets'][preset]
        self.name = preset
        self.dir = p['shadow_dir']      # +1: тени падают вправо (солнце слева)
        self.skew = p['skew']; self.flat = p['flat']
        self.tint = p['tint']; self.opacity = p['shadow_opacity']
        self.cast_log = []              # для проверки «все тени в одну сторону»

    def project(self, pt, ground_y):
        z = max(0.0, ground_y - pt[1])
        return (pt[0] + z * self.skew * self.dir, ground_y + z * self.flat)

    def cast(self, canvas, silhouette, ground_y, blur=10, owner='?'):
        """Отбросить мягкую тень силуэта на землю."""
        proj = [self.project(p, ground_y) for p in silhouette]
        base = [p for p in silhouette if abs(p[1] - ground_y) < 30]
        poly = base + proj[::-1] if base else proj
        patch_blend(canvas, poly, (60, 38, 34), self.opacity, blur=blur)
        cx_s = sum(p[0] for p in proj) / len(proj); cx_o = sum(p[0] for p in silhouette) / len(silhouette)
        self.cast_log.append((owner, cx_s - cx_o))
