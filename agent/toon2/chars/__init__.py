"""Каталог героев toon2: стиль, пропорции, голова из рисунка Gemini."""
from PIL import Image
from ..rig import Style, Body, Character

D = __path__[0]


def yusuf(height_px):
    st = Style(skin=(216, 143, 105), line=(52, 44, 38), top=(57, 133, 95), bottom=(47, 64, 53), shoe=(40, 48, 42),
               top_len=0.6, sleeve=0.42, head='none',
               head_sprite=(Image.open(f'{D}/yusuf_head.png').convert('RGBA'), (30, 72)))
    b = Body(height_px, head_r=0.115, neck=0.025, torso=0.31, upper_arm=0.17, forearm=0.155, hand=0.05,
             thigh=0.20, shin=0.20, foot=0.075, w_torso=0.17, w_arm=0.055, w_leg=0.075)
    return Character('yusuf', height_px, st, b)
