"""Находит в позах «впечатанную» архитектуру (дверь, стена, окно, ступенька): у неё прямые вертикальные края
и плоский верх, а у героя силуэт округлый. Такие позы можно ставить только туда, где на фоне есть этот предмет.
python3 agent/art/prop_check.py  → agent/assets/clay/props.json {"halima_D_05": "door", ...}"""
import os, sys, json, glob, numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cut_sheet import panels, cut

def straight_edges(a):
    """Доля высоты, на которой край силуэта идёт строго вертикально в одном столбце (максимум по столбцам)."""
    m = np.pad(a > 128, ((0, 0), (1, 1))); h, w = m.shape
    if h < 20 or w < 20: return 0, 0
    diff = (m[:, 1:] != m[:, :-1])                      # смена фон/фигура между соседними столбцами
    col = diff.sum(0) / h                               # для прямой вертикальной кромки — почти вся высота
    # плоский верх: длинный отрезок, где верхняя граница одна и та же
    top = np.array([np.argmax(m[:, c]) if m[:, c].any() else h for c in range(w)])
    best = run = 0
    for c in range(1, w):
        run = run + 1 if abs(int(top[c]) - int(top[c - 1])) <= 1 and top[c] < h * .6 else 0; best = max(best, run)
    return float(col.max()), best / w

def kind(a):
    e, _ = straight_edges(a)
    m = a > 128; h = m.shape[0]
    low = m[int(h * .8):]                                  # ступенька/скамья: широкая плоская полоса у ног
    wide = (low.sum(1) / m.shape[1]).max() if len(low) else 0
    if e > .45: return 'door'
    if wide > .92 and m.shape[1] > h * .55: return 'step'
    return None

if __name__ == '__main__':
    out = {}
    for f in sorted(glob.glob('agent/assets/clay/libg/*.jpg')):
        if os.path.basename(f)[:-4].split('_')[-1] in ('B', 'E'): continue                     # крупные планы — обрезаны по плечи, это не архитектура
        name = os.path.basename(f)[:-4]; img = np.asarray(Image.open(f).convert('RGB'))
        for i, (x0, y0, x1, y1) in enumerate(panels(img)):
            s = cut(img[y0 + 14:y1 - 14, x0 + 14:x1 - 14])
            if not s: continue
            k = kind(np.asarray(s)[..., 3])
            if name.split('_')[-1] in ('S', 'SB', 'R', 'RB', 'Q', 'Q2', 'K', 'K2', 'P2') and k == 'step': k = None     # намаз: на коленях/в земном поклоне — широкий низ, это не предмет
            if name.split('_')[-1] in ('PP', 'WU', 'PL', 'SIT', 'M', 'G') and k != 'door': k = None   # предметы заказаны в позе (тележка, кран, мяч, табурет) — это не ошибка
            if k: out[f'{name}_{i + 1:02d}'] = k
    json.dump(out, open('agent/assets/clay/props.json', 'w'), ensure_ascii=False, indent=1)
    print(len(out), 'поз с архитектурой'); print(' '.join(f'{k}:{v}' for k, v in out.items()))
