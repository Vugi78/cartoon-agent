"""Каталог героев toon2: стиль, пропорции, головы из рисунков Gemini (сбоку и анфас)."""
from PIL import Image
from ..rig import Style, Body, Character

D = __path__[0]
_img = lambda n: Image.open(f'{D}/{n}').convert('RGBA')


def _painted(name, height_px, st, b, head_file, head_pivot):
    """Если есть лист частей из Gemini — герой рисуется рисованными частями; длины костей берутся из рисунка."""
    from ..parts import load
    P = load(name)
    if not P: return Character(name, height_px, st, b)
    dist = lambda k: ((P[k][2][0] - P[k][1][0]) ** 2 + (P[k][2][1] - P[k][1][1]) ** 2) ** 0.5
    ppH = dist('torso') / (b.torso + b.neck)                      # пикселей рисунка на один рост
    ua, fa, th, sh = (dist(k) / ppH for k in ('upper_arm', 'forearm', 'thigh', 'shin'))
    ka = (b.upper_arm + b.forearm) / (ua + fa); kl = (b.thigh + b.shin) / (th + sh)   # общая длина как у куклы — движения не ломаются,
    b.upper_arm, b.forearm, b.thigh, b.shin = ua * ka, fa * ka, th * kl, sh * kl        # пропорции сегментов — с рисунка
    hd = _img(f'parts/{name}/{head_file}'); st.head_sprite = (hd, head_pivot); st.head_scale = 2.2
    b.head_r = hd.height / ppH / st.head_scale
    st.parts = P
    return Character(name, height_px, st, b)


def yusuf(height_px):
    st = Style(skin=(216, 143, 105), line=(52, 44, 38), top=(57, 133, 95), bottom=(47, 64, 53), shoe=(40, 48, 42),
               top_len=0.6, sleeve=0.42, head='none',
               head_sprite=(_img('yusuf_head.png'), (30, 72)), head_front=(_img('yusuf_head_front.png'), (79, 122)))
    b = Body(height_px, head_r=0.115, neck=0.025, torso=0.31, upper_arm=0.17, forearm=0.155, hand=0.05,
             thigh=0.20, shin=0.20, foot=0.07, w_torso=0.155, w_arm=0.046, w_leg=0.07)
    return Character('yusuf', height_px, st, b)   # рисованные части отключены: швы (см. rules/style.yaml)


def maryam(height_px):
    """Марьям: длинное розовое платье до пят, хиджаб (голова из рисунка), рукава до запястья."""
    st = Style(skin=(218, 145, 113), line=(70, 40, 48), top=(222, 128, 140), bottom=(200, 110, 124), shoe=(172, 92, 111),
               top_len=2.0, sleeve=0.97, head='none',
               head_sprite=(_img('maryam_head.png'), (40, 86)), head_front=(_img('maryam_head_front.png'), (79, 128)))
    b = Body(height_px, head_r=0.12, neck=0.02, torso=0.30, upper_arm=0.165, forearm=0.15, hand=0.048,
             thigh=0.205, shin=0.205, foot=0.065, w_torso=0.16, w_arm=0.05, w_leg=0.065)
    c = Character('maryam', height_px, st, b); c.female = True
    return c


def ahmad(height_px):
    """Ахмад, папа: белая рубаха до колен, бежевый жилет, тёмные брюки, борода (голова из рисунка)."""
    st = Style(skin=(224, 149, 111), line=(50, 42, 36), top=(243, 243, 240), bottom=(56, 56, 56), shoe=(56, 56, 54),
               top_len=0.95, sleeve=0.97, head='none', vest=(196, 172, 132), head_scale=2.05,
               head_sprite=(_img('ahmad_head.png'), (27, 62)), head_front=(_img('ahmad_head_front.png'), (98, 121)))
    b = Body(height_px, head_r=0.075, neck=0.02, torso=0.31, upper_arm=0.18, forearm=0.16, hand=0.04,
             thigh=0.235, shin=0.235, foot=0.06, w_torso=0.13, w_arm=0.04, w_leg=0.055)
    return Character('ahmad', height_px, st, b)


def _adult(name, top, bottom, shoe, skin, top_len, hr, female, side_pivot, front_pivot, head_scale=2.3, line=(50, 42, 36)):
    st = Style(skin=skin, line=line, top=top, bottom=bottom, shoe=shoe, top_len=top_len, sleeve=0.97, head='none', head_scale=head_scale,
               head_sprite=(_img(f'{name}_head.png'), side_pivot), head_front=(_img(f'{name}_head_front.png'), front_pivot))
    b = Body(1, head_r=hr, neck=0.02, torso=0.31, upper_arm=0.18, forearm=0.16, hand=0.04,
             thigh=0.235, shin=0.235, foot=0.06, w_torso=0.14, w_arm=0.045, w_leg=0.055)
    def make(height_px):
        c = Character(name, height_px, st, Body(height_px, **{k: getattr(b, k) for k in b.__dataclass_fields__ if k != 'H'}))
        c.female = female; c.side_head_approx = True       # боковая голова временная (анфас, сжатая) — нужна голова сбоку из Gemini
        return c
    return make


amina = _adult('amina', (40, 81, 131), (40, 82, 132), (42, 81, 128), (220, 148, 109), 2.0, 0.085, True, (80, 140), (103, 140))
mahmud = _adult('mahmud', (136, 102, 71), (110, 82, 58), (78, 56, 43), (223, 154, 115), 2.0, 0.085, False, (83, 140), (106, 140))
halima = _adult('halima', (42, 59, 49), (42, 59, 49), (41, 55, 48), (226, 148, 109), 2.0, 0.085, True, (67, 138), (86, 138))

CAST = {'yusuf': yusuf, 'maryam': maryam, 'ahmad': ahmad, 'amina': amina, 'mahmud': mahmud, 'halima': halima}
HEIGHT = {'yusuf': 0.40, 'maryam': 0.36, 'ahmad': 0.56, 'amina': 0.53, 'mahmud': 0.53, 'halima': 0.50}   # доля высоты кадра


# ---- герои из каталога (agent/toon2/add_character.py) — без программирования ----
import json as _json, os as _os
def _from_catalog(name, c):
    def make(height_px):
        col = c['colors']
        st = Style(skin=tuple(col['skin']), line=(50, 42, 36), top=tuple(col['top']), bottom=tuple(col['bottom']), shoe=tuple(col['shoe']),
                   top_len=c['top_len'], sleeve=c['sleeve'], head='none', head_scale=2.3 if c['kind'] not in ('kid_boy', 'kid_girl') else 2.2,
                   head_sprite=(_img(c['head_side'][0]), tuple(c['head_side'][1])), head_front=(_img(c['head_front'][0]), tuple(c['head_front'][1])))
        ch = Character(name, height_px, st, Body(height_px, **c['body'])); ch.female = c['female']; ch.side_head_approx = c.get('side_head_approx', False)
        return ch
    return make
if _os.path.exists(f'{D}/catalog.json'):
    for _n, _c in _json.load(open(f'{D}/catalog.json', encoding='utf-8')).items():
        if _n not in CAST: CAST[_n] = _from_catalog(_n, _c); HEIGHT[_n] = _c['height']
