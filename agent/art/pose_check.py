"""Проверка поз намаза по форме фигуры (герой смотрит вправо):
- руку: спина ровная и горизонтальная — верхний край фигуры над спиной плоский, фигура не уже своей высоты;
- суджуд: лоб и нос на полу — у головы (правый край) самая низкая точка на уровне пола, фигура низкая.
python3 agent/art/pose_check.py <hero> [листы...] → лучшие панели в agent/assets/clay/salah_map.json (map_barefoot)."""
import os, sys, json, numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cut_sheet import panels, cut

def ruku_score(a):
    m = a > 128; h, w = m.shape
    top = np.array([np.argmax(m[:, c]) if m[:, c].any() else h for c in range(w)], float)
    band = top[int(w * .2):int(w * .8)]                       # над спиной (без головы и ног по краям)
    flat = band.std() / h                                       # ровная спина → маленький разброс
    tilt = abs(np.polyfit(np.arange(len(band)), band, 1)[0]) * len(band) / h   # наклон спины
    ratio = w / h
    ok = flat < .06 and tilt < .12 and .85 < ratio < 1.6
    return ok, round(1 - flat * 5 - tilt * 3 + min(ratio, 1.3) * .3, 3)

HIJAB = ('halima', 'amina', 'maryam')

def head_right(rgba, hero=''):
    """С какой стороны голова: у головы белая шапочка или тёмные волосы, у ног — голая кожа."""
    import cv2
    a = np.asarray(rgba); m = a[..., 3] > 128; h, w = m.shape
    hsv = cv2.cvtColor(a[..., :3], cv2.COLOR_RGB2HSV)
    cap = m & (((hsv[..., 2] > 190) & (hsv[..., 1] < 50)) | (hsv[..., 2] < 70))
    if hero in HIJAB: cap = m & (hsv[..., 2] > 165) & (hsv[..., 1] < 95)      # светлый хиджаб
    l, r = cap[:, :int(w * .3)].sum(), cap[:, int(w * .7):].sum()
    return r > l

def heads(rgba, hero=''):
    """Сколько голов (шапочка/волосы) на позе — у испорченных картинок бывает две."""
    import cv2
    a = np.asarray(rgba); m = a[..., 3] > 128; hsv = cv2.cvtColor(a[..., :3], cv2.COLOR_RGB2HSV)
    if hero in HIJAB: return 1                               # хиджаб и платье одного тона — проверка голов ненадёжна, пропускаем
    if hero in ('ahmad', 'mahmud'):                          # белая одежда — считаем бороды (тёмные пятна у головы)
        cap = (m & (hsv[..., 2] < 80)).astype(np.uint8) if hero == 'ahmad' else (m & (hsv[..., 2] > 200) & (hsv[..., 1] < 25) & (hsv[..., 0] < 40)).astype(np.uint8) * 0
    else:
        cap = (m & (((hsv[..., 2] > 190) & (hsv[..., 1] < 50)) | ((hsv[..., 1] > 70) & (hsv[..., 2] < 110) & (hsv[..., 0] < 30)))).astype(np.uint8)   # белая шапочка или каштановые волосы
    n, cc, st, _ = cv2.connectedComponentsWithStats(cv2.morphologyEx(cap, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8)), 8)
    return sum(1 for i in range(1, n) if st[i, 4] > m.sum() * .03)

def sujud_score(a, rgba=None, hero=''):
    """Возвращает (годится, балл, смотрит_вправо). Самая высокая точка в суджуде — таз (ближе к ногам),
    значит голова с другой стороны; у головы самая низкая точка должна быть на полу."""
    m = a > 128; h, w = m.shape
    top = np.array([np.argmax(m[:, c]) if m[:, c].any() else h for c in range(w)])
    right = head_right(rgba, hero) if rgba is not None else np.argmin(top) < w / 2
    head = m[:, int(w * .78):] if right else m[:, :int(w * .22)]
    low = (np.where(head.any(1))[0].max() / h) if head.any() else 0
    ratio = h / w
    ok = low > .93 and ratio < .75
    return ok, round(low * 2 - ratio, 3), right

def best(hero, sheets, lib='agent/assets/clay/libg'):
    res = {'ruku': None, 'sujud': None}
    for sh in sheets:
        f = f'{lib}/{hero}_{sh}.jpg'
        if not os.path.exists(f): continue
        img = np.asarray(Image.open(f).convert('RGB'))
        for i, (x0, y0, x1, y1) in enumerate(panels(img)):
            s = cut(img[y0 + 14:y1 - 14, x0 + 14:x1 - 14])
            if not s: continue
            al = np.asarray(s)[..., 3]
            if heads(s, hero) > 1: continue                          # испорченная картинка (две головы) — не берём
            ok, sc = ruku_score(al)
            if ok and (res['ruku'] is None or sc > res['ruku'][2]): res['ruku'] = (sh, i + 1, sc, True)
            ok, sc, right = sujud_score(al, s, hero)
            if ok and (res['sujud'] is None or sc + (.05 if right else 0) > res['sujud'][2]): res['sujud'] = (sh, i + 1, sc, right)
    return res

if __name__ == '__main__':
    hero, sheets = sys.argv[1], sys.argv[2:] or ['Q', 'SB', 'RB']
    r = best(hero, sheets); print(hero, r)
    p = 'agent/assets/clay/salah_map.json'; d = json.load(open(p))
    mb = d.setdefault('map_barefoot', {}).setdefault(hero, dict(d['map'][hero]))
    for k in ('ruku', 'sujud'):
        if r[k]: mb[k] = [r[k][0], r[k][1]] + ([] if r[k][3] else ['flip'])     # смотрит влево → движок отразит
        else: print('НЕТ правильной позы:', k)
    json.dump(d, open(p, 'w'), ensure_ascii=False, indent=1)
